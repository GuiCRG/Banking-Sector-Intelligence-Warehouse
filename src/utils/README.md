# BSIW — Utils (Hub)

Funções de apoio.

| Arquivo | O que tem |
|---|---|
| `setup_logging.py` | configura o `loguru`: terminal colorido e um arquivo `.txt` por execução em `src/logs/` |
| `timed.py` | decorator `@timed("nome")`: loga quanto tempo a função levou (síncrona ou `async`) |
| `get_api.py` | `get_api`: GET síncrono com `requests` e tratamento de erros; usado só pelos coletores legados |
| `buscar_series.py` | busca séries no catálogo de dados abertos do BCB; script de exploração, roda uma busca ao ser importado |

## Logs

O caminho do arquivo é relativo à pasta de onde o processo foi iniciado. Rodando da raiz, os logs vão para
`src/logs/`; rodando de dentro de `src/`, vão para `src/src/logs/`. Rotação em 10 MB e retenção de 7 dias.
