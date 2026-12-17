# BSIW — Collectors

Uma pasta por fonte externa. Cada uma tem a rota FastAPI (fina, só valida o request e chama o service em
`services/`) e o código que fala com a API de fora.

| Pasta | Fonte | Rota |
|---|---|---|
| `macro_bcb/` | Banco Central, séries temporais SGS (Selic, IPCA, câmbio, inadimplência…) | `POST /v1/ingest/macro-indicators` |
| `micro_bcb/` | Banco Central, IF.data (balanço por instituição) | `POST /v1/ingest/bank-financials` |
| `brapi_api/` | brapi.dev (cotações da B3) | `POST /v1/ingest/stock-prices` |
| `news_api/` | NewsAPI (notícias da imprensa) | `POST /v1/ingest/news-api` |

## Padrão

```
endpoint*.py  ->  services/<fonte>_services.py  ->  collector  ->  API externa
```

Todos os coletores são assíncronos e limitam a concorrência com um `asyncio.Semaphore(4)`, para não estourar
o limite de requisições das fontes. Falha em um item (um banco, um ticker, uma série) é registrada no
resultado e no log, sem derrubar a coleta dos outros.
