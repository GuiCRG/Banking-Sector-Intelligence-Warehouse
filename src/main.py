from contextlib import asynccontextmanager

from fastapi import FastAPI

from core.kafka_producer import kafka_producer
from collectors.macro_bcb.route_macro import router as macro_router
from collectors.micro_bcb.endpoint import router as ifdata_router
from collectors.brapi_api.endpoints import router as stock_price_router
from collectors.news_api.endpoint import router as news_api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Antes do yield: roda no startup. Depois: roda no shutdown.
    await kafka_producer.start()
    yield
    await kafka_producer.stop()


app = FastAPI(title="Integration Hub API", version="1.0.0", lifespan=lifespan)

# Registra as rotas de ingestão
app.include_router(macro_router)
app.include_router(ifdata_router)
app.include_router(stock_price_router)
app.include_router(news_api_router)