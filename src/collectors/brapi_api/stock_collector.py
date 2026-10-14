"""
collectors/brapi/stock_collector.py

Coleta cotacoes via brapi.dev. Diferente do IF.data (1 chamada por
instituicao), a brapi aceita varios tickers numa unica chamada
(?symbols=ITUB4,BBDC4,...) -- entao a concorrencia aqui e feita em LOTES,
nao um request por ticker.


"""

import asyncio

import httpx
from loguru import logger

from core.config import settings


BRAPI_QUOTE_URL = "https://brapi.dev/api/quote/"



BATCH_SIZE = 10
_SEMAPHORE = asyncio.Semaphore(4)


def _dividir_em_lotes(itens: list[str], tamanho: int) -> list[list[str]]:
    return [itens[i:i + tamanho] for i in range(0, len(itens), tamanho)]



async def _fetch_lote(tickers: list[str], client: httpx.AsyncClient) -> dict:
    symbols = ",".join(tickers)

    logger.debug(f'{len(tickers)} tickers no lote: {symbols}')



    async with _SEMAPHORE:
        resp = await client.get(
            f"{BRAPI_QUOTE_URL}{symbols}",
            headers={"Authorization": f"Bearer {settings.BRAPI_TOKEN}"},
            timeout=30,
        )
    resp.raise_for_status()
    return resp.json()




async def fetch_stock_prices(tickers: list[str]) -> dict[str, dict]:
    """
    Busca cotacoes para varios tickers, em lotes concorrentes.

    Retorna {TICKER: dado_bruto_da_brapi} apenas para os que vieram.
    Ticker pedido e nao devolvido pela brapi so gera um warning no log --
    quem decide o que fazer com "not_found" e a camada de service.

    """



    logger.info("Iniciando coleta de cotacoes para {} tickers via brapi.dev", len(tickers))

    lotes = _dividir_em_lotes([t.upper() for t in tickers], BATCH_SIZE)

    logger.info("Dividido em {} lotes de ate {} tickers cada", len(lotes), BATCH_SIZE)



    async with httpx.AsyncClient() as client:
        respostas = await asyncio.gather(
            *(_fetch_lote(lote, client) for lote in lotes),
            return_exceptions=True,
        )




    resultados: dict[str, dict] = {}
    pendentes = set(t.upper() for t in tickers)

    for lote, resposta in zip(lotes, respostas):
        if isinstance(resposta, Exception):
            logger.error("Falha ao buscar lote {} na brapi: {}", lote, resposta)
            continue
        for item in resposta.get("results", []):
            symbol = item.get("symbol", "").upper()
            resultados[symbol] = item
            pendentes.discard(symbol)

    for faltante in pendentes:
        logger.warning("brapi nao retornou dado para o ticker '{}'", faltante)

    return resultados





if '__main__' == __name__:
    import asyncio

    tickers = ["ITUB4"]
    resultados = asyncio.run(fetch_stock_prices(tickers))

    for ticker, dados in resultados.items():
        logger.info(f"{ticker}: {dados.get('regularMarketPrice')} {dados.get('currency')}")