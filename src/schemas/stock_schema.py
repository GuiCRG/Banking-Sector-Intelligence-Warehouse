from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class IngestStockPricesRequest(BaseModel):
    tickers: list[str] = Field(..., min_length=1, description="Tickers B3, ex: ITUB4, BBDC4")


class StockPriceResult(BaseModel):
    ticker: str
    status: str  # "ok" | "not_found" | "failed"
    error: Optional[str] = None

    # CAMPOS REMOVIDOS PARA EVITAR RETORNO MUITO GRANDE
    # Mantemos apenas o status e o ticker, para evitar que o retorno seja muito pesado
    
    #short_name: Optional[str] = None
    #long_name: Optional[str] = None
    #currency: Optional[str] = None
    #price: Optional[float] = None                      # regularMarketPrice
    #day_high: Optional[float] = None                   # regularMarketDayHigh
    #day_low: Optional[float] = None                    # regularMarketDayLow
    #day_range: Optional[str] = None                    # regularMarketDayRange
    #change: Optional[float] = None                     # regularMarketChange
    #change_percent: Optional[float] = None             # regularMarketChangePercent
    #market_time: Optional[datetime] = None             # regularMarketTime
    #market_cap: Optional[int] = None                   # marketCap
    #volume: Optional[int] = None                       # regularMarketVolume
    #previous_close: Optional[float] = None             # regularMarketPreviousClose
    #open: Optional[float] = None                       # regularMarketOpen
    #fifty_two_week_range: Optional[str] = None         # fiftyTwoWeekRange
    #fifty_two_week_low: Optional[float] = None         # fiftyTwoWeekLow
    #fifty_two_week_high: Optional[float] = None        # fiftyTwoWeekHigh
    #price_earnings: Optional[float] = None             # priceEarnings
    #earnings_per_share: Optional[float] = None         # earningsPerShare
    #logo_url: Optional[str] = None                     # logourl


class IngestStockPricesResponse(BaseModel):
    status: str
    results: list[StockPriceResult]