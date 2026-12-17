# Próximos passos

## Docker: separar coletores e loaders

Redis e Redpanda já sobem pelo `docker/docker-compose.yml` (projeto `bsiw`). Os dois compose novos teriam **só o código** e entrariam na rede que já existe.

### Estrutura de arquivos

```text
docker/
├── docker-compose.yml               # já existe: Redpanda, console, Redis, Redis Insight
├── docker-compose.collectors.yml    # novo: Hub (coleta e envia para o Kafka)
├── docker-compose.loaders.yml       # novo: 4 loaders (Kafka -> Redis)
├── Dockerfile.hub                   # novo
└── Dockerfile.loaders               # novo (uma imagem por loader, via ARG LOADER)
.dockerignore                        # novo, na raiz
```

### Fluxo

```text
docker-compose.collectors.yml          docker-compose.yml (já no ar)        docker-compose.loaders.yml
 Hub (:8000) ──► publica ──────────►   Redpanda (raw.*)   ──► consome ──►   4 loaders ──► Redis
```

### docker-compose.collectors.yml (Hub)

```yaml
name: bsiw-collectors

services:
  hub:
    build:
      context: ..                        # raiz do projeto
      dockerfile: docker/Dockerfile.hub
    container_name: bsiw-hub
    env_file: ../.env                    # URL_IPCA_ACUM_12, URL_SELIC_LAST12, BRAPI_TOKEN, NEWS_KEY
    environment:                         # sobrescreve os "localhost" do .env
      KAFKA_ENABLED: "true"
      KAFKA_BOOTSTRAP_SERVERS: redpanda:9092
    ports:
      - "8000:8000"
    restart: unless-stopped
    networks: [bsiw]
 
networks:
  bsiw:
    name: bsiw_default                   # rede do compose atual (projeto "bsiw")
    external: true
```

### docker-compose.loaders.yml (uma imagem por loader)

```yaml
name: bsiw-loaders

x-loader: &loader
  environment:
    KAFKA_BOOTSTRAP_SERVERS: redpanda:9092
    REDIS_URL: redis://redis:6379
  restart: unless-stopped
  networks: [bsiw]

services:
  loader-macro:
    <<: *loader
    image: bsiw/loader-macro:latest
    container_name: bsiw-loader-macro
    build:
      context: ..
      dockerfile: docker/Dockerfile.loaders
      args: { LOADER: macro }

  loader-stock:
    <<: *loader
    image: bsiw/loader-stock:latest
    container_name: bsiw-loader-stock
    build:
      context: ..
      dockerfile: docker/Dockerfile.loaders
      args: { LOADER: stock }

  loader-news:
    <<: *loader
    image: bsiw/loader-news:latest
    container_name: bsiw-loader-news
    build:
      context: ..
      dockerfile: docker/Dockerfile.loaders
      args: { LOADER: news }

  loader-bank:
    <<: *loader
    image: bsiw/loader-bank:latest
    container_name: bsiw-loader-bank
    build:
      context: ..
      dockerfile: docker/Dockerfile.loaders
      args: { LOADER: bank_financials }   # o nome do arquivo é bank_financials_loader.py

networks:
  bsiw:
    name: bsiw_default
    external: true
```

### Dockerfiles

```dockerfile
# docker/Dockerfile.hub
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
WORKDIR /app/src
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```dockerfile
# docker/Dockerfile.loaders  (uma imagem por loader: só o arquivo dele entra)
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

ARG LOADER                      # macro | stock | news | bank_financials

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src_analytics_api/loaders/__init__.py         ./loaders/__init__.py
COPY src_analytics_api/loaders/${LOADER}_loader.py ./loaders/${LOADER}_loader.py

