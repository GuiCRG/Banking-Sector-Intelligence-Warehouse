# BSIW — Collector de notícias (NewsAPI)

Busca notícias sobre cada banco na NewsAPI (biblioteca `newsapi-python`). A NewsAPI aceita um termo por chamada,
então cada termo vira uma requisição, com até 4 ao mesmo tempo.

| Arquivo | O que tem |
|---|---|
| `endpoint.py` | rota `POST /v1/ingest/news-api` |
| `collector.py` | valida os parâmetros, expande os termos e busca as notícias |
| `news_api.ipynb`, `news_queries.ipynb` | notebooks de exploração da API |

## Request

```json
{ "termos": ["itaú"], "idioma": "pt", "buscar_apenas_no_titulo": true, "page_size": 100 }
```

O resultado vai para o tópico `raw.news`: um evento por termo, com todos os artigos dentro.

## Variações de termo

A NewsAPI só acha o texto exato, sem busca aproximada. Por isso `expandir_termos` gera as variações com e sem
acento (`itau` / `itaú`, `caixa economica` / `caixa econômica`…), definidas em `VARIACOES_ESPECIAIS`.

## Chave

Usa `NEWS_KEY` do `.env`. Sem ela, a coleta falha com `ValueError`.
