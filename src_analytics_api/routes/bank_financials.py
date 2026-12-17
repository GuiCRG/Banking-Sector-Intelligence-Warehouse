# app/routes/bank_financials.py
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
# async def get_bank_financials(
#     key: str,
#     client: RedisClient,
#     start: int = 0,
#     stop: int = -1,
# ) -> dict[str, Any]:
#     items = await client.zrange(f"bank_financials:{key}", start, stop)
#     if not items:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="Set não encontrada ou vazia",
#         )
#     return {"key": key, "count": len(items), "items": items}


# --- NOVA: se nao estiver no Redis, aciona o Hub e espera o dado chegar ---
@router.get("/")
async def get_bank_financials(
    key: str,
    client: RedisClient,
    start: int = 0,
    stop: int = -1,
    coletar: bool = True,   # coletar=false: so le o cache, nunca aciona o Hub
):
    estado = "ok"
    if coletar:
        estado = await garantir_dado(client, "bank_financials", key)

    items = await client.zrange(f"bank_financials:{key}", start, stop)
    if not items:
        resposta = tratar_estado(estado, key)
        if resposta:
            return resposta
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Set não encontrada ou vazia",
        )
    return {"key": key, "count": len(items), "items": items}
