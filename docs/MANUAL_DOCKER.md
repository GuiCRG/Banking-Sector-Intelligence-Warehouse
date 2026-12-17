# Manual de Docker

Comandos para subir, operar, atualizar e diagnosticar a stack do Banking Sector Intelligence Platform com Docker Compose. Rode tudo a partir da **raiz do projeto**.

> **Se o Docker roda no WSL:** ele só enxerga o sistema de arquivos do WSL. O projeto precisa estar copiado lá dentro (veja a seção 8). Os comandos abaixo valem para o terminal onde o Docker roda.

---

## 1. Visão geral

| Arquivo compose (`docker/`) | O que sobe | Container(es) | Porta |
|---|---|---|---|
| `docker-compose.yml` | Redpanda (Kafka), Console, Redis, Redis Insight | `bsiw-redpanda`, `bsiw-console`, `bsiw-redis`, `bsiw-redis-insight` | 19092, 8090, 6379, 5540 |
| `docker-compose-collector.yml` | Hub (Ingestion API) | `bsiw-hub-collector` | 8000 |
| `docker-compose-loaders.yml` | 4 loaders (Kafka para Redis) | `bsiw-loader-macro`, `bsiw-loader-stock`, `bsiw-loader-news`, `bsiw-loader-bank` | n/a |
| `docker-compose-analytics.yml` | Analytics API | `bsiw-analytics` | 8001 |

Fluxo: **Hub (coletores) → Kafka (`raw.*`) → loaders → Redis → Analytics API**.

- Todos usam a rede `bsiw_default`, criada pelo `docker-compose.yml` (por isso a infra sobe primeiro).
- **Dentro** dos containers, o endereço é o nome do serviço (`redpanda:9092`, `redis:6379`) ou do container (`bsiw-hub-collector:8000`). `localhost` só vale fora do Docker.
- **Nos comandos `docker exec`**, use o nome do **container** (`bsiw-redis`, `bsiw-redpanda`, `bsiw-hub-collector`), não o do serviço.

---

## 2. Subir (a ordem importa)

Infra, depois Hub, depois loaders, depois Analytics.

```powershell
docker compose -f docker/docker-compose.yml up -d
```

```powershell
docker compose -f docker/docker-compose-collector.yml up -d --build
```

```powershell
docker compose -f docker/docker-compose-loaders.yml up -d --build
```

```powershell
docker compose -f docker/docker-compose-analytics.yml up -d --build
```

`--build` reconstrói as imagens antes de subir. `-d` roda em segundo plano. O Hub precisa do `.env` da raiz (`BRAPI_TOKEN`, `NEWS_KEY`).

---

## 3. Operar cada compose separado

Troque o arquivo em `-f` para escolher o grupo. Exemplos com os loaders:

```powershell
docker compose -f docker/docker-compose-loaders.yml ps
```

```powershell
docker compose -f docker/docker-compose-loaders.yml logs -f loader-news
```

Parar e remover os containers de um grupo (sem `-v`, para **não apagar volumes**):

```powershell
docker compose -f docker/docker-compose-loaders.yml down
```

Derrubar um grupo não afeta os outros.

---

## 4. Atualizar

O código é **copiado para a imagem no build**. Mudou código? Reconstrua; reiniciar o container não pega a mudança.

Um loader só:

```powershell
docker compose -f docker/docker-compose-loaders.yml up -d --build loader-bank
```

Analytics:

```powershell
docker compose -f docker/docker-compose-analytics.yml up -d --build
```

Só mudou o `.env` do Hub (não reconstrói, só recria):

```powershell
docker compose -f docker/docker-compose-collector.yml up -d --force-recreate hub
```

> **Atenção:** `--build` e `--force-recreate` do Hub **apagam o cache do IF.data** que estiver dentro do container. `docker restart` mantém.

---

## 5. Cache do IF.data (Hub)

O `bank_financials` lê um cache local de arquivos Parquet. Ele precisa ser baixado antes, de dentro do container (cada período de valores tem uns 80 MB):

```powershell
docker exec bsiw-hub-collector python -c "import ifdata_bcb as bcb; bcb.ifdata.collect('2022-01','2025-12'); bcb.cadastro.collect('2022-01','2025-12')"
```

Conferir o que existe (esperado: `ifdata/valores` e `ifdata/cadastro`):

