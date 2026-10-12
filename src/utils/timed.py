
import requests
from requests.exceptions import (
    Timeout,
    ConnectionError,
    HTTPError,
    TooManyRedirects,
    RequestException,
)
import logging
import functools
import time
from loguru import logger


from utils.setup_logging import setup_logging 
setup_logging(level="DEBUG")



import time
import inspect
import functools

def timed(name: str = ""):
    def decorator(func):
        label = name if name else func.__name__


        # Se for uma função ASSÍNCRONA (async def)
        if inspect.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                start = time.perf_counter()
                result = await func(*args, **kwargs)
                logger.info(f"⏱️ [{label}] Time spent: {time.perf_counter() - start:.4f}s")
                return result
            return async_wrapper

        

        # Se for uma função SÍNCRONA normal (def)
        else:
            @functools.wraps(func)
            def sync_wrapper(*args, **kwargs):
                start = time.perf_counter()
                result = func(*args, **kwargs)
                logger.info(f"⏱️ [{label}] Time spent: {time.perf_counter() - start:.4f}s")
                return result
            return sync_wrapper

    return decorator