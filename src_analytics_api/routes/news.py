# app/routes/items.py
import json
from typing import Annotated, Any
import re


import redis.asyncio as redis
from fastapi import APIRouter, Depends, HTTPException, status


from core.collector_service import garantir_dado, tratar_estado
from core.deps import get_redis
router = APIRouter()
RedisClient = Annotated[redis.Redis, Depends(get_redis)]
import unicodedata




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


def tem_acento(texto: str) -> bool:
    return bool(re.search(r"[À-ÖØ-öø-ÿ]", texto))


# --- ESTRUTURA ANTIGA (so le do Redis, sem coleta sob demanda) ---
# @router.get("/")
# async def get_news(
#     key: str,
#     client: RedisClient,
#     start: int = 0,
#     stop: int = -1,
# ) -> dict[str, Any]:
#
#
#     key = tratar_texto(key)
#
#
#     items = await client.lrange(f"news:{key}", start, stop)
#     if not items:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="Lista não encontrada ou vazia",
#         )
#     return {"key": key, "count": len(items), "items": items}


# --- NOVA: se nao estiver no Redis, aciona o Hub e espera o dado chegar ---
@router.get("/")
async def get_news(
    key: str,
    client: RedisClient,
    start: int = 0,
    stop: int = -1,
    coletar: bool = True,   # coletar=false: so le o cache, nunca aciona o Hub
):
    termo_original = key            # com acento: e o que vai para a NewsAPI
    key = tratar_texto(key)         # e a chave do Redis (mesma regra do loader)

    estado = "ok"
    if coletar:
        estado = await garantir_dado(client, "news", key, termo=termo_original)

    items = await client.lrange(f"news:{key}", start, stop)
    if not items:
        resposta = tratar_estado(estado, key)
        if resposta:
            return resposta
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lista não encontrada ou vazia",
        )
    return {"key": key, "count": len(items), "items": items}


