"""
loaders/news_loader.py

Consumer continuo: le raw.news do Kafka, explode cada mensagem em artigos
(1 evento por termo -> N artigos) e mostra cada noticia nova no log e envia para o Redis (lista por termo, com limite de 100 artigos por termo).

Sem banco de dados: os artigos ja vistos ficam num set em memoria (pela url),
entao a deduplicacao vale enquanto o processo estiver rodando.

Uso (dentro de src_analytics_api/):  python -m loaders.news_loader
No notebook:                         from loaders.news_loader import run; await run()
Para parar: Ctrl+C no terminal, ou o botao de stop do kernel no notebook.
"""



import asyncio
import json
import os


from aiokafka import AIOKafkaConsumer
import redis.asyncio as redis
from dotenv import find_dotenv, load_dotenv
from loguru import logger
import unicodedata
import re

load_dotenv(find_dotenv())



## DEFINIÇÃO DO CONSUMIDOR

TOPIC = "raw.news"
GROUP_ID = "bsiw-final-sync"
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092")
REDIS_CLIENT = redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379"), decode_responses=True)


def tratar_texto(texto: str) -> str:
    # 1. Separa acentos e remove marcas diacríticas (Mn)
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )
    # 2. Padroniza para minúscula
    minuscula = sem_acento.casefold()
    # 3. Mantém apenas letras, números e espaços (troca o resto por espaço)
    limpo = re.sub(r"[^a-z0-9\s]+", " ", minuscula)
    # 4. Remove espaços duplicados e das pontas
    return re.sub(r"\s+", " ", limpo).strip()



def explode_news(msg) -> list[dict]:
    """1 mensagem do Kafka (1 termo) -> N artigos, cada um com a origem no Kafka."""
    evento = msg.value
    return [
        {
            "term": evento.get("term"),
            "published_at": artigo.get("published_at"),
            "source_name": artigo.get("source_name"),
            "title": artigo.get("title"),
            "url": artigo.get("url"),
            "kafka_partition": msg.partition,
            "kafka_offset": msg.offset,
        }
        for artigo in evento.get("articles", [])
    ]


def dedupe(artigos: list[dict], vistos: set[str]) -> list[dict]:
    """Mantem so os artigos com url ainda nao vista. Atualiza o set `vistos`."""
    novos = []
    for artigo in artigos:
        url = artigo["url"]
        if not url or url in vistos:
            continue
        vistos.add(url)
        novos.append(artigo)
    return novos


def mostrar(artigos: list[dict]) -> None:
    for a in artigos:
        data = (a["published_at"] or "")[:10]
        logger.info("[{}] {} | {} | {}", a["term"], data, a["source_name"], a["title"])


async def run() -> None:
    consumer = AIOKafkaConsumer(
        TOPIC,
        bootstrap_servers=BOOTSTRAP,
        group_id=GROUP_ID,
        auto_offset_reset="earliest",   # grupo novo: le desde o inicio do topico
        enable_auto_commit=False,       # commit manual, so depois de processar
        value_deserializer=lambda b: json.loads(b.decode("utf-8")),
    )
    vistos: set[str] = set()

    await consumer.start()
    logger.info("Loader ligado, ouvindo {} (grupo {})", TOPIC, GROUP_ID)
    try:
        while True:
            lote = await consumer.getmany(timeout_ms=1000, max_records=100)
            msgs = [m for mensagens in lote.values() for m in mensagens]
            if not msgs:
                continue

            artigos = [a for m in msgs for a in explode_news(m)]
            novos = dedupe(artigos, vistos)
            mostrar(novos)

           


            # Envia os artigos novos para o Redis (lista por termo, com limite de 100 artigos por termo)
            chaves = set()
            for artigo in reversed(novos):
                logger.info(f"Enviando artigo para Redis: {artigo['url']} (grupo {GROUP_ID})")
                chave = f"news:{tratar_texto(artigo['term'])}"
                await REDIS_CLIENT.lpush(chave, json.dumps(artigo, ensure_ascii=False))

                for chave in chaves:
                    await REDIS_CLIENT.ltrim(chave, 0, 15)

                chaves.add(chave)



            await consumer.commit()

            logger.info("{} msgs -> {} artigos ({} novos)", len(msgs), len(artigos), len(novos))





    except asyncio.CancelledError:
        # Ctrl+C (asyncio.run) ou stop do kernel (notebook) cancelam a task.
        # Funciona no Windows, ao contrario de loop.add_signal_handler.
        pass
    finally:
        await consumer.stop()                    
        await REDIS_CLIENT.aclose()
        logger.info("Loader encerrado.")


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
