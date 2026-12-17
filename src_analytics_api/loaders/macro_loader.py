"""
loaders/macro_loader.py

Consumer continuo: le raw.macro_loader do Kafka, explode cada o evento
e mostra separadamente do log

Sem banco de dados: os artigos ja vistos ficam num set em memoria (pela url),
entao a deduplicacao vale enquanto o processo estiver rodando.

Uso (dentro de src_analytics_api/):  python -m loaders.macro_loader 
No notebook:                         from loaders.macro_loader import run; await run()
Para parar: Ctrl+C no terminal, ou o botao de stop do kernel no notebook.
"""



import asyncio
from datetime import datetime
from datetime import datetime
import json
import os
import redis.asyncio as redis
from typing import Any

from aiokafka import AIOKafkaConsumer
from dotenv import find_dotenv, load_dotenv
from loguru import logger

load_dotenv(find_dotenv())


## DEFINIÇÃO DO CONSUMIDOR


TOPIC = "raw.macro_indicators"
GROUP_ID = "bsiw-final-sync"
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092")
REDIS_CLIENT = redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379"), decode_responses=True)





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



# def mostrar(artigos: list[dict]) -> None:
#     for a in artigos:
#         data = (a["published_at"] or "")[:10]
#         logger.info("[{}] {} | {} | {}", a["term"], data, a["source_name"], a["title"])

def mostrar(artigos):
    for item in artigos:
        if not isinstance(item, dict):
            continue

        data_raw = item.get("data") or item.get("published_at") or ""
        data = str(data_raw)[:10]
        # use `data` and `item` here

def extrair_artigo(msg):
    raw_val = getattr(msg, "value", msg)
    if raw_val is None:
        return None
    if isinstance(raw_val, bytes):
        raw_val = raw_val.decode("utf-8")
    if isinstance(raw_val, str):
        return json.loads(raw_val)
    return raw_val



def _extrair_payload(item: Any) -> dict[str, Any] | None:
    raw = getattr(item, "value", item)
    if raw is None:
        return None
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    if isinstance(raw, str):
        raw = json.loads(raw)
    return raw if isinstance(raw, dict) else None



def explodir_series_bcb(dados: dict[str, Any] | list[Any]) -> list[dict[str, Any]]:
    """
    Aceita um dict de séries do BCB ou uma lista de ConsumerRecords / dicts
    e retorna a lista plana de observações.
    """
    payloads = [dados] if isinstance(dados, dict) else list(dados)
    registros: list[dict[str, Any]] = []

    for item in payloads:
        payload = _extrair_payload(item)
        if not payload:
            continue

        for nome_serie, conteudo in payload.items():
            if not isinstance(conteudo, dict):
                continue

            pontos = conteudo.get("data")
            if not pontos:
                continue

            codigo = conteudo.get("codigo")

            for ponto in pontos:
                valor_str = ponto.get("valor")
                registros.append({
                    "serie": nome_serie,
                    "codigo": codigo,
                    "data": ponto.get("data"),
                    "data_fim": ponto.get("dataFim"),
                    "valor": float(valor_str) if valor_str is not None else None,
                })

    return registros





async def run() -> None:
    consumer = AIOKafkaConsumer(
        TOPIC,
        bootstrap_servers=BOOTSTRAP,
        group_id=GROUP_ID,
        auto_offset_reset="earliest",   # grupo novo: le desde o inicio do topico
        enable_auto_commit=False,       # commit manual, so depois de processar
        value_deserializer=lambda b: json.loads(b.decode("utf-8")),
    )


    

    await consumer.start()
    logger.info("Loader ligado, ouvindo {} (grupo {})", TOPIC, GROUP_ID)
    try:
        while True:
            lote = await consumer.getmany(timeout_ms=1000, max_records=100)
            msgs = [m for mensagens in lote.values() for m in mensagens]



            if not msgs:
                continue


            artigos = explodir_series_bcb(msgs)


            mostrar(artigos)

            

            chaves = set()
            for artigo in reversed(artigos):
                artigo_data = extrair_artigo(artigo)
                if not artigo_data:
                    continue
                logger.info(f"Enviando artigo para Redis: {artigo_data} (grupo {GROUP_ID})")


            for obs in reversed(artigos):
                chave = f"macro:{obs['serie']}"
                score = datetime.strptime(obs["data"], "%d/%m/%Y").timestamp()
                await REDIS_CLIENT.zadd(chave, {json.dumps(obs, ensure_ascii=False): score})
                chaves.add(chave)


            for chave in chaves:
                await REDIS_CLIENT.zremrangebyrank(chave, 0, -30)   # mantém só os 40 mais recentes

            
            

            await consumer.commit()
            logger.info("{} msgs -> {} artigos ({} novos)", len(msgs), len(msgs), len(msgs))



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
