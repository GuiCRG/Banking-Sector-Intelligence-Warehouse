"""
services/stock_services.py

Orquestra a coleta de cotacoes via brapi e a publicacao no Kafka. Espelha
services/micro_services.py::execute_ifdata_ingestion.
"""

from loguru import logger

from core.kafka_producer import kafka_producer
from collectors.brapi_api.stock_collector import fetch_stock_prices
from schemas.stock_schema import IngestStockPricesResponse, StockPriceResult


def _normalize_stock_record(ticker: str, quote: dict) -> dict:
    return {
        "source": "brapi",
        "ticker": ticker,
        "price": quote.get("regularMarketPrice"),
        "currency": quote.get("currency"),
        "market_time": quote.get("regularMarketTime"),
    }


async def execute_stock_ingestion(tickers: list[str]) -> IngestStockPricesResponse:
    cotacoes = await fetch_stock_prices(tickers)

    resultados: list[StockPriceResult] = []
    for ticker in tickers:
        ticker_norm = ticker.strip().upper()
        quote = cotacoes.get(ticker_norm)

        if quote is None:
            resultados.append(StockPriceResult(ticker=ticker, status="not_found"))
            continue

        payload = _normalize_stock_record(ticker_norm, quote)
        try:
            await kafka_producer.send("raw.stock_prices", payload)
            resultados.append(StockPriceResult(ticker=ticker, price=payload["price"], status="ok"))
        except Exception as exc:  # noqa: BLE001
            logger.error("Falha ao publicar cotacao de {}: {}", ticker, exc)
            resultados.append(StockPriceResult(ticker=ticker, status="failed", error=str(exc)))

    return IngestStockPricesResponse(status="accepted", results=resultados)