```powershell
docker exec bsiw-hub-collector find /root/.cache/py-bacen -type f
```

Se o download falhar com "Periodos com falha", confira a versão do duckdb no container (tem que ser 1.x; o `requirements.txt` fixa `duckdb>=1.5,<2`):

```powershell
docker exec bsiw-hub-collector python -c "import duckdb; print(duckdb.__version__)"
```

Copiar um cache que já existe no WSL para o container:

```powershell
docker cp /caminho/py-bacen/Cache/. bsiw-hub-collector:/root/.cache/py-bacen/
```

Reiniciar o Hub mantém os arquivos:

```powershell
docker restart bsiw-hub-collector
```

---

## 6. Diagnóstico

Listar containers e a rede:

```powershell
docker ps
```

```powershell
docker network ls
```

IP de um container na rede (só vale dentro da rede e muda quando ele é recriado):

```powershell
docker inspect -f "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}" bsiw-hub-collector
```

**Kafka:** tópicos, tamanho e consumo.

```powershell
docker exec bsiw-redpanda rpk topic list
```

```powershell
docker exec bsiw-redpanda rpk topic describe raw.bank_financials -p
```

```powershell
docker exec bsiw-redpanda rpk group list
```

```powershell
docker exec bsiw-redpanda rpk group describe bsiw-final-sync
```

`HIGH-WATERMARK` é o total de mensagens publicadas; `LAG` é quanto o loader ainda não consumiu. O Redpanda Console (<http://localhost:8090>) mostra o mesmo em tela.

**Redis:** chaves gravadas e "não existe" lembrado.

```powershell
docker exec bsiw-redis redis-cli --scan --pattern "bank_financials:*"
```

```powershell
docker exec bsiw-redis redis-cli --scan --pattern "neg:*"
```

```powershell
docker exec bsiw-redis redis-cli --scan --pattern "lock:*"
```

Apagar o "não existe" de uma chave (depois de baixar o dado que faltava):

```powershell
docker exec bsiw-redis redis-cli del "neg:bank_financials:<codigo>"
```

**Logs:** de um loader ou do Hub.

```powershell
docker compose -f docker/docker-compose-loaders.yml logs --tail 30 loader-bank
```

```powershell
docker logs --tail 50 bsiw-hub-collector
```

---

## 7. Problemas conhecidos

- **Rebalanceamento constante dos loaders** (`Heartbeat failed ... rebalancing`): os 4 loaders usam o mesmo `group_id` (`bsiw-final-sync`) em tópicos diferentes. A correção é um grupo por loader.
- **Loader sobe mas não grava:** confira se ele lê `REDIS_URL` (no container o Redis é `redis://redis:6379`, não `localhost`). O loader só falha ao receber a primeira mensagem.
- **`?banco=Nubank` dá 404:** "nubank" não está em nenhum nome do seed. Use `roxo34`, `18236120` ou `nu pagamentos`.
- **Seed trocado:** o Hub e a Analytics guardam cada um a sua cópia do seed na imagem. Depois de trocar `dim_bank_seed.csv`, reconstrua os dois.

---

## 8. Copiar o projeto para o WSL

Quando o Docker roda no WSL e o projeto está no Windows, copie para o Ubuntu com `rsync`, com o destino **fora** da pasta do Windows (o `cd ~` garante isso):

```powershell
cd ~ && rsync -av --exclude '.venv' --exclude '.git' --exclude '__pycache__' --exclude 'logs' --exclude '*.docx' "/mnt/c/Users/<usuario>/<caminho do projeto>/" ~/docker_project/
```

A barra no fim da origem copia o **conteúdo** da pasta. Rode de novo depois de editar o código, e reconstrua o serviço que mudou. Evite `--delete` sem simular antes (`-n`).

---

## 9. Cuidados

- **`down -v` apaga dados:** o `-v` remove os volumes `bsiw_redpanda-data` e `bsiw_redis-data`. Use só se quiser zerar Kafka e Redis.
- **`.env`:** só o Hub precisa dele. Ele nunca entra na imagem.
- **`HUB_URL`:** com a Analytics fora do Docker, `http://localhost:8000`. Dentro, `http://bsiw-hub-collector:8000`.
- **TTL e retenção:** Redis e Kafka ainda não têm política definida; veja `PROXIMOS_PASSOS.md`.
