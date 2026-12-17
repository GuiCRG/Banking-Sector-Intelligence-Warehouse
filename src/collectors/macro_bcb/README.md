# BSIW — Collector macro (BCB / SGS)

Coleta séries macroeconômicas do Sistema Gerenciador de Séries Temporais (SGS) do Banco Central, todas em
paralelo.

| Arquivo | O que tem |
|---|---|
| `endpoints.py` | `fetch_bcb_series`: busca uma série SGS pelo código (`api.bcb.gov.br`) e devolve `data` ou `error` |
| `macro_bcb.py` | lista `SERIES` e `collect_all_macro_indicators`, que dispara todas de uma vez |
| `route_macro.py` | rota `POST /v1/ingest/macro-indicators` e a lista padrão `DEFAULT_SERIES_MAP` |
| `legacy/` | primeiros scripts (IPCA e Selic, um por arquivo, com `requests` síncrono); não são usados pela API |

## Séries padrão

28 séries em 7 grupos: juros e política monetária, inflação (IPCA), câmbio (PTAX), atividade econômica,
expectativas Focus, inadimplência e margem/crédito/provisões. A lista está repetida em `macro_bcb.py`,
`route_macro.py` e `services/macro_services.py`: se mudar uma, mude as três.

## Request

```json
{ "meses": 12, "series_customizadas": { "taxa_selic_efetiva_diaria": 11 } }
```

Corpo opcional. Sem `series_customizadas`, coleta as séries padrão; `meses` vai de 1 a 120 (padrão 12).
O resultado vai para o tópico `raw.macro_indicators`.

## Observação

O cliente HTTP vem de `core/http_client.py`. O timeout de leitura em `fetch_bcb_series` é curto (0,7 s entre
blocos da resposta): se a API do BCB estiver lenta, algumas séries voltam com `error` de timeout.
