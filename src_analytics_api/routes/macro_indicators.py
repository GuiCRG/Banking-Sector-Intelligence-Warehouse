# app/routes/macro_indicators.py
import json
from typing import Annotated, Any

import redis.asyncio as redis
from fastapi import APIRouter, Depends, HTTPException, status


from core.collector_service import garantir_dado, tratar_estado
from core.deps import get_redis
router = APIRouter()
RedisClient = Annotated[redis.Redis, Depends(get_redis)]




# --- ESTRUTURA ANTIGA (so le do Redis, sem coleta sob demanda) ---
# @router.get("/")
# async def get_macro_indicators(
#     key: str,
#     client: RedisClient,
#     start: int = 0,
#     stop: int = -1,
# ) -> dict[str, Any]:
#     items = await client.zrange(f"macro:{key}", start, stop)
#     if not items:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="Set não encontrada ou vazia",
#         )
#     return {"key": key, "count": len(items), "items": items}


# --- NOVA: se nao houver nenhuma serie macro no Redis, aciona o Hub e espera ---
# (macro e global: o Hub coleta o conjunto padrao de series, nao uma serie avulsa;
#  se ja existe alguma serie e a pedida nao, e 404 de verdade e nao coleta de novo)
@router.get("/")
async def get_macro_indicators(
    key: str,
    client: RedisClient,
    start: int = 0,
    stop: int = -1,
    coletar: bool = True,   # coletar=false: so le o cache, nunca aciona o Hub
):
    estado = "ok"
    if coletar:
        estado = await garantir_dado(client, "macro", None)

    items = await client.zrange(f"macro:{key}", start, stop)
    if not items:
        resposta = tratar_estado(estado, key)
        if resposta:
            return resposta
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Set não encontrada ou vazia",
        )
    return {"key": key, "count": len(items), "items": items}


