"""
collectors/micro_bcb/endpoints.py

Router do IF.data -- fino, so orquestra. Mesmo padrao do arquivo de
macro_bcb que voce mandou (APIRouter, loguru, delega pro service).
"""

from fastapi import APIRouter, HTTPException, status
from loguru import logger

from schemas.micro_schema import IngestBankFinancialsRequest, IngestBankFinancialsResponse
from services.micro_services import execute_ifdata_ingestion

router = APIRouter(prefix="/v1/ingest", tags=["bank-financials"])


@router.post("/bank-financials", response_model=IngestBankFinancialsResponse, status_code=status.HTTP_202_ACCEPTED)
async def ingest_bank_financials(payload: IngestBankFinancialsRequest) -> IngestBankFinancialsResponse:
    try:
        return await execute_ifdata_ingestion(
            identifiers=payload.identifiers,
            start=payload.start,
            end=payload.end,
            escopo=payload.escopo,
        )
    except FileNotFoundError as exc:
        # seed nao encontrado/nao populado ainda
        logger.error("Seed de bancos ausente: {}", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))