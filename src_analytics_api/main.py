# app/main.py



from contextlib import asynccontextmanager
import redis.asyncio as redis
from fastapi import FastAPI

from core.config import settings
from routes import news, stock_prices, macro_indicators, bank_financials, all_sync


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
    )
    try:
        yield
    finally:
        await app.state.redis.aclose()


app = FastAPI(title="FastAPI + Redis", lifespan=lifespan)
app.include_router(news.router, prefix="/news", tags=["news"])
app.include_router(stock_prices.router, prefix="/stock-prices", tags=["stock-prices"])
app.include_router(macro_indicators.router, prefix="/macro-indicators", tags=["macro-indicators"])
app.include_router(bank_financials.router, prefix="/bank-financials", tags=["bank-financials"])

app.include_router(all_sync.router, prefix="/all-sync", tags=["all-sync"])