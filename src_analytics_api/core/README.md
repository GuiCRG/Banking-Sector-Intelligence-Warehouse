# BSIW — Core (Analytics API)

| Arquivo | O que tem |
|---|---|
| `config.py` | `settings`: Redis, endereço do Hub e tempos da coleta sob demanda; lê o `.env` da raiz |
| `deps.py` | `get_redis`: entrega às rotas a conexão aberta no startup |
| `collector_service.py` | `garantir_dado` e `tratar_estado`: a coleta sob demanda |

## Coleta sob demanda

`garantir_dado(client, fonte, chave)` garante que o dado está no Redis antes de a rota ler:

1. A chave já existe no Redis? Devolve `ok`.
2. A chave não está no seed (para cotações e balanço) ou já foi marcada como inexistente? Devolve `inexistente`.
3. Tenta pegar um lock no Redis (`lock:{fonte}:{chave}`). Só quem pega o lock chama o Hub; os outros pedidos só
   esperam. Assim, dois pedidos de ITUB4 ao mesmo tempo geram uma coleta só.
4. Quem pegou o lock faz o `POST` no Hub. Se o Hub responder que não achou nada, grava `neg:{fonte}:{chave}` por
   `NEGATIVE_TTL` segundos e devolve `inexistente`.
5. Consulta o Redis a cada `POLL_INTERVAL` até o loader gravar o dado ou estourar `POLL_TIMEOUT`.

Retorno: `ok`, `inexistente`, `falha_hub` ou `timeout`. `tratar_estado` traduz isso em 404, 502 ou 202.

Macro é global: um único lock (`lock:macro:all`) e a coleta traz o conjunto padrão de séries inteiro.