ENV LOADER=${LOADER}
CMD python -m loaders.${LOADER}_loader
```

### .dockerignore (raiz)

```text
.env
.env.*
.venv
.git
**/__pycache__
**/logs
docs
docker
*.docx
*.ipynb
```

### Mudança de código necessária antes de subir

Os 4 loaders (`src_analytics_api/loaders/*_loader.py`, linha 38) têm o Redis fixo:

```python
REDIS_CLIENT = redis.from_url("redis://localhost:6379", decode_responses=True)
```

Dentro do container `localhost` é o próprio container, então não conecta. Trocar por:

```python
REDIS_CLIENT = redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379"), decode_responses=True)
```

O Kafka já lê `KAFKA_BOOTSTRAP_SERVERS` do ambiente, então não precisa mudar.

### Como subir e atualizar

Primeiro o Hub, depois os loaders:

```powershell
docker compose -f docker/docker-compose.collectors.yml up -d --build
docker compose -f docker/docker-compose.loaders.yml up -d --build
```

Atualizar um serviço só (só ele é reconstruído e recriado):

```powershell
docker compose -f docker/docker-compose.loaders.yml up -d --build loader-news
```

Só mudou o `.env` do Hub (não reconstrói, só recria):

```powershell
docker compose -f docker/docker-compose.collectors.yml up -d --force-recreate hub
```

### Pontos de atenção

- **Nome da rede:** `bsiw_default` é o nome padrão que o Docker dá à rede de um projeto chamado `bsiw`. Confirmar com `docker network ls` antes de subir; se for outro, ajustar nos dois compose.
- **Nomes de host:** dentro do container, `redpanda:9092` e `redis:6379` são os nomes dos serviços do compose atual. `localhost` não funciona.
- **Só o Hub recebe o `.env`:** os loaders não precisam de `BRAPI_TOKEN` nem de `NEWS_KEY`. O `.env` nunca entra na imagem (`.dockerignore`).
- **Uma imagem por loader:** os 4 loaders hoje só importam bibliotecas externas, nenhum importa código do projeto. Se um dia importar (um `core/`, por exemplo), adicionar um `COPY` dessa pasta no `Dockerfile.loaders`.
- **Loaders ligados:** sem eles o Redis não é populado, e a coleta sob demanda do `all_sync` estoura o timeout (resposta 202 ou parcial).
- **`HUB_URL`:** a analytics API chama o Hub pela porta 8000. Se ela continuar rodando fora do Docker, `http://localhost:8000` funciona. Se for para o Docker, usar `http://bsiw-hub:8000`.
- **Ainda não testado:** o Docker não estava acessível quando isso foi desenhado. Nada acima foi rodado de verdade.

---

## Verificar: TTL e retenção (Kafka e Redis)

Hoje ninguém definiu isso de propósito. Os dois lados têm regras diferentes, e elas se afetam: a retenção do Kafka decide **até onde dá para reconstruir o Redis**.

### Redis: o que existe hoje (conferido no código)

| Chave | Limite atual | Tem TTL (`EXPIRE`)? |
|---|---|---|
| `macro:{serie}` | `zremrangebyrank(chave, 0, -30)`: mantém os 30 mais recentes (o comentário no código diz 40) | Não |
| `stock:{ticker}` | `zremrangebyrank(chave, 0, -31)`: mantém 30 | Não |
| `bank_financials:{bank_code}` | `zremrangebyrank(chave, 0, -13)`: mantém 12 | Não |
| `news:{termo}` | `ltrim(chave, 0, 15)`: mantém 16 | Não |
| `lock:{fonte}:{chave}` | `EX 60` (`LOCK_TTL`) | Sim |
| `neg:{fonte}:{chave}` | `EX 600` (`NEGATIVE_TTL`) | Sim |

- O limite é **por quantidade**, não por tempo. Uma chave de um banco que ninguém mais consulta fica no Redis para sempre.
- O Redis roda com `--appendonly yes` (AOF), então os dados sobrevivem a reinício.
- **Sem `maxmemory` nem política de despejo.** Se a memória encher, o Redis não tem regra de quem sai.

A decidir:
- [ ] Vale colocar TTL nas chaves de dados (ex.: `stock:*` expirar em X dias sem atualização)? Ou o limite por quantidade basta?
- [ ] Definir `maxmemory` e `maxmemory-policy` (ex.: `allkeys-lru` ou `volatile-ttl`) no `command` do `redis` no `docker-compose.yml`.
- [ ] Se usar TTL, o loader precisa renovar o `EXPIRE` a cada gravação, senão a chave some mesmo com dado novo chegando.
- [ ] O trim só roda quando chega mensagem nova: o que já está no Redis acima do limite não é aparado sozinho.
- [ ] Alinhar o comentário do `macro_loader` ("40 mais recentes") com o número real (30).

Conferir o que existe de fato no Redis:

```powershell
docker exec bsiw-redis redis-cli config get maxmemory
docker exec bsiw-redis redis-cli config get maxmemory-policy
docker exec bsiw-redis redis-cli ttl "stock:ITUB4"
```

`ttl` devolve `-1` quando a chave não expira e `-2` quando não existe.

### Kafka (Redpanda): retenção dos tópicos

Nada está configurado no compose. Os tópicos `raw.*` usam o padrão do Redpanda (a confirmar o valor, em geral 7 dias), e como o modo `dev-container` cria os tópicos automaticamente, ninguém escolheu isso.

Por que importa:
- Os loaders usam `auto_offset_reset="earliest"` e `enable_auto_commit=False` (commit manual). Um grupo novo, ou o Redis apagado, reconstrói tudo **a partir do que o Kafka ainda guarda**. Mensagem mais antiga que a retenção não volta.
- A retenção também limita o quanto o Kafka cresce em disco (volume `redpanda-data`).
- Os offsets do grupo `bsiw-final-sync` também têm validade: se o grupo ficar parado mais tempo que a retenção dos offsets, ele volta a ler do início.

A decidir:
- [ ] Qual retenção por tópico? Dados que mudam pouco (`raw.bank_financials`, trimestral) podem ficar mais tempo que `raw.stock_prices` (diário) ou `raw.news`.
- [ ] A retenção deve cobrir pelo menos o tempo em que você aceita ficar sem reconstruir o Redis.
- [ ] Definir limite por tamanho (`retention.bytes`) além do por tempo, para não encher o disco.
- [ ] Os 4 loaders usam o **mesmo** `group_id` (`bsiw-final-sync`). Funciona por serem tópicos diferentes, mas vale separar para controlar offsets de cada um.

Conferir o que existe de fato no Redpanda:

```powershell
docker exec bsiw-redpanda rpk topic list
docker exec bsiw-redpanda rpk topic describe raw.news -c
docker exec bsiw-redpanda rpk cluster config get log_retention_ms
docker exec bsiw-redpanda rpk group describe bsiw-final-sync
```

Mudar a retenção de um tópico (exemplo, 30 dias):

```powershell
docker exec bsiw-redpanda rpk topic alter-config raw.news --set retention.ms=2592000000
```

### Juntando os dois

```text
Kafka (retenção)  ──►  define até onde dá para REPROCESSAR
Redis (limite/TTL) ──►  define o que fica DISPONÍVEL para a API
```

Se a retenção do Kafka for menor que o tempo que o dado precisa existir no Redis, apagar o Redis significa perder o dado de vez. Se for bem maior, o Kafka vira o "histórico" e o Redis só o cache recente. Escolher qual dos dois é o papel de cada um.
