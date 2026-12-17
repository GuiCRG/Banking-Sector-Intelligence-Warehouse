# BSIW — Routes (Analytics API)

Uma rota por fonte, mais a `/all-sync/`. Todas leem do Redis e, se faltar dado, chamam `garantir_dado` (veja
`core/README.md`).

| Arquivo | Rota | Chave no Redis |
|---|---|---|
| `all_sync.py` | `GET /all-sync/?banco=…` | todas as abaixo |
| `stock_prices.py` | `GET /stock-prices/?key=ITUB4` | `stock:{ticker}` |
| `bank_financials.py` | `GET /bank-financials/?key=ITUB4` | `bank_financials:{bank_code}` |
| `macro_indicators.py` | `GET /macro-indicators/?key=…` | `macro:{serie}` |
| `news.py` | `GET /news/?key=itaú` | `news:{termo tratado}` |

## /all-sync/

O usuário digita o banco do jeito que quiser (`itau`, `Itaú`, `ITUB4` ou o CNPJ-8). A rota procura no seed
(`src/data/seeds/dim_bank_seed.csv`), primeiro por ticker ou CNPJ exato e depois pelo nome, e junta todos os
tickers do mesmo CNPJ. Depois lê os quatro blocos e, para cada bloco vazio, aciona a coleta. Todos os blocos são
coletados ao mesmo tempo.

Banco sem ação na B3 (sem ticker no seed, ou ticker que a brapi não reconhece) volta com
`stock_prices: {"disponivel": false, ...}` em vez de erro.

## Notícias

A chave do Redis é o termo sem acento, em minúsculas e sem pontuação (`tratar_texto`), a mesma regra do
`news_loader`. O termo original, com acento, é o que vai para a NewsAPI.

## Código antigo

Cada arquivo ainda guarda, comentada, a versão que só lia o Redis, sem coleta sob demanda.
