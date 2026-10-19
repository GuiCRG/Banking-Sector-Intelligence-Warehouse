"""
core/kafka_producer.py

Producer Kafka. Duas implementacoes com a MESMA interface (start/send/stop):

  _NullKafkaProducer  -> modo log, usado quando KAFKA_ENABLED=false
  _RealKafkaProducer  -> publica de verdade via aiokafka

Quem escolhe e a flag settings.KAFKA_ENABLED. services/ e collectors/ nao sabem
qual das duas esta ativa -- eles so conhecem a interface.
"""

import json

from loguru import logger

from core.config import settings



def _serialize(payload: dict) -> bytes:
    """dict -> bytes. default=str cobre datetime/Decimal, que JSON nao serializa sozinho."""
    return json.dumps(payload, default=str, ensure_ascii=False).encode("utf-8")




def _message_key(payload: dict) -> bytes | None:
    """
    A chave decide a particao: mesma chave -> mesma particao -> ordem garantida.
    Eventos do mesmo banco/ticker ficam ordenados entre si.
    """
    for campo in ("bank_code", "ticker", "indicator", "term"):
        valor = payload.get(campo)
        if valor:
            return str(valor).encode("utf-8")
    return None




class _NullKafkaProducer:
    """Stand-in do producer real. Loga cada evento em vez de publicar."""

    async def start(self) -> None:
        logger.warning("Kafka desligado (KAFKA_ENABLED=false) -- eventos so vao pro log.")

    async def send(self, topic: str, payload: dict) -> None:
        logger.info("[kafka:stub] topic={} payload={}", topic, payload)

    async def stop(self) -> None:
        pass




class _RealKafkaProducer:
    """Producer aiokafka. Conecta no start(), publica no send(), fecha no stop()."""

    def __init__(self) -> None:
        self._producer = None

    async def start(self) -> None:
        from aiokafka import AIOKafkaProducer

        self._producer = AIOKafkaProducer(
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            client_id=settings.KAFKA_CLIENT_ID,
            value_serializer=_serialize,
            acks="all",                # so confirma apos todas as replicas gravarem
            enable_idempotence=True,   # evita duplicata em retry automatico
            linger_ms=20,              # espera 20ms para agrupar mensagens em lote
        )
        await self._producer.start()
        logger.info("Kafka conectado em {}", settings.KAFKA_BOOTSTRAP_SERVERS)

    async def send(self, topic: str, payload: dict) -> None:
        if self._producer is None:
            raise RuntimeError(
                "Producer nao iniciado -- falta chamar start() no lifespan do FastAPI."
            )
        meta = await self._producer.send_and_wait(
            topic, value=payload, key=_message_key(payload)
        )
        logger.debug("[kafka] {} p{} offset={}", meta.topic, meta.partition, meta.offset)

    async def stop(self) -> None:
        if self._producer is not None:
            await self._producer.stop()
            self._producer = None
            logger.info("Kafka desconectado.")




logger.info(
    "Kafka: enabled={} bootstrap={}",
    settings.KAFKA_ENABLED,
    settings.KAFKA_BOOTSTRAP_SERVERS,
)




kafka_producer = _RealKafkaProducer() if settings.KAFKA_ENABLED else _NullKafkaProducer()