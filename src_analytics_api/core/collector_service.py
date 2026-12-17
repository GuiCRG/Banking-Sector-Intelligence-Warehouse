# app/core/collector_service.py
"""
Coleta sob demanda: se o dado nao esta no Redis, aciona o Hub e espera ele chegar.

    garantir_dado(client, fonte, chave)

      1. a chave ja existe no Redis?            -> "ok"
      2. ja marcamos que ela nao existe?        -> "inexistente"
      3. pega o lock (SET NX EX)                -> so UM request coleta; os outros so esperam
      4. POST no Hub (so se ganhou o lock)      -> o Hub coleta e publica no Kafka (responde 202)
      5. polling no Redis                       -> o loader consome o Kafka e grava no Redis

Retorno (str): "ok" | "timeout" | "inexistente" | "falha_hub"

O lock e por (fonte, chave) e e compartilhado por todas as rotas: se /stock-prices/ e
/all-sync/ pedirem ITUB4 ao mesmo tempo, so uma coleta acontece.
"""

import asyncio
import csv
import functools
import time
from typing import Any

import httpx
import redis.asyncio as redis
from fastapi import HTTPException, status
from fastapi.responses import JSONResponse
from loguru import logger

from core.config import ROOT_DIR, settings

SEED_PATH = ROOT_DIR / "src" / "data" / "seeds" / "dim_bank_seed.csv"

# fonte -> como ler no Redis e qual rota do Hub aciona a coleta
FONTES: dict[str, dict[str, Any]] = {
    "stock":           {"prefixo": "stock:",           "endpoint": "/v1/ingest/stock-prices",    "valida_seed": True},
    "bank_financials": {"prefixo": "bank_financials:", "endpoint": "/v1/ingest/bank-financials", "valida_seed": True},
    "news":            {"prefixo": "news:",            "endpoint": "/v1/ingest/news-api",        "valida_seed": False},
    "macro":           {"prefixo": "macro:",           "endpoint": "/v1/ingest/macro-indicators", "valida_seed": False},
}

# Macro e global (nao depende do banco): um unico lock/coleta para todas as series
MACRO_LOCK_CHAVE = "all"


@functools.lru_cache(maxsize=1)
def _bank_codes_do_seed() -> frozenset[str]:
    if not SEED_PATH.exists():
        return frozenset()
    with open(SEED_PATH, newline="", encoding="utf-8-sig") as f:
        return frozenset(l["bank_code"] for l in csv.DictReader(f))


def _payload(fonte: str, chave: str | None, termo: str | None) -> dict[str, Any]:
    if fonte == "stock":
        return {"tickers": [chave]}
    if fonte == "bank_financials":
        return {"identifiers": [chave]}
    if fonte == "news":
        return {"termos": [termo or chave]}   # termo ORIGINAL (com acento) vai para a NewsAPI
    return {}                                 # macro: coleta o conjunto padrao de series


async def _existe(client: redis.Redis, fonte: str, chave: str | None) -> bool:
    prefixo = FONTES[fonte]["prefixo"]
    if chave is None:  # macro: "existe alguma serie?"
        async for _ in client.scan_iter(f"{prefixo}*", count=100):
            return True
        return False
    return bool(await client.exists(f"{prefixo}{chave}"))


async def garantir_dado(
    client: redis.Redis,
    fonte: str,
    chave: str | None,
    *,
    termo: str | None = None,
) -> str:
    """
    chave: sufixo da chave no Redis (ticker, bank_code, termo ja tratado).
           Para macro passe None ("qualquer serie") ou o nome da serie.
    termo: so para news: o texto original enviado ao Hub.
    """
    cfg = FONTES[fonte]
    chave_existe = None if fonte == "macro" else chave   # macro: basta existir alguma serie

    # 1. ja esta no Redis
    if await _existe(client, fonte, chave_existe):
        return "ok"

    # chave que nem existe no seed: nao adianta chamar o Hub
    if cfg["valida_seed"] and chave not in _bank_codes_do_seed():
        return "inexistente"

    lock_chave = f"lock:{fonte}:{MACRO_LOCK_CHAVE if fonte == 'macro' else chave}"
    neg_chave = f"neg:{fonte}:{chave}"

    # 2. o Hub ja disse que nao existe (lembrado por NEGATIVE_TTL)
    if await client.exists(neg_chave):
        return "inexistente"

    prazo = time.monotonic() + settings.POLL_TIMEOUT

    # 3. lock: so quem ganha dispara a coleta
    ganhou = await client.set(lock_chave, "1", nx=True, ex=settings.LOCK_TTL)

    # 4. POST no Hub
    if ganhou:
        logger.info("Dado ausente no Redis ({}:{}), acionando o Hub", fonte, chave)
        try:
            async with httpx.AsyncClient(timeout=settings.POLL_TIMEOUT) as http:
                resp = await http.post(f"{settings.HUB_URL}{cfg['endpoint']}", json=_payload(fonte, chave, termo))
            resp.raise_for_status()
            resultados = resp.json().get("results") or []
            # Hub respondeu mas achou nada: lembra que nao existe
            if resultados and all(r.get("status") in ("not_found", "empty") for r in resultados):
                await client.set(neg_chave, "1", ex=settings.NEGATIVE_TTL)
                return "inexistente"
        except Exception as exc:
            logger.warning("Falha ao acionar o Hub ({}:{}): {}", fonte, chave, exc)
            await client.delete(lock_chave)   # libera para a proxima tentativa
            return "falha_hub"

    # 5. polling: pergunta ao Redis "ja chegou?" ate estourar o prazo
    while time.monotonic() < prazo:
        if await _existe(client, fonte, chave_existe):
            return "ok"
        await asyncio.sleep(settings.POLL_INTERVAL)
    return "timeout"


def tratar_estado(estado: str, chave: str) -> JSONResponse | None:
    """
    Traduz o resultado de garantir_dado para HTTP quando o Redis continuou vazio.
    Levanta 404/502 ou devolve 202 (coletando); None = deixa a rota seguir o fluxo normal.
    """
    if estado == "inexistente":
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"'{chave}' nao existe ou o Hub nao encontrou dados.")
    if estado == "falha_hub":
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Falha ao acionar o coletor (Hub).")
    if estado == "timeout":
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content={"status": "coletando", "detail": f"Coleta de '{chave}' em andamento; tente novamente em instantes."},
        )
    return None
