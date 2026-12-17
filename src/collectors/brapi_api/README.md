# BSIW — Collector de cotações (brapi.dev)

Busca cotações da B3 na brapi.dev. A brapi aceita vários tickers numa mesma chamada, então a coleta é feita em
lotes de 10 tickers, com até 4 lotes ao mesmo tempo.

| Arquivo | O que tem |
|---|---|
| `endpoints.py` | rota `POST /v1/ingest/stock-prices` |
| `stock_collector.py` | `fetch_stock_prices`: divide em lotes, chama `brapi.dev/api/quote/` e junta as respostas |

## Request

```json
{ "tickers": ["ITUB4", "BBDC4"] }
```

Ticker que a brapi não devolve só gera um aviso no log; o service marca como `not_found`. O resultado vai para o
tópico `raw.stock_prices`.

## Token

Usa `BRAPI_TOKEN` do `.env`, enviado no cabeçalho `Authorization: Bearer`.

## Testar sozinho

```powershell
cd src; python -m collectors.brapi_api.stock_collector
```
