import asyncio
import os
from typing import Any

from dotenv import find_dotenv, load_dotenv
from loguru import logger
from newsapi import NewsApiClient

load_dotenv(find_dotenv())

# ============================================================================
# CONFIGURAÇÕES E CONSTANTES DA NEWSAPI
# ============================================================================
NEWS_KEY = os.environ.get("NEWS_KEY", "")

# Cada "termo" de busca (equivalente ao ticker) será processado individualmente.
# O NewsAPI não aceita múltiplos termos separados por vírgula na mesma requisição como a Brapi,
# por isso o BATCH_SIZE define quantas requisições concorrentes dispararemos por lote.

BATCH_SIZE = 10
_SEMAPHORE = asyncio.Semaphore(4)


# ISO 639-1
IDIOMAS = {"ar", "de", "en", "es", "fr", "he", "it", "nl", "no", "pt", "ru", "sv", "ud", "zh"}
ORDENS = {"relevancy", "popularity", "publishedAt"}

# ============================================================================



def _dividir_em_lotes(itens: list[Any], tamanho: int) -> list[list[Any]]:
    return [itens[i : i + tamanho] for i in range(0, len(itens), tamanho)]


def _validar_e_preparar_parametros(params: dict) -> dict:
    """Valida os parâmetros que a NewsAPI não valida por conta própria.

    Os nomes (sort_by, page_size, from_param, to) são os do newsapi-python,
    que converte para sortBy/pageSize/from na hora de chamar a API.
    """
    p = {k: v for k, v in params.items() if v not in (None, "", [], ())}

    # Listas/Tuplas viram string separada por vírgula (ex: sources, domains)
    for campo in ("sources", "domains", "exclude_domains"):
        if isinstance(p.get(campo), (list, tuple)):
            p[campo] = ",".join(p[campo])

    # Objetos date/datetime viram string ISO 8601
    for campo in ("from_param", "to"):
        if hasattr(p.get(campo), "isoformat"):
            p[campo] = p[campo].isoformat()

    if "language" in p and p["language"] not in IDIOMAS:
        raise ValueError(f"language={p['language']!r} inválido. Use ISO 639-1: {sorted(IDIOMAS)}")
    if "sort_by" in p and p["sort_by"] not in ORDENS:
        raise ValueError(f"sort_by={p['sort_by']!r} inválido. Use um de {sorted(ORDENS)}")
    if not any(k in p for k in ("q", "qintitle", "sources", "domains")):
        raise ValueError("Informe ao menos um filtro: q, qintitle, sources ou domains.")
    if p.get("page_size", 0) and not 1 <= p["page_size"] <= 100:
        raise ValueError("page_size vai de 1 a 100.")

    return p


# ============================================================================
# NÚCLEO ASSÍNCRONO DE BUSCA
# ============================================================================


async def _fetch_termo(payload_validado: dict, client: NewsApiClient) -> dict:
    """Chama /v2/everything via newsapi-python, controlado por Semáforo.

    A biblioteca é síncrona (requests), então roda em thread para não bloquear o loop.
    Se status != "ok", o client levanta NewsAPIException com a mensagem da API.
    """
    term = payload_validado.get("q") or payload_validado.get("qintitle")
    logger.debug("Disparando requisição para o termo: '{}'", term)

    async with _SEMAPHORE:
        return await asyncio.to_thread(client.get_everything, **payload_validado)



async def fetch_news_for_terms(termos: list[str], **kwargs) -> dict[str, dict]:
    """Busca notícias para múltiplos termos/bancos de forma concorrente em lotes.

    Retorna um dicionário mapeando {TERMO: payload_bruto_da_newsapi}.
    """
    if not NEWS_KEY:
        raise ValueError("A variável de ambiente NEWS_KEY não foi configurada.")

    client = NewsApiClient(api_key=NEWS_KEY)

    logger.info("Iniciando coleta de notícias para {} termos via NewsAPI", len(termos))

    # Cria uma lista com os parâmetros base aplicados a cada termo individual
    requisicoes_preparadas = []
    for termo in termos:
        params_contexto = kwargs.copy()
        # Se o usuário preferir buscar apenas no título, usamos qintitle, senão q genérico
        if kwargs.get("buscar_apenas_no_titulo", False):
            params_contexto["qintitle"] = termo
            params_contexto.pop("q", None)
        else:
            params_contexto["q"] = termo
            params_contexto.pop("qintitle", None)

        params_contexto.pop("buscar_apenas_no_titulo", None)

        payload = _validar_e_preparar_parametros(params_contexto)
        requisicoes_preparadas.append((termo, payload))

    # Divide os termos processados em lotes para controle de concorrência
    lotes = _dividir_em_lotes(requisicoes_preparadas, BATCH_SIZE)
    logger.info("Dividido em {} lotes de até {} termos cada", len(lotes), BATCH_SIZE)

    resultados: dict[str, dict] = {}
    pendentes = set(termos)

    for lote in lotes:
        # Executa o lote de requisições de forma concorrente
        tarefas = [_fetch_termo(payload, client) for _, payload in lote]
        respostas = await asyncio.gather(*tarefas, return_exceptions=True)

        # Processa as respostas do lote atual
        for (termo, _), resposta in zip(lote, respostas):
            if isinstance(resposta, Exception):
                logger.error("Falha ao buscar notícias do termo '{}': {!r}", termo, resposta)
                continue

            resultados[termo] = resposta
            pendentes.discard(termo)

            artigos = resposta.get("articles", [])
            logger.info(
                "'{}': {} encontrados | {} nesta página",
                termo, resposta.get("totalResults", 0), len(artigos),
            )
            if not artigos:
                logger.warning(
                    "'{}': nenhum artigo. Suspeite de acento no termo, janela de datas "
                    "(from_param == to limita a um dia) ou page alto demais.",
                    termo,
                )

    for faltante in pendentes:
        logger.warning("NewsAPI não retornou dados de sucesso para o termo '{}'", faltante)

    return resultados


# ============================================================================
# EXECUÇÃO DO SCRIPT COMPLETO
# ============================================================================

if __name__ == "__main__":
    # Atenção ao acento: a NewsAPI não normaliza ("Itau" acha 1 artigo, "Itaú" acha ~220).
    BANCOS_MONITORADOS = ["Itaú"]
    FONTES_BR = ["info-money", "globo", "google-news-br", "blasting-news-br"]

    async def main():
        resultados = await fetch_news_for_terms(
            termos=BANCOS_MONITORADOS,
            sources=FONTES_BR,
            language="pt",
            sort_by="publishedAt",
            page_size=100,
            buscar_apenas_no_titulo=True,
        )


        for termo, payload in resultados.items():
            print(f"\nTermo: {termo} (Total: {payload.get('totalResults')})")
            for idx, art in enumerate(payload.get("articles", []), 1):
                print(f"  {idx}. [{art['publishedAt'][:10]}] {art['source']['name']} -> {art['title']}")


    asyncio.run(main())
