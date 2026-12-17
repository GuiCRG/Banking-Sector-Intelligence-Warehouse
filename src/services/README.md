# BSIW — Services (Hub)

Onde fica a lógica de cada ingestão. A rota só chama o service; o service chama o coletor, monta o evento e
publica no Kafka.

| Arquivo | Função | Tópico |
|---|---|---|
| `macro_services.py` | `execute_macro_ingestion` | `raw.macro_indicators` |
| `micro_services.py` | `execute_ifdata_ingestion` | `raw.bank_financials` |
| `stock_services.py` | `execute_stock_ingestion` | `raw.stock_prices` |
| `news_api_services.py` | `execute_news_ingestion` | `raw.news` |

## O que cada service devolve

`status: "accepted"` e uma lista `results` com um item por série, banco, ticker ou termo:

| Fonte | Status de cada item |
|---|---|
| cotações | `ok`, `not_found` (a brapi não devolveu) ou `failed` |
| notícias | `ok`, `empty` (nenhum artigo) ou `failed` |
| IF.data | eventos publicados e `unstable_status`; bancos que falharam vão em `failures` |
| macro | `data` ou `error` por série |

A Analytics API usa `not_found` e `empty` para saber que um dado não existe e parar de pedir de novo.

## Formato dos eventos

Cada service normaliza o dado bruto da fonte antes de publicar: campos em `snake_case` e um campo `source`
(`bcb_ifdata`, `brapi`, `newsapi`…). Para notícias, vai um evento por termo com a lista de artigos.
