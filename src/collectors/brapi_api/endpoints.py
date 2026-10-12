"""
collectors/brapi/endpoints.py

Router de cotacoes (brapi.dev) -- fino, so orquestra. Mesmo padrao de
collectors/micro_bcb/endpoints.py.
"""

from fastapi import APIRouter, status

from schemas.stock_schema import IngestStockPricesRequest, IngestStockPricesResponse
from services.stock_services import execute_stock_ingestion

router = APIRouter(prefix="/v1/ingest", tags=["stock-prices"])


@router.post("/stock-prices", response_model=IngestStockPricesResponse, status_code=status.HTTP_202_ACCEPTED)
async def ingest_stock_prices(payload: IngestStockPricesRequest) -> IngestStockPricesResponse:
    return await execute_stock_ingestion(payload.tickers)