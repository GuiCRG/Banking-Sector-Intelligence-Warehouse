# BSIW — Core (Hub)

Peças compartilhadas pelo Integration Hub.

| Arquivo | O que tem |
|---|---|
| `config.py` | `settings`: lê o `.env` da raiz com Pydantic e valida os tipos |
| `kafka_producer.py` | `kafka_producer`, com `start` / `send` / `stop` |
| `http_client.py` | `http_client`: um `httpx.AsyncClient` reaproveitado entre as requisições |

## Kafka ligado ou desligado

`kafka_producer.py` tem duas implementações com a mesma interface, escolhidas por `KAFKA_ENABLED`:

| `KAFKA_ENABLED` | Classe | O que faz |
|---|---|---|
| `false` (padrão) | `_NullKafkaProducer` | só escreve o evento no log |
| `true` | `_RealKafkaProducer` | publica via `aiokafka`, com `acks=all` e idempotência |

A chave da mensagem é o `bank_code`, `ticker`, `indicator` ou `term` do evento. Assim eventos do mesmo banco caem
na mesma partição e ficam em ordem.

## Configuração

Os valores padrão de `config.py` são para desenvolvimento local (Postgres `localhost:5433`, Kafka
`localhost:19092`, Redis `localhost:6379`). O `.env` sobrescreve qualquer um deles.
