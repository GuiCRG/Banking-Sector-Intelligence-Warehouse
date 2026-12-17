# BSIW — Analytics API

API de leitura: o Frontend e quem mais precisar dos dados consultam aqui. Tudo é lido do Redis; se o dado não
estiver lá, a API aciona o Integration Hub (`src/`) e espera ele chegar.

| Pasta / arquivo | O que tem |
|---|---|
| `main.py` | app FastAPI: abre a conexão com o Redis e registra as rotas |
| `routes/` | uma rota por fonte e a `/all-sync/`, que junta tudo de um banco |
| `core/` | configuração, conexão com o Redis e a coleta sob demanda |
| `loaders/` | consumidores Kafka que gravam no Redis; rodam como processos à parte |
| `tests/` | notebooks de teste do consumidor e das rotas |

## Fluxo

```
Hub (src/)  ->  Kafka (raw.*)  ->  loaders/  ->  Redis  <-  routes/  <-  Frontend
   ^                                                          |
   +---------- POST quando o dado não está no Redis ----------+
```

## Subir com Docker

Precisa da infra (`docker-compose.yml`) e do Hub (`docker-compose-collector.yml`) no ar.

```powershell
docker compose -f docker/docker-compose-analytics.yml up -d --build
```

```powershell
docker compose -f docker/docker-compose-loaders.yml up -d --build
```

A API fica em http://127.0.0.1:8001 (documentação em `/docs`). Os loaders sobem um container cada.

## Subir sem Docker

Os imports são relativos a esta pasta (`from core...`), então rode de dentro dela:

```powershell
cd src_analytics_api; uvicorn main:app --reload --port 8001
```

Cada loader roda num terminal: `python -m loaders.news_loader` (veja `loaders/README.md`).

## Rotas

| Rota | O que devolve |
|---|---|
| `GET /all-sync/?banco=itau` | macro, balanço, cotações e notícias do banco numa só chamada |
| `GET /stock-prices/?key=ITUB4` | cotações de um ticker |
| `GET /bank-financials/?key=ITUB4` | balanço (IF.data) de um banco, pelo `bank_code` |
| `GET /macro-indicators/?key=taxa_selic_efetiva_diaria` | uma série macro |
| `GET /news/?key=itaú` | notícias de um termo |

Todas aceitam `start` e `stop` (fatia da lista, padrão tudo) e `coletar` (padrão `true`; com `false` só lê o
Redis e nunca aciona o Hub).

| Resposta | Quando |
|---|---|
| 200 | dado encontrado |
| 202 | o Hub foi acionado mas o dado ainda não chegou; tente de novo em instantes |
| 404 | o banco ou termo não existe, ou o Hub não achou nada |
| 422 | `/all-sync/`: o texto bate com mais de um banco (a resposta lista os candidatos) |
| 502 | não foi possível acionar o Hub |
| 503 | `/all-sync/`: seed de bancos não encontrado |

## Variáveis de ambiente

| Variável | Padrão | Para quê |
|---|---|---|
| `REDIS_URL` | `redis://localhost:6379/0` | onde está o Redis |
| `HUB_URL` | `http://localhost:8000` | onde está o Integration Hub |
| `POLL_TIMEOUT` | `30` | segundos esperando o dado chegar antes de responder 202 |
| `POLL_INTERVAL` | `0.5` | segundos entre cada consulta ao Redis enquanto espera |
| `LOCK_TTL` | `60` | segundos que dura o lock de uma coleta |
| `NEGATIVE_TTL` | `600` | segundos que a API lembra que um dado não existe |
