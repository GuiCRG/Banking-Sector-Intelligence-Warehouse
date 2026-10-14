"""
services/stock_services.py

Orquestra a coleta de cotacoes via brapi e a publicacao no Kafka. Espelha
services/micro_services.py::execute_ifdata_ingestion.


"""

from loguru import logger

from core.kafka_producer import kafka_producer
from collectors.brapi_api.stock_collector import fetch_stock_prices
from schemas.stock_schema import IngestStockPricesResponse, StockPriceResult


# def _normalize_stock_record(ticker: str, quote: dict) -> dict:
#     return {
#         "source": "brapi",
#         "ticker": ticker,
#         "price": quote.get("regularMarketPrice"),
#         "currency": quote.get("currency"),
#         "market_time": quote.get("regularMarketTime"),
#     }


# async def execute_stock_ingestion(tickers: list[str]) -> IngestStockPricesResponse:
#     cotacoes = await fetch_stock_prices(tickers)

#     resultados: list[StockPriceResult] = []
#     for ticker in tickers:
#         ticker_norm = ticker.strip().upper()
#         quote = cotacoes.get(ticker_norm)

#         if quote is None:
#             resultados.append(StockPriceResult(ticker=ticker, status="not_found"))
#             continue

#         payload = _normalize_stock_record(ticker_norm, quote)
#         try:
#             await kafka_producer.send("raw.stock_prices", payload)
#             resultados.append(StockPriceResult(ticker=ticker, price=payload["price"], status="ok"))
#         except Exception as exc:  # noqa: BLE001
#             logger.error("Falha ao publicar cotacao de {}: {}", ticker, exc)
#             resultados.append(StockPriceResult(ticker=ticker, status="failed", error=str(exc)))

#     return IngestStockPricesResponse(status="accepted", results=resultados)




def _extract_quote_fields(quote: dict) -> dict:
    """Mapeia o JSON da brapi (camelCase) para os campos do StockPriceResult (snake_case)."""
    return {
        "short_name": quote.get("shortName"),
        "long_name": quote.get("longName"),
        "currency": quote.get("currency"),
        "price": quote.get("regularMarketPrice"),
        "day_high": quote.get("regularMarketDayHigh"),
        "day_low": quote.get("regularMarketDayLow"),
        "day_range": quote.get("regularMarketDayRange"),
        "change": quote.get("regularMarketChange"),
        "change_percent": quote.get("regularMarketChangePercent"),
        "market_time": quote.get("regularMarketTime"),
        "market_cap": quote.get("marketCap"),
        "volume": quote.get("regularMarketVolume"),
        "previous_close": quote.get("regularMarketPreviousClose"),
        "open": quote.get("regularMarketOpen"),
        "fifty_two_week_range": quote.get("fiftyTwoWeekRange"),
        "fifty_two_week_low": quote.get("fiftyTwoWeekLow"),
        "fifty_two_week_high": quote.get("fiftyTwoWeekHigh"),
        "price_earnings": quote.get("priceEarnings"),
        "earnings_per_share": quote.get("earningsPerShare"),
        "logo_url": quote.get("logourl"),
    }


def _normalize_stock_record(ticker: str, fields: dict) -> dict:
    """Payload que vai pro Kafka (raw.stock_prices)."""
    market_time = fields["market_time"]
    return {"source": "brapi", "ticker": ticker, **{**fields, "market_time": str(market_time) if market_time else None}}


async def execute_stock_ingestion(tickers: list[str]) -> IngestStockPricesResponse:
    cotacoes = await fetch_stock_prices(tickers)

    resultados: list[StockPriceResult] = []
    for ticker in tickers:
        ticker_norm = ticker.strip().upper()
        quote = cotacoes.get(ticker_norm)

        if quote is None:
            resultados.append(StockPriceResult(ticker=ticker, status="not_found"))
            continue

        fields = _extract_quote_fields(quote)
        payload = _normalize_stock_record(ticker_norm, fields)
        try:
            await kafka_producer.send("raw.stock_prices", payload)
            resultados.append(StockPriceResult(ticker=ticker, status="ok", **fields))

            
        except Exception as exc:  # noqa: BLE001
            logger.error("Falha ao publicar cotacao de {}: {}", ticker, exc)
            resultados.append(StockPriceResult(ticker=ticker, status="failed", error=str(exc), **fields))

    return IngestStockPricesResponse(status="accepted", results=resultados)