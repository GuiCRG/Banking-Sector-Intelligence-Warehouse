<h1 align="center">🏦 Banking Sector Intelligence Platform</h1>

<p align="center">
  <strong>Arquitetura orientada a APIs com ingestão sob demanda e mensageria</strong><br>
  <em>Inteligência sobre o setor bancário brasileiro — macroeconomia, balanços, mercado e notícias em um só lugar.</em>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white">
  <img alt="Pydantic" src="https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white">
  <img alt="Redpanda / Kafka" src="https://img.shields.io/badge/Redpanda%20%2F%20Kafka-E2401B?style=for-the-badge&logo=apachekafka&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white">
</p>

<p align="center">
  <img alt="status" src="https://img.shields.io/badge/status-em%20desenvolvimento-yellow?style=flat-square">
  <img alt="dados" src="https://img.shields.io/badge/dados-100%25%20p%C3%BAblicos%20e%20reais-success?style=flat-square">
</p>

---



## 📌 Sobre o projeto

Este projeto constrói uma **plataforma de inteligência sobre o setor bancário brasileiro**, combinando dados
macroeconômicos oficiais, dados financeiros de instituições, cotações de mercado e notícias.

O diferencial da arquitetura é que o produto final entregue **não é um data warehouse ou um dashboard,
mas um conjunto de APIs próprias**, projetadas e versionadas, que buscam os dados nas fontes **sob demanda**, no
momento em que são acionadas, sem banco de dados intermediário.

> **Nome e sigla.** O projeto se chama *Banking Sector Intelligence Platform*. O prefixo técnico `bsiw` (rede
> `bsiw_default`, containers `bsiw-*`, `group_id` `bsiw-final-sync`) vem do nome antigo, *Banking Sector Intelligence
> **W**arehouse*, e foi mantido para não recriar a infraestrutura. Hoje **não existe warehouse**: os dados passam
> pelo Kafka e ficam num cache em Redis com os itens mais recentes, sem histórico completo (veja a seção
> *Infraestrutura de dados*).

> **Pergunta de negócio**
> Como indicadores macroeconômicos (Selic, IPCA, câmbio) e as notícias se relacionam com o
> desempenho financeiro e a percepção de risco de cada banco listado na B3 ao longo do tempo?

**Público-alvo simulado:** analistas de risco de crédito, áreas de investimento e fintechs que precisam consultar,
num só lugar, os dados macro, financeiros, de mercado e as notícias de uma instituição financeira.

---

## 🗂️ Fontes de dados

Todas as fontes são **públicas, oficiais ou de acesso gratuito** — o que garante dado real e verificável.

| Fonte | Fornece | Acesso |
|---|---|---|
| **BCB SGS API** | Selic, CDI, IPCA, câmbio PTAX, inadimplência agregada, spread, PDD | Pública, sem chave |
| **BCB IF.data** | Dados individuais por instituição: Ativo Total, Lucro Líquido e Índice de Basileia (contas padrão do coletor) | Pública, sem chave. Baixada para um **cache local** em Parquet (veja [Cache do IF.data](#-cache-do-ifdata)) |
| **Brapi.dev** | Cotação, volume e múltiplos de ações de bancos listados na B3 | Gratuita, chave opcional |
| **NewsAPI** | Notícias sobre o setor bancário | Free tier, chave necessária |

---

## 🧭 Princípio arquitetural: *APIs como produto*

A decisão central do projeto é **inverter a ordem usual de um pipeline de dados**. Em vez de tratar a API como
uma camada fina sobre um banco de dados, **cada estágio do pipeline é exposto e mediado por uma API própria**,
com contrato, validação e documentação OpenAPI. Os dados são buscados nas fontes **sob demanda**, quando a rota
é acionada.

```mermaid
flowchart LR
    subgraph EXT["🌐 Fontes externas"]
        A1["BCB SGS"]
        A2["BCB IF.data"]
        A3["Brapi.dev"]
        A4["NewsAPI"]
    end

    subgraph ING["⚡ Ingestion API · FastAPI"]
        B["POST /v1/ingest/*<br/>validação Pydantic"]
    end

    subgraph MSG["📨 Kafka / Redpanda"]
        C1["raw.macro_indicators"]
        C2["raw.bank_financials"]
        C3["raw.stock_prices"]
        C4["raw.news"]
    end

    subgraph LOAD["🔄 Loaders · consumers Kafka"]
        L["macro · stock · news · bank_financials"]
    end

    subgraph CACHE["🧠 Redis"]
        R[("macro:* · stock:* · bank_financials:* · news:*")]
    end

    subgraph SERVE["🚀 Query / Analytics API"]
        F1["GET /all-sync · rotas por fonte"]
    end

    A1 & A2 & A3 & A4 --> B --> C1 & C2 & C3 & C4 --> L --> R --> F1
    F1 -. "dado ausente: lock + POST + polling" .-> B
```

> **Dois caminhos, um sentido:** a Ingestion API **escreve** (fonte → Kafka) e os loaders **materializam** o
> resultado no Redis. A Analytics API **só lê** do Redis. Quando o dado pedido ainda não está lá, ela aciona a
> Ingestion API, espera o dado chegar pelo caminho Kafka → loader → Redis e só então responde
> (veja [Coleta sob demanda](#-coleta-sob-demanda-quando-o-dado-não-está-no-redis)).


## Como rodar local

uvicorn main:app --reload
## 



### 1️⃣ Ingestion API
Recebe os dados brutos de cada fonte externa (via coletores assíncronos) e os publica no Kafka após validação
e normalização.

```http
POST /v1/ingest/macro-indicators
POST /v1/ingest/bank-financials
POST /v1/ingest/stock-prices
POST /v1/ingest/news-api
```

- Validação de payload com **Pydantic**
- **Versionamento de rota** (`/v1/...`) para evolução do contrato

### 2️⃣ Query / Analytics API
Serve os dados já materializados no **Redis** pelos loaders. É uma aplicação FastAPI separada da Ingestion API
(pasta `src_analytics_api/`), que só **lê** do Redis e, quando falta dado, aciona a Ingestion API
(veja [Coleta sob demanda](#-coleta-sob-demanda-quando-o-dado-não-está-no-redis)).

**Rotas implementadas**

```http
GET /all-sync/?banco=itau                      # tudo de um banco numa chamada (macro + balanço + cotações + notícias)
GET /stock-prices/?key=ITUB4                   # cotações de um ticker
GET /bank-financials/?key=ITUB4                # balanço trimestral de um banco (IF.data)
GET /macro-indicators/?key=ipca_variacao_mensal   # uma série macro
GET /news/?key=itau                            # notícias de um termo
```

Parâmetros comuns:

| Parâmetro | Padrão | O que faz |
|---|---|---|
| `banco` (só `/all-sync/`) | — | Nome, ticker ou CNPJ-8 (`itau`, `Itaú`, `ITUB4`, `60872504`). É resolvido pelo seed `dim_bank_seed.csv` |
| `key` (rotas por fonte) | — | Chave da fonte: ticker, `bank_code`, nome da série ou termo de busca |
| `start` / `stop` | `0` / `-1` | Intervalo de índices lido do Redis (`-1` = até o fim) |
| `coletar` | `true` | `false` = só lê o cache e **nunca** aciona a Ingestion API |

#### Exemplo de resposta do `/all-sync/`

```jsonc
// GET /all-sync/?banco=itau
{
  "banco": { "consulta": "itau", "nome": "ITAÚ UNIBANCO HOLDING S.A.", "cnpj_8": "60872504", "tickers": ["ITUB4"] },
  "sem_dados_no_redis": ["news"],          // blocos que continuaram vazios depois da coleta
  "macro_indicators": { "taxa_selic_efetiva_diaria": { "count": 30, "items": ["..."] } },
  "bank_financials":  { "ITUB4": { "count": 12, "items": ["..."] } },
  "stock_prices":     { "ITUB4": { "count": 30, "items": ["..."] } },
  "news": {},
  "coleta": { "news": "timeout" }          // só aparece quando houve coleta sob demanda
}
```

#### 🔎 Como o `banco` é resolvido

O `/all-sync/` traduz o texto digitado em um banco do seed (`dim_bank_seed.csv`, veja [Seed de bancos](#-seed-de-bancos)):

1. **Ticker ou CNPJ-8 exatos** têm prioridade (`ITUB4`, `60872504`, `18236120`).
2. Senão, o texto é procurado nos nomes `nome_ifdata` e `nome_brapi`, sem acento e sem diferenciar maiúsculas
   (`itau`, `Itaú`, `nu pagamentos`).
3. Se o texto bate com **mais de um CNPJ**, a resposta é `422` com a lista de candidatos. Se não bate com nenhum,
   `404` (`Banco '...' nao encontrado no seed`), e **nenhuma coleta é acionada**.

> ⚠️ `?banco=Nubank` dá `404`, porque "nubank" não aparece em nenhum nome do seed. Use o ticker `roxo34`, o CNPJ-8
> `18236120` ou `nu pagamentos`.

#### 📉 Banco sem ação na Brapi

Nem todo banco do seed tem ação negociada. Para quem **não tem ticker** no seed (o `bank_code` é o próprio CNPJ-8),
ou cujo ticker a Brapi não reconhece, o bloco `stock_prices` responde com um aviso em vez de ficar vazio:

```jsonc
// GET /all-sync/?banco=<cnpj_8 de um banco sem ticker>
{
  "banco": { "consulta": "...", "nome": "...", "cnpj_8": "...", "tickers": [] },
  "sem_dados_no_redis": [],
  "macro_indicators": { "...": "..." },
  "bank_financials": { "...": "..." },
  "stock_prices": { "disponivel": false, "motivo": "nao existe acao na brapi para este banco" },
  "news": { "...": "..." }
}
```

- **Não aciona o Hub** para ações quando o banco não tem ticker.
- O bloco sem ação **não conta** como "faltando no Redis": não entra em `sem_dados_no_redis` e, sozinho, não faz a
  resposta virar `404` ou `202`.
- Vale também quando o banco **tem** ticker no seed, mas o Hub responde `not_found` (a Brapi não reconhece).
- Funciona igual com `coletar=false`.

#### 🔁 Coleta sob demanda: quando o dado não está no Redis

O Redis é populado de forma **assíncrona** (Hub → Kafka → loader → Redis). Por isso, depois de acionar a coleta,
não dá para ler o Redis na hora: o `202` da Ingestion API só confirma que o evento foi **publicado no Kafka**, não
que o loader já gravou. O fluxo, implementado em `src_analytics_api/core/collector_service.py`, é:

```text
GET /all-sync/?banco=itau   (ou qualquer rota por fonte)
  1. Lê o Redis e descobre quais blocos vieram vazios
  2. Para cada bloco vazio, pega um LOCK:  SET lock:{fonte}:{chave} 1 NX EX 60
        └─ só UM request coleta cada fonte+chave; os demais pulam direto para o passo 4
  3. Quem ganhou o lock faz POST na Ingestion API (só dos blocos vazios, em paralelo)
  4. POLLING: pergunta ao Redis "já chegou?" a cada 500 ms, por até 30 s
  5. Relê o Redis e responde (parcial, se algum bloco não chegou a tempo)
```

**Por que lock.** Com o Redis vazio, duas chamadas simultâneas disparariam duas coletas iguais e gastariam a cota
da Brapi e da NewsAPI. `SET ... NX` só grava se a chave ainda não existe e é atômico no Redis, então só um request
ganha. `EX 60` faz a trava expirar sozinha, para um processo que morreu não bloquear aquela coleta para sempre.
O lock é por (fonte, chave) e **compartilhado** por todas as rotas: se `/stock-prices/` e `/all-sync/` pedirem
`ITUB4` ao mesmo tempo, só uma coleta acontece.

**O que cada fonte manda para a Ingestion API**

| Fonte | Chave no Redis | POST na Ingestion API | Payload |
|---|---|---|---|
| Cotações | `stock:{ticker}` | `/v1/ingest/stock-prices` | `tickers=[ticker]` |
| Balanços | `bank_financials:{bank_code}` | `/v1/ingest/bank-financials` | `identifiers=[bank_code]` |
| Notícias | `news:{termo tratado}` | `/v1/ingest/news-api` | `termos=[termo original]` |
| Macro | `macro:{serie}` | `/v1/ingest/macro-indicators` | `{}` (conjunto padrão de séries) |

- **News:** o termo enviado à NewsAPI é o original (com acento); a chave lida no Redis usa `tratar_texto(termo)`,
  a mesma regra do `news_loader`, então os dois lados batem.
- **Macro é global:** não depende do banco. A coleta só dispara se não existir **nenhuma** série `macro:*`. Pedir
  uma série que não existe, com as outras já carregadas, retorna `404` sem recoletar.
- **Cotações no `/all-sync/`:** o lock é por ticker, então um banco com vários tickers gera um POST por ticker.

**Respostas HTTP**

| Código | Quando |
|---|---|
| `200` | Dado disponível (do cache ou depois da coleta) |
| `202` | Coleta em andamento: o dado não chegou dentro do prazo (`{"status": "coletando"}`). Tente de novo em instantes |
| `404` | A chave não existe (ticker/`bank_code` fora do seed, ou a Ingestion API não encontrou dados) |
| `422` | `/all-sync/`: o texto do banco bate com mais de uma instituição (a resposta lista os candidatos) |
| `502` | Falha ao acionar a Ingestion API. O lock é liberado para a próxima tentativa |
| `503` | `/all-sync/`: seed de bancos não encontrado |

**Proteções**
- **Chave inválida não aciona coleta:** ticker ou `bank_code` fora do seed retorna `404` direto, sem chamar a
  Ingestion API.
- **Cache negativo:** se a Ingestion API responder que não achou nada (`not_found`/`empty`), isso é lembrado por
  10 minutos (`NEGATIVE_TTL`), para ninguém gastar a cota com `?key=XYZ`.
- **`coletar=false`:** consulta só o cache, útil para dashboards que consultam muito.

**Configuração** (variáveis de ambiente, todas opcionais):

| Variável | Padrão | Significado |
|---|---|---|
| `HUB_URL` | `http://localhost:8000` | Endereço da Ingestion API |
| `POLL_INTERVAL` | `0.5` | Segundos entre cada "já chegou?" |
| `POLL_TIMEOUT` | `30` | Prazo total (POST + polling), em segundos |
| `LOCK_TTL` | `60` | Duração do lock, em segundos |
| `NEGATIVE_TTL` | `600` | Quanto tempo lembrar que uma chave não existe, em segundos |

> ⚠️ **Os loaders precisam estar rodando.** Sem eles, o dado nunca chega ao Redis e a coleta sob demanda termina
> em `202` (ou resposta parcial no `/all-sync/`).

#### 🗝️ Chaves no Redis

Os loaders gravam e mantêm só os itens mais recentes de cada chave:

| Chave | Tipo | Comando | Itens mantidos | Tópico de origem |
|---|---|---|---|---|
| `macro:{serie}` | sorted set (score = data) | `ZADD` + `ZREMRANGEBYRANK` | 30 | `raw.macro_indicators` |
| `stock:{ticker}` | sorted set (score = data) | `ZADD` + `ZREMRANGEBYRANK` | 30 | `raw.stock_prices` |
| `bank_financials:{bank_code}` | sorted set (score = data) | `ZADD` + `ZREMRANGEBYRANK` | 12 | `raw.bank_financials` |
| `news:{termo tratado}` | lista | `LPUSH` + `LTRIM` | 16 | `raw.news` |
| `lock:{fonte}:{chave}` | string | `SET NX EX` | — (expira em 60 s) | coleta sob demanda |
| `neg:{fonte}:{chave}` | string | `SET EX` | — (expira em 10 min) | coleta sob demanda |

O limite é por **quantidade**, não por tempo: as chaves de dados não têm TTL. Veja `PROXIMOS_PASSOS.md` para a
discussão de TTL, `maxmemory` e retenção do Kafka.

---

## 🏗️ Infraestrutura de dados

Kafka e Redis são **infraestrutura de suporte às APIs**, não o produto final entregue. Não há banco de dados
relacional: os dados são buscados nas fontes sob demanda, passam pelo Kafka e ficam num cache em Redis que a
Analytics API consulta.

**📨 Mensageria — Kafka**

Cada fonte publica em um tópico próprio (`raw.macro_indicators`, `raw.bank_financials`, `raw.stock_prices`,
`raw.news`). O Kafka desacopla a Ingestion API de quem consome os dados e permite **replay** dos eventos sem nova
chamada às APIs externas. A chave da mensagem (`bank_code`, `ticker`, `indicator` ou `term`) decide a partição,
então os eventos do mesmo banco ou ticker ficam em ordem.

**🔄 Loaders (consumers)**

Quatro processos contínuos em `src_analytics_api/loaders/`, um por tópico, que consomem o Kafka e gravam no Redis:

| Loader | Tópico | Grava em |
|---|---|---|
| `macro_loader` | `raw.macro_indicators` | `macro:{serie}` |
| `stock_loader` | `raw.stock_prices` | `stock:{ticker}` |
| `bank_financials_loader` | `raw.bank_financials` | `bank_financials:{bank_code}` |
| `news_loader` | `raw.news` | `news:{termo tratado}` |

- Usam `auto_offset_reset="earliest"` e **commit manual** (`enable_auto_commit=False`): o offset só avança depois
  que o dado foi gravado no Redis. Se o loader cair no meio, a mensagem é reprocessada, não perdida.
- Com o Redis vazio (ou um grupo novo), eles reconstroem o cache a partir do que o Kafka ainda retém.
- Leem o endereço do Kafka em `KAFKA_BOOTSTRAP_SERVERS` e o do Redis em `REDIS_URL` (padrões `localhost:19092` e
  `redis://localhost:6379`). No Docker, o compose sobrescreve os dois com os nomes dos serviços.
- `bank_financials_loader` ignora (com aviso no log) a mensagem de um banco cuja lista `records` veio **vazia**
  (por exemplo, quando o IF.data não tem aquele período), em vez de travar.

**👥 Consumer groups (ponto em aberto)**

Hoje os quatro loaders usam o **mesmo** `group_id` (`bsiw-final-sync`), mas cada um lê um tópico diferente. Um
consumer group é uma equipe que divide as partições de uma lista de tópicos, então membros com tópicos diferentes no
mesmo grupo **fazem o grupo inteiro rebalancear** a cada entrada, saída ou reinício, e o log mostra
`Heartbeat failed for group bsiw-final-sync because it is rebalancing`.

- Não há perda de dado (o offset é guardado por grupo, tópico e partição), mas cada rebalanceamento **pausa** o
  consumo dos quatro loaders, pode atrasar a coleta sob demanda (resposta `202` ou parcial) e, como o commit é manual,
  pode reprocessar um lote. Nos `zadd` é inofensivo; no `news_loader` (`lpush`) um artigo pode entrar duas vezes.
- A solução é **um grupo por loader** (ainda não aplicada).

| Loader | Tópico | `group_id` hoje | `group_id` recomendado |
|---|---|---|---|
| `macro_loader` | `raw.macro_indicators` | `bsiw-final-sync` | `bsiw-loader-macro` |
| `stock_loader` | `raw.stock_prices` | `bsiw-final-sync` | `bsiw-loader-stock` |
| `news_loader` | `raw.news` | `bsiw-final-sync` | `bsiw-loader-news` |
| `bank_financials_loader` | `raw.bank_financials` | `bsiw-final-sync` | `bsiw-loader-bank` |



**🧠 Cache — Redis**

O Redis guarda a visão mais recente de cada fonte (sorted sets ordenados por data; lista para notícias) e é o
**único** lugar que a Analytics API lê. Roda com persistência em disco (`--appendonly yes`) e tem o
**Redis Insight** para inspecionar as chaves. As chaves de dados são limitadas por quantidade (30, 30, 12 e 16 itens
por chave), ainda sem TTL por tempo.

### 🐳 Docker

A stack roda em **quatro Docker Compose independentes**, todos na mesma rede (`bsiw_default`), que é criada pelo
compose da infraestrutura. Cada compose pode subir, atualizar e derrubar sem afetar os outros.

| Compose (`docker/`) | O que sobe | Container | Porta | Dockerfile |
|---|---|---|---|---|
| `docker-compose.yml` | Redpanda, Redpanda Console, Redis e Redis Insight | `bsiw-redpanda`, `bsiw-console`, `bsiw-redis`, `bsiw-redis-insight` | 19092, 8090, 6379, 5540 | imagens oficiais |
| `docker-compose-collector.yml` | **Hub** (Ingestion API) | `bsiw-hub-collector` | 8000 | `dockerfile.hub` |
| `docker-compose-loaders.yml` | os **4 loaders** (Kafka → Redis), uma imagem por loader | `bsiw-loader-macro`, `-stock`, `-news`, `-bank` | — | `dockerfile.loader` (`ARG LOADER`) |
| `docker-compose-analytics.yml` | **Analytics API** | `bsiw-analytics` | 8001 | `dockerfile.analytics` |

**Como os containers se enxergam**
- Dentro da rede, o endereço é o **nome do serviço** (`redpanda:9092`, `redis:6379`) ou do container
  (`bsiw-hub-collector:8000`). `localhost` dentro de um container é o próprio container e **não funciona**.
- Os compose sobrescrevem as variáveis: `KAFKA_BOOTSTRAP_SERVERS=redpanda:9092`, `REDIS_URL=redis://redis:6379`
  (loaders) / `redis://redis:6379/0` (analytics) e `HUB_URL=http://bsiw-hub-collector:8000` (analytics).
- Para `docker exec`, use o nome do **container** (`bsiw-redis`, `bsiw-redpanda`), não o do serviço.
- Só o Hub recebe o `.env` (`env_file`), porque só ele precisa de `BRAPI_TOKEN` e `NEWS_KEY`. O `.env` nunca entra
  em nenhuma imagem (`.dockerignore`).

**O que cada imagem copia**
- **Hub:** `requirements.txt` e `src/`. Roda `uvicorn main:app` na porta 8000 a partir de `/app/src`.
- **Loaders:** só `__init__.py` e o arquivo do loader escolhido em `ARG LOADER` (`macro`, `stock`, `news` ou
  `bank_financials`). Cada loader é uma imagem separada (`bsiw/loader-<x>:latest`), então dá para atualizar um só.
- **Analytics:** `src_analytics_api/` e o seed de bancos (`src/data/seeds/`), que a API lê em
  `/app/src/data/seeds/`. Roda `uvicorn main:app` na porta 8001 a partir de `/app/src_analytics_api`.
- Todas usam `python:3.13-slim` e o `requirements.txt` da raiz.

**Subir (a ordem importa)**

```bash
docker compose -f docker/docker-compose.yml up -d
docker compose -f docker/docker-compose-collector.yml up -d --build
docker compose -f docker/docker-compose-loaders.yml up -d --build
docker compose -f docker/docker-compose-analytics.yml up -d --build
```

Atualizar só um loader: `docker compose -f docker/docker-compose-loaders.yml up -d --build loader-news`. Só mudou o
`.env` do Hub (sem reconstruir): `... up -d --force-recreate hub`. O manual completo, com diagnóstico e cuidados,
está em [`docs/MANUAL_DOCKER.md`](docs/MANUAL_DOCKER.md).

> ⚠️ Reconstruir (`--build`) ou recriar (`--force-recreate`) o Hub **apaga o cache do IF.data** que estiver dentro
> do container. Um `docker restart` mantém. Veja [Cache do IF.data](#-cache-do-ifdata).

### 🏦 Seed de bancos

O seed `src/data/seeds/dim_bank_seed.csv` é o cadastro que liga **banco ↔ CNPJ-8 ↔ ticker**. Ele é usado pelo
coletor do IF.data (`bank_code → cnpj_8`), pela validação do `garantir_dado` (chave fora do seed não aciona coleta) e
pelo `/all-sync/` (resolve o texto digitado).

**CNPJ-8** são os 8 primeiros dígitos do CNPJ, a raiz que identifica a **instituição** (os 4 seguintes dizem a
unidade e os 2 últimos são verificadores). É a chave que o IF.data e o cadastro do BCB usam, e é mais estável que o
nome, que varia por fonte, acento e abreviação. O campo é **texto**: zeros à esquerda importam (Banco do Brasil é
`00000000`).

| Coluna | Significado |
|---|---|
| `bank_code` | O **ticker** da ação, quando existe; senão, o próprio **CNPJ-8** |
| `cnpj_8` | Raiz do CNPJ usada no IF.data |
| `nome_ifdata` / `nome_brapi` | Nome no cadastro do BCB / na Brapi (usados na busca do `/all-sync/`) |
| `segmento` | Segmento do cadastro do BCB |
| `score` | Nota do casamento por nome; `100` para os que vêm direto do cadastro |

**Conteúdo atual: 600 instituições** (30 linhas com ticker e 570 só com CNPJ).

- **Origem:** o cadastro do BCB (competência 2024-12), e não a Brapi. Entram as instituições **ativas** que têm
  *Ativo Total* no IF.data **prudencial** em 2024-12 (o escopo que o coletor usa), exceto cooperativas de crédito.
- **Segmentos mais comuns:** Instituição de Pagamento (117), Crédito Direto (97), Banco Múltiplo (82), Distribuidora
  de TVM (63), Corretora de Câmbio (51), SCFI (51), Banco Comercial (11), Banco de Investimento (5). A coluna
  `segmento` permite filtrar o que não interessa.
- **Banco sem ticker:** `bank_code` = CNPJ-8, e o `/all-sync/` responde "nao existe acao na brapi" no bloco de ações.
- **Legado:** o seed anterior (29 linhas, 14 bancos, gerado a partir da Brapi) está em
  `src/data/seeds/legado/dim_bank_seed.csv`. Dois erros dele foram corrigidos no novo: `BBAS3`/`BBAS3F` apontavam
  para o Banco da China Brasil (correto: `00000000`, Banco do Brasil) e `BMGB4`/`BMGB4F` para o BMG **Consignado**
  (correto: `61186680`, Banco BMG S.A.).

**Por que o seed antigo era pequeno.** O `src/scripts/discovery_banks.py` parte da Brapi (setor `Finance`, 100
tickers) e filtra quatro vezes: só o que a Brapi devolve; casamento por nome com nota mínima (`--min-score 80`);
`--somente-bancos` (Múltiplo, Comercial, Investimento); e só quem tem ação na B3. Nomes de pregão abreviados
(`BCO BRASIL S.A.`), holdings estrangeiras (`INTER CO INC`) e instituições de pagamento ficam de fora ou casam errado.

> ⚠️ O `discovery_banks.py` **sobrescreve** o seed. Faça uma cópia antes. Para rodar no container do Hub:
> `docker exec -it bsiw-hub-collector bash -c 'python scripts/discovery_banks.py --limit 300 --min-score 70 --brapi-token "$BRAPI_TOKEN"'`
> e traga o resultado com `docker cp`, porque o arquivo dentro do container se perde no rebuild. **Revise** o CSV
> (principalmente as notas baixas) antes de usar.

Cada imagem (Hub e Analytics) **guarda a sua própria cópia do seed**: depois de trocar o arquivo, reconstrua as duas.

### 📥 Cache do IF.data

O IF.data não é consultado a cada requisição. A biblioteca `ifdata-bcb` **baixa** os arquivos do BCB uma vez
(`bcb.ifdata.collect(...)`, `bcb.cadastro.collect(...)`) para um cache local em Parquet e o `read()` consulta esse
cache com DuckDB. O coletor só **lê**: se os períodos não foram baixados antes, o `bank_financials` não encontra nada.

| Onde | Caminho padrão |
|---|---|
| Linux / container | `~/.cache/py-bacen` (no container, `/root/.cache/py-bacen`) |
| Windows | `%LOCALAPPDATA%\py-bacen\Cache` |
| Qualquer um | variável `BACEN_DATA_DIR` (também `BACEN_MAX_WORKERS`, `BACEN_REQUEST_TIMEOUT`) |

Estrutura: `ifdata/valores/ifdata_val_AAAAMM.parquet` (lucro, ativo, Basileia) e `ifdata/cadastro/ifdata_cad_AAAAMM.parquet`.
Os dois são necessários, porque o coletor pede `segmento` e `uf` do cadastro.

Para baixar dentro do container do Hub (cada período de valores tem uns 80 MB e leva tempo):

```bash
docker exec bsiw-hub-collector python -c "import ifdata_bcb as bcb; bcb.ifdata.collect('2022-01','2025-12'); bcb.cadastro.collect('2022-01','2025-12')"
```

**Cuidados**
- **`duckdb>=1.5,<2`** está fixo no `requirements.txt` de propósito. O DuckDB 2.x removeu o `fetchone()` de
  *relations*, que a `ifdata-bcb 1.0.0` ainda usa; o download funciona, mas o **processamento** falha e o log só
  mostra `Periodos com falha`. A biblioteca declara `duckdb>=1.5.0` sem teto, então um ambiente novo instala a 2.x.
- **Instabilidade a partir de 2025-01:** o coletor divide o range em parte estável (antes de 2025-01, falha é erro)
  e parte instável (falha é engolida e marcada `pendente_upstream_2025`).
- O cache **some** quando o container é recriado. Falta colocá-lo num volume (`BACEN_DATA_DIR`).
- Para copiar o cache do Windows para o container: `docker cp <pasta>/. bsiw-hub-collector:/root/.cache/py-bacen/`.

---

## 🧰 Stack tecnológica

| Camada | Tecnologia |
|---|---|
| APIs | **FastAPI** (Python) + **Pydantic** |
| Mensageria | **Apache Kafka** (Redpanda no ambiente local) |
| Consumers (loaders) | **aiokafka** (consumo assíncrono, commit manual) |
| Cache | **Redis** (`redis.asyncio`, sorted sets e listas) + **Redis Insight** |
| Infraestrutura local | **Docker Compose** (4 compose independentes, imagens `python:3.13-slim`) |
| Leitura do IF.data | **ifdata-bcb** + **DuckDB** (`duckdb>=1.5,<2`), cache local em Parquet |
| Documentação de API | **OpenAPI / Swagger** (gerado pelo FastAPI) |
| HTTP assíncrono / Logs | **httpx + asyncio** / **loguru** |

---

## 📁 Estrutura do repositório

```
Banking Sector Intelligence Platform/
├── docker/
│   ├── docker-compose.yml          # infra: Redpanda (Kafka) + Redpanda Console + Redis + Redis Insight
│   ├── docker-compose-collector.yml  # Hub (Ingestion API), porta 8000
│   ├── docker-compose-loaders.yml  # 4 loaders Kafka -> Redis, uma imagem por loader
│   ├── docker-compose-analytics.yml  # Analytics API, porta 8001
│   ├── dockerfile.hub
│   ├── dockerfile.loader           # ARG LOADER: macro | stock | news | bank_financials
│   └── dockerfile.analytics
├── src/                            # INGESTION API (porta 8000): coleta nas fontes e publica no Kafka
│   ├── main.py                     # App FastAPI: lifespan do Kafka + routers
│   ├── core/
│   │   ├── config.py               # Settings via Pydantic Settings (.env)
│   │   ├── http_client.py          # Cliente httpx assíncrono compartilhado
│   │   └── kafka_producer.py       # Producer real (aiokafka) ou stub por flag
│   ├── collectors/                 # Camada de acesso às fontes externas
│   │   ├── macro_bcb/              # BCB SGS — 29 séries macro
│   │   ├── micro_bcb/              # BCB IF.data — balanços por instituição
│   │   ├── brapi_api/              # Brapi.dev — cotações B3
│   │   └── news_api/               # NewsAPI — notícias do setor
│   ├── services/                   # Orquestração: coleta → normalização → Kafka
│   ├── schemas/                    # Contratos Pydantic de request/response
│   ├── data/seeds/                 # dim_bank_seed.csv (600 instituições: ticker ↔ CNPJ-8 ↔ IF.data)
│   │   └── legado/                 # seed anterior (29 linhas, 14 bancos)
│   ├── scripts/                    # discovery_banks.py e utilitários
│   └── utils/                      # logging, timing, helpers de API
├── src_analytics_api/              # ANALYTICS API: lê o Redis e aciona a coleta quando falta dado
│   ├── main.py                     # App FastAPI: lifespan do Redis + routers
│   ├── core/
│   │   ├── config.py               # REDIS_URL, HUB_URL e tempos da coleta sob demanda
│   │   ├── deps.py                 # injeta o cliente Redis nas rotas
│   │   └── collector_service.py    # coleta sob demanda: lock + POST na Ingestion API + polling
│   ├── routes/                     # all_sync, stock_prices, bank_financials, macro_indicators, news
│   └── loaders/                    # consumers Kafka -> Redis (um por tópico)
├── docs/
│   ├── MANUAL_DOCKER.md            # subir, operar, atualizar e diagnosticar a stack em Docker
│   └── FRONTEND_CONTRACT.md        # contrato de consumo da Analytics API
├── PROXIMOS_PASSOS.md              # pendências: TTL e retenção, desenho dos compose
├── requirements.txt
└── pyproject.toml
```

---

## 🚀 Como rodar

### Pré-requisitos
- Python **3.9+**
- Docker + Docker Compose (para o Kafka e o Redis locais)

### 1. Ambiente e dependências

```bash
python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt
```

### 2. Variáveis de ambiente

Crie um `.env` na raiz do projeto:

```dotenv
ENVIRONMENT=development
URL_IPCA_ACUM_12=https://api.bcb.gov.br/dados/serie/bcdata.sgs.13522/dados/ultimos/12?formato=json
URL_SELIC_LAST12=https://api.bcb.gov.br/dados/serie/bcdata.sgs.11/dados/ultimos/12?formato=json
EXTERNAL_API_TIMEOUT=5.0

BRAPI_TOKEN=seu_token_opcional
NEWS_KEY=sua_chave_newsapi

KAFKA_ENABLED=false
KAFKA_BOOTSTRAP_SERVERS=localhost:19092
KAFKA_CLIENT_ID=bsiw-ingestion-api

# Analytics API e loaders
REDIS_URL=redis://localhost:6379
HUB_URL=http://localhost:8000      # endereço da Ingestion API (coleta sob demanda)
# BACEN_DATA_DIR=/data/bacen       # onde a ifdata-bcb guarda o cache do IF.data (padrão: ~/.cache/py-bacen)
# Opcionais (valores padrão):
# POLL_INTERVAL=0.5                # segundos entre cada "já chegou?" no Redis
# POLL_TIMEOUT=30                  # prazo total da coleta sob demanda, em segundos
# LOCK_TTL=60                      # duração do lock de coleta, em segundos
# NEGATIVE_TTL=600                 # quanto tempo lembrar que uma chave não existe
```

> 💡 Com `KAFKA_ENABLED=false` a Ingestion API roda sem broker: o producer vira um *stub* que apenas loga os eventos.
> Ideal para desenvolver os coletores antes de subir a infraestrutura. Para o fluxo completo (loaders, Redis e
> Analytics API) use `KAFKA_ENABLED=true`.

### 3. Subir a infraestrutura (Kafka e Redis)

```bash
docker compose -f docker/docker-compose.yml up -d
```

| Serviço | URL |
|---|---|
| Kafka API (Redpanda) | `localhost:19092` |
| Redpanda Console | <http://localhost:8090> |
| Schema Registry | `localhost:18081` |
| Redis | `localhost:6379` |
| Redis Insight | <http://localhost:5540> |

### 4. Subir a Ingestion API

```bash
cd src && uvicorn main:app --reload
```

| Recurso | URL |
|---|---|
| API | <http://127.0.0.1:8000> |
| Swagger UI | <http://127.0.0.1:8000/docs> |
| ReDoc | <http://127.0.0.1:8000/redoc> |

### 5. Subir os loaders

Um processo por tópico, cada um num terminal, **de dentro de `src_analytics_api/`**. Eles ficam rodando e gravam
no Redis tudo o que chega no Kafka (`Ctrl+C` para parar):

```bash
cd src_analytics_api
python -m loaders.macro_loader
python -m loaders.stock_loader
python -m loaders.news_loader
python -m loaders.bank_financials_loader
```

### 6. Subir a Analytics API

Em outro terminal, também de dentro de `src_analytics_api/`. A porta `8001` é uma sugestão, porque a Ingestion API
já usa a `8000`:

```bash
cd src_analytics_api && uvicorn main:app --port 8001 --reload
```

| Recurso | URL |
|---|---|
| API | <http://127.0.0.1:8001> |
| Swagger UI | <http://127.0.0.1:8001/docs> |

> ⚠️ Ordem: infraestrutura (3) → Ingestion API (4) → loaders (5) → Analytics API (6). Sem os loaders o Redis não é
> populado, e sem a Ingestion API a Analytics API não consegue coletar dado que falta.

### 7. Testar a ingestão

```bash
curl -X POST http://127.0.0.1:8000/v1/ingest/macro-indicators -H "Content-Type: application/json" -d "{\"meses\": 12}"
```

```bash
curl -X POST http://127.0.0.1:8000/v1/ingest/stock-prices -H "Content-Type: application/json" -d "{\"tickers\": [\"ITUB4\", \"BBDC4\", \"BBAS3\"]}"
```

```bash
curl -X POST http://127.0.0.1:8000/v1/ingest/bank-financials -H "Content-Type: application/json" -d "{\"identifiers\": [\"ITUB4\"], \"start\": \"2024-01\", \"end\": \"2024-12\", \"escopo\": \"prudencial\"}"
```

### 8. Testar a consulta e a coleta sob demanda

Com tudo no ar, consulte um banco inteiro. Se o Redis estiver vazio, a API aciona a coleta e espera o dado chegar
(a primeira chamada pode levar alguns segundos):

```bash
curl "http://127.0.0.1:8001/all-sync/?banco=itau"
```

Uma fonte só:

```bash
curl "http://127.0.0.1:8001/stock-prices/?key=ITUB4"
```

Só ler o cache, sem nunca acionar a coleta:

```bash
curl "http://127.0.0.1:8001/stock-prices/?key=ITUB4&coletar=false"
```

Se a resposta for `202` (`{"status": "coletando"}`), o dado ainda não chegou ao Redis: confira se os loaders estão
rodando e repita a chamada. Para ver as chaves gravadas, abra o Redis Insight em <http://localhost:5540>.

### 9. Rodar tudo em Docker

Alternativa aos passos 4 a 6: em vez de rodar a Ingestion API, os loaders e a Analytics API na máquina, sobe cada
um num container (veja [Docker](#-docker)). Pré-requisito: o `.env` da raiz com `BRAPI_TOKEN` e `NEWS_KEY`
(o Hub o lê pelo `env_file`).

```bash
# 1. infraestrutura (cria a rede bsiw_default)
docker compose -f docker/docker-compose.yml up -d

# 2. Hub (Ingestion API) em http://localhost:8000
docker compose -f docker/docker-compose-collector.yml up -d --build

# 3. loaders (Kafka -> Redis)
docker compose -f docker/docker-compose-loaders.yml up -d --build

# 4. Analytics API em http://localhost:8001
docker compose -f docker/docker-compose-analytics.yml up -d --build
```

**Antes de pedir um banco, o Hub precisa do cache do IF.data**, senão o `bank_financials` não encontra nada. Baixe
os períodos de dentro do container (veja [Cache do IF.data](#-cache-do-ifdata)) ou copie um cache existente:

```bash
docker exec bsiw-hub-collector python -c "import ifdata_bcb as bcb; bcb.ifdata.collect('2022-01','2025-12'); bcb.cadastro.collect('2022-01','2025-12')"
```

Conferir o fluxo até o Kafka e até o Redis:

```bash
docker exec bsiw-redpanda rpk topic list                      # tópicos raw.*
docker exec bsiw-redpanda rpk group list                      # grupos dos loaders
docker exec bsiw-redis redis-cli --scan --pattern "bank_financials:*"
docker compose -f docker/docker-compose-loaders.yml logs --tail 30 loader-bank
```

> 💡 Se o Docker roda dentro do **WSL** e o projeto está no Windows, o Docker só enxerga o que está no sistema de
> arquivos do WSL. Copie o projeto para dentro dele **com o destino fora da pasta do Windows**, por exemplo
> `cd ~ && rsync -av --exclude .venv --exclude .git --exclude __pycache__ --exclude logs --exclude '*.docx' "/mnt/c/.../<pasta do projeto>/" ~/docker_project/`.
> Depois de editar o código, repita o `rsync` e reconstrua só o serviço que mudou.

> ⚠️ O código do Hub, dos loaders e da Analytics é **copiado para a imagem no build**. Mudou o código? Reconstrua
> (`--build`); só reiniciar o container não pega a mudança.

---

## 📡 Endpoints implementados

| Método | Rota | Fonte | Tópico Kafka | Status |
|---|---|---|---|---|
| `POST` | `/v1/ingest/macro-indicators` | BCB SGS | `raw.macro_indicators` | ✅ |
| `POST` | `/v1/ingest/bank-financials` | BCB IF.data | `raw.bank_financials` | ✅ |
| `POST` | `/v1/ingest/stock-prices` | Brapi.dev | `raw.stock_prices` | ✅ |
| `POST` | `/v1/ingest/news-api` | NewsAPI | `raw.news` | ✅ |

**Analytics API** (`src_analytics_api/`, lê do Redis e coleta sob demanda se faltar dado)

| Método | Rota | Chave no Redis | Coleta sob demanda | Status |
|---|---|---|---|---|
| `GET` | `/all-sync/?banco=` | as quatro abaixo, resolvidas pelo seed | ✅ (só os blocos vazios) | ✅ |
| `GET` | `/stock-prices/?key=` | `stock:{ticker}` | ✅ | ✅ |
| `GET` | `/bank-financials/?key=` | `bank_financials:{bank_code}` | ✅ | ✅ |
| `GET` | `/macro-indicators/?key=` | `macro:{serie}` | ✅ (só se não houver nenhuma série) | ✅ |
| `GET` | `/news/?key=` | `news:{termo tratado}` | ✅ | ✅ |

---

## ⚠️ Pontos de atenção e limitações conhecidas

| Tema | O que acontece | Caminho |
|---|---|---|
| **Consumer groups** | Os 4 loaders compartilham `bsiw-final-sync` e rebalanceiam o tempo todo (`Heartbeat failed ... rebalancing`) | Um `group_id` por loader |
| **Cache do IF.data** | Fica dentro do container do Hub e some em `--build` / `--force-recreate`; sem ele o `bank_financials` não acha dado | Volume com `BACEN_DATA_DIR` |
| **DuckDB 2.x** | Quebra o processamento do IF.data (`fetchone()` removido), e o log só mostra "Periodos com falha" | `duckdb>=1.5,<2` no `requirements.txt` |
| **IF.data instável** | Períodos a partir de 2025-01 podem falhar do lado do BCB | O coletor marca `pendente_upstream_2025` e segue |
| **Seed por ticker** | `bank_code` é o ticker (ou o CNPJ-8 sem ação); trocar a chave para o CNPJ afeta várias peças | Decidir o desenho antes de migrar |
| **Busca por nome** | `?banco=Nubank` dá 404, e nomes genéricos dão `422` | Apelidos no seed ou preencher `nome_brapi` |
| **Sem TTL** | As chaves de dados do Redis só têm limite por quantidade; Kafka sem retenção definida | `PROXIMOS_PASSOS.md` |
| **Sem warehouse** | O Redis guarda só os itens mais recentes, sem histórico completo | Um consumer extra gravando `raw.*` em banco relacional, se for preciso |
| **Imagem pesada** | Todas usam o `requirements.txt` completo (pandas, duckdb, ifdata-bcb), mesmo a Analytics e os loaders | `requirements` separados por serviço |

---

📝 Licença
Licença MIT

Direitos autorais (c) 2026 Guilherme-Carvalho-Rodrigues-Gomes

Fica concedida permissão, gratuitamente, a qualquer pessoa que obtenha uma cópia. deste software e arquivos de documentação associados (o "Software"), para lidar com no Software sem restrições, incluindo, sem limitação, os direitos usar, copiar, modificar, mesclar, publicar, distribuir, sublicenciar e/ou vender cópias do Software e permitir que as pessoas a quem o Software é fornecido para tal, sujeito às seguintes condições:

O aviso de direitos autorais acima e este aviso de permissão devem ser incluídos em todos os documentos. cópias ou partes substanciais do Software.

O SOFTWARE É FORNECIDO "NO ESTADO EM QUE SE ENCONTRA", SEM GARANTIA DE QUALQUER TIPO, EXPRESSA OU IMPLÍCITA. IMPLÍCITAS, INCLUINDO, MAS NÃO SE LIMITANDO ÀS GARANTIAS DE COMERCIABILIDADE, ADEQUAÇÃO A UM FIM ESPECÍFICO E NÃO VIOLAÇÃO. EM NENHUM CASO O Os autores ou detentores dos direitos autorais não serão responsabilizados por quaisquer reclamações, danos ou outros prejuízos. RESPONSABILIDADE, SEJA EM AÇÃO CONTRATUAL, EXTRACONTRATUAL OU DE OUTRA NATUREZA, DECORRENTE DE, DECORRENTE OU EM CONEXÃO COM O SOFTWARE OU O USO OU OUTRAS NEGOCIAÇÕES NO SOFTWARE.