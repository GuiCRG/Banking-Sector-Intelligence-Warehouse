import httpx
from core.http_client import http_client
from core.config import settings
from utils.timed import timed
import asyncio
from loguru import logger
import functools


from utils.setup_logging import setup_logging 




setup_logging(level="DEBUG")

##----------------------------------------------------------------------------------------------
## IPCA 12 MESES JANELA MÓVEL

@functools.lru_cache(128)
@timed("IPCA survey past 12 months, sliding window ")
async def fetch_ipca_12_meses() -> dict:


    """Busca IPCA acumulados 12 meses, janela móvel."""

    logger.info('--'*60)
    logger.info(' '*60)
    url = f"{settings.URL_IPCA_ACUM_12}"
    logger.info(url)

    try:
        response = await http_client.client.get(url)
        logger.debug(response.raise_for_status())

        data = response.json()                 
        logger.debug({"data": data, "error": None}) 
        return {"data": data, "error": None}
    
        
    except httpx.HTTPStatusError as exc:

        logger.error({"data": None, "error": f"The source return error: {exc.response.status_code}"})
        return 
    
    except httpx.RequestError as exc:

        logger.error({"data": None, "error": "Source Inavailble : / Timeout"})
        return 





@functools.lru_cache(128)
@timed("Selic survey past 12 months ")
async def fetch_selic() -> dict:


    """Busca IPCA acumulados 12 meses, janela móvel."""

    logger.info('--'*60)
    logger.info(' '*60)
    url = f"{settings.URL_SELIC_LAST12}"
    logger.info(f'Connection to api: {url}')

    try:
        response = await http_client.client.get(url)
        logger.debug(response.raise_for_status())
        logger.debug({"data": response.json(), "error": None})
        return {"data": response.json(), "error": None}
    
        
    except httpx.HTTPStatusError as exc:

        logger.error({"data": None, "error": f"The source return error: {exc.response.status_code}"})
        return 
    
    except httpx.RequestError as exc:

        logger.error({"data": None, "error": "Source Inavailble : / Timeout"})
        return 






#-----------------------------------------------------------------------------------------------------------------------------
# if __name__ == "__main__": é um código síncrono no nível global (escopo do módulo). Você não pode usar await solto no 
# nível do arquivo — ele precisa estar obrigatoriamente dentro de uma função async def.
# 1. Crie uma função assíncrona principal
async def main():
    response = await fetch_ipca_12_meses()


# 2. No __main__, use o asyncio.run() para rodar a função main
if __name__ == "__main__":
    asyncio.run(main())

