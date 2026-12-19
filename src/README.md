# BSIW — Integration Hub (coletores)

API de ingestão: busca os dados nas fontes externas (Banco Central, brapi.dev e NewsAPI) e publica cada
resultado num tópico Kafka. Não guarda nada: quem consome os tópicos e grava no Redis são os loaders de
`src_analytics_api/loaders/`.

| Pasta / arquivo | O que tem |
|---|---|
| `main.py` | app FastAPI: liga o producer Kafka no startup e registra as rotas de ingestão |
| `collectors/` | uma pasta por fonte: a rota (`endpoint*.py`) e quem chama a API externa |
| `services/` | orquestra a coleta e publica no Kafka; as rotas só chamam o service |
| `schemas/` | modelos Pydantic de request e response das rotas |
| `core/` | configuração (`.env`), producer Kafka e cliente HTTP compartilhado |
| `utils/` | logging, medição de tempo e helpers antigos |
| `scripts/` | `discovery_banks.py`, que monta o seed de bancos |
| `data/seeds/` | `dim_bank_seed.csv`, a lista de bancos usada por todo o projeto |
| `testes/` | notebook de rascunho (vazio) |
| `logs/` | logs gerados em execução; não vão para o Git |

## Fluxo

```
POST /v1/ingest/...  ->  services/  ->  collectors/  ->  API externa
                                  \->  Kafka (raw.*)  ->  loaders (src_analytics_api)  ->  Redis
```

| Rota | Fonte | Tópico Kafka |
|---|---|---|
| `POST /v1/ingest/macro-indicators` | BCB, séries SGS | `raw.macro_indicators` |
| `POST /v1/ingest/bank-financials` | BCB, IF.data | `raw.bank_financials` |
| `POST /v1/ingest/stock-prices` | brapi.dev | `raw.stock_prices` |
| `POST /v1/ingest/news-api` | NewsAPI | `raw.news` |

Com `KAFKA_ENABLED=false` no .env (padrão) os eventos só vão para o log; nada é publicado.

## Subir com Docker

Precisa da infra (`docker-compose.yml`, com Redpanda e Redis) no ar e do `.env` na raiz.

```powershell
docker compose -f docker/docker-compose-collector.yml up -d --build
```

A API fica em http://127.0.0.1:8000 (documentação em `/docs`). No container o Kafka já vem ligado
(`KAFKA_ENABLED=true`, `redpanda:9092`).

## Subir sem Docker

Os imports são relativos a `src/` (`from core...`), então rode de dentro dela:

```powershell
cd src; uvicorn main:app --reload --port 8000
```

## Variáveis de ambiente

Lidas do `.env` da raiz por `core/config.py`:

| Variável | Para quê |
|---|---|
| `URL_IPCA_ACUM_12`, `URL_SELIC_LAST12` | obrigatórias (usadas pelos coletores legados) |
| `BRAPI_TOKEN` | token da brapi.dev |
| `NEWS_KEY` | chave da NewsAPI |
| `KAFKA_ENABLED`, `KAFKA_BOOTSTRAP_SERVERS` | liga o Kafka e diz onde ele está (padrão `localhost:19092`) |
