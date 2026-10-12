# import httpx
# from core.http_client import http_client
# from core.config import settings
# from utils.timed import timed
# import asyncio
# from loguru import logger

# from fastapi import APIRouter, status, HTTPException
# from loguru import logger

# from schemas.macro_schema import IngestMacroRequest, IngestMacroResponse, SeriesResult
# from services.macro_services import execute_macro_ingestion
# from typing import Any, Optional


# from utils.setup_logging import setup_logging 


# from collectors.macro_bcb.endpoints import fetch_bcb_series


# @app.post("/v1/ingest/bank-financials")
# async def ingest_bank_financials(bank_codes: list[str], start: str, end: str):
#     results = await fetch_bank_financials(bank_codes, start, end)
#     for code, records in results.items():
#         if isinstance(records, Exception):
#             logger.error(f"Falha ao coletar {code} do IF.data: {records}")
#             continue
#         for record in records:
#             payload = normalize_ifdata_record(bank_code=code, source="bcb_ifdata", **record)
#             await kafka_producer.send("raw.bank_financials", payload)
#     return {"status": "accepted", "banks": list(results.keys())}