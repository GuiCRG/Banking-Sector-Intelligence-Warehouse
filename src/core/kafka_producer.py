"""
core/kafka_producer.py

Producer PROVISORIO -- ainda nao ha Kafka rodando no projeto. Este modulo
implementa a mesma interface que um producer real teria (send(topic, payload)
assincrono), so que loga em vez de publicar de verdade.

Quando o Kafka existir de fato:
  1. Troque o corpo de `send()` por aiokafka/confluent-kafka de verdade.
  2. Nao precisa mudar nada em services/ ou collectors/ -- eles so conhecem
     esta interface, nao a implementacao.

Ativado/desativado via settings.KAFKA_ENABLED (se essa flag nao existir em
core.config ainda, o fallback abaixo assume False = modo log).
"""

from loguru import logger

try:
    from core.config import settings
    _KAFKA_ENABLED = getattr(settings, "KAFKA_ENABLED", False)
except ImportError:
    _KAFKA_ENABLED = False


class _NullKafkaProducer:
    """Stand-in do producer real. Loga cada evento em vez de publicar."""

    async def send(self, topic: str, payload: dict) -> None:
        logger.info("[kafka:stub] topic={} payload={}", topic, payload)

    async def start(self) -> None:
        logger.warning("Kafka ainda nao configurado -- rodando em modo stub (eventos so vao pro log).")

    async def stop(self) -> None:
        pass


class _RealKafkaProducerPlaceholder:
    """
    Placeholder para quando o Kafka existir. Troque por aiokafka.AIOKafkaProducer
    (ou o client que voce escolher) mantendo o mesmo metodo `send`.
    """

    async def send(self, topic: str, payload: dict) -> None:
        raise NotImplementedError(
            "KAFKA_ENABLED=True mas core/kafka_producer.py ainda nao tem uma "
            "implementacao real. Implemente send() com seu client Kafka."
        )

    async def start(self) -> None:
        raise NotImplementedError("Implemente a conexao real com o Kafka aqui.")

    async def stop(self) -> None:
        raise NotImplementedError("Implemente o fechamento da conexao real aqui.")


kafka_producer = _RealKafkaProducerPlaceholder() if _KAFKA_ENABLED else _NullKafkaProducer()