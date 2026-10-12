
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


from utils.setup_logging import setup_logging 
from utils.timed import timed
setup_logging()



@timed('Api_Get')
@functools.lru_cache(128)
def get_api(url, params=None, headers=None, timeout=10, allow_redirects=True):
    """
    Faz uma requisição GET tratando os principais erros.

    :param url: URL da API
    :param params: dict com query params (opcional)
    :param headers: dict com headers (opcional)
    :param timeout: tempo máximo de espera em segundos
    :param allow_redirects: segue redirects (303, 301, 302...) automaticamente
    :return: dict/list (JSON) em caso de sucesso, ou None em caso de erro

    """
    log = logging.getLogger(__name__)
    log.info(f"Getting return of API: {url}")

    try:
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=timeout,
            allow_redirects=allow_redirects,
        )

        #---------------------------------------
        # Levanta exceção para status 4xx/5xx
        response.raise_for_status()


        try:

            log.debug('--'*30)
            log.info(response.json())
            log.debug('--'*30)
            return response.json()
            
        
        except ValueError:

            return response.text



    except Timeout:
        log.error(f"[ERRO] Timeout ao acessar {url} (limite: {timeout}s)")


    except TooManyRedirects:
        log.error(f"[ERRO] Excesso de redirecionamentos ao acessar {url}")



    except HTTPError as e:
        status = e.response.status_code
        if status == 404:
            log.error(f"[ERRO 404] Recurso não encontrado: {url}")
        elif status == 303:
            log.error(f"[ERRO 303] Redirecionamento (See Other) não resolvido: {url}")
        else:
            log.error(f"[ERRO HTTP {status}] {e}")



    except ConnectionError:
        log.error(f"[ERRO] Falha de conexão ao acessar {url}")



    except RequestException as e:
        log.critical(f"[ERRO] Falha inesperada na requisição: {e}")



    return None
