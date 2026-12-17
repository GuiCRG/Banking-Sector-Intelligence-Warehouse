# BSIW — Collector micro (BCB / IF.data)

Coleta o balanço de cada instituição no IF.data do Banco Central, usando a biblioteca `ifdata_bcb` (que faz as
próprias chamadas HTTP, por isso este coletor não usa `core/http_client.py`).

| Arquivo | O que tem |
|---|---|
| `endpoint.py` | rota `POST /v1/ingest/bank-financials`; responde 503 se o seed de bancos não existir |
| `ifdata_collector.py` | resolve o banco no seed, busca as contas no IF.data e normaliza cada registro |
| `teste.ipynb` | notebook de testes |

## Request

```json
{ "identifiers": ["ITUB4"], "start": "2024-06", "end": "2024-12", "escopo": "prudencial" }
```

| Campo | O que é |
|---|---|
| `identifiers` | `bank_code` do seed (ticker, ou CNPJ-8 para banco sem ação) |
| `start`, `end` | competências no formato `YYYY-MM` |
| `escopo` | `individual`, `prudencial` ou `financeiro` |

Contas coletadas por padrão: Lucro Líquido, Ativo Total e Índice de Basileia. O resultado vai para o tópico
`raw.bank_financials`.

## Faixa instável

O IF.data está instável a partir de `2025-01` (`COMPETENCIA_INSTAVEL_DESDE`). O coletor divide o período em duas
partes: falha na parte anterior a 2025-01 é erro de verdade; falha na parte a partir de 2025-01 é esperada,
fica marcada em `unstable_status` e não derruba a coleta. Cada registro sai com `data_quality` dizendo de qual
parte veio.

## Seed

O mapa `bank_code -> cnpj_8` vem de `src/data/seeds/dim_bank_seed.csv`.
