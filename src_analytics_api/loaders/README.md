# BSIW — Loaders

Consumidores Kafka: cada um lê um tópico publicado pelo Integration Hub e grava no Redis no formato que as rotas
leem. Rodam sem parar, cada um no seu processo.

| Arquivo | Tópico | Chave no Redis | Tipo | Guarda |
|---|---|---|---|---|
| `macro_loader.py` | `raw.macro_indicators` | `macro:{serie}` | sorted set (ordem por data) | 29 observações mais recentes |
| `bank_financials_loader.py` | `raw.bank_financials` | `bank_financials:{bank_code}` | sorted set (ordem por data) | 12 mais recentes |
| `stock_loader.py` | `raw.stock_prices` | `stock:{ticker}` | sorted set (ordem por data) | 30 mais recentes |
| `news_loader.py` | `raw.news` | `news:{termo tratado}` | lista | cerca de 16 artigos por termo |

Todos usam o grupo de consumidores `bsiw-final-sync` e `auto_offset_reset="earliest"`: um grupo novo lê o tópico
desde o começo.

## Rodar

Sem Docker, de dentro de `src_analytics_api/`, um terminal por loader:

```powershell
python -m loaders.news_loader
```

Num notebook: `from loaders.news_loader import run; await run()`. Para parar, Ctrl+C.

Com Docker, `docker/docker-compose-loaders.yml` sobe os quatro (a imagem recebe o loader pelo argumento `LOADER`).

## Variáveis de ambiente

| Variável | Padrão |
|---|---|
| `KAFKA_BOOTSTRAP_SERVERS` | `localhost:19092` |
| `REDIS_URL` | `redis://localhost:6379` |

## Notícias

O `news_loader` quebra cada evento (um termo, vários artigos) em artigos soltos e descarta URLs já vistas. Essa
lista de URLs fica na memória: ao reiniciar o processo, ela começa vazia.
