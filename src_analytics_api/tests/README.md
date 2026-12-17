# BSIW — Tests (Analytics API)

Notebooks para testar à mão; não há testes automatizados.

| Arquivo | O que testa |
|---|---|
| `test_consumer.ipynb` | consumo dos tópicos Kafka (`raw.*`) e os loaders |
| `test_endpoint.ipynb` | chamadas às rotas de ingestão do Hub (`/v1/ingest/...`) |

Precisam da infra (Kafka e Redis) no ar e, para as rotas, do Integration Hub rodando em `http://localhost:8000`.
