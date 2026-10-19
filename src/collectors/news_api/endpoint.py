"""
collectors/news_api/endpoint.py

Router de notícias (NewsAPI) -- fino, so orquestra. Mesmo padrao de
collectors/brapi_api/endpoints.py: a rota valida o request (schema) e delega
ao service, que coleta e publica no Kafka (raw.news).
"""

from fastapi import APIRouter, status

from schemas.news_schema import IngestNewsRequest, IngestNewsResponse
from services.news_api_services import execute_news_ingestion

router = APIRouter(prefix="/v1/ingest", tags=["news-api"])


@router.post("/news-api", response_model=IngestNewsResponse, status_code=status.HTTP_202_ACCEPTED)
async def ingest_news(payload: IngestNewsRequest) -> IngestNewsResponse:
    return await execute_news_ingestion(payload)
