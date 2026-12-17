# BSIW — Schemas (Hub)

Modelos Pydantic de entrada e saída das rotas de ingestão. O FastAPI usa esses modelos para validar o request e
para gerar a documentação em `/docs`.

| Arquivo | Request | Response |
|---|---|---|
| `macro_schema.py` | `IngestMacroRequest` (`meses`, `series_customizadas`) | `IngestMacroResponse`, com um `SeriesResult` por série |
| `micro_schema.py` | `IngestBankFinancialsRequest` (`identifiers`, `start`, `end`, `escopo`) | `IngestBankFinancialsResponse`, com um `BankFinancialResult` por banco |
| `stock_schema.py` | `IngestStockPricesRequest` (`tickers`) | `IngestStockPricesResponse`, com um `StockPriceResult` por ticker |
| `news_schema.py` | `IngestNewsRequest` (`termos`, `idioma`, `buscar_apenas_no_titulo`, `page_size`) | `IngestNewsResponse`, com um `NewsTermResult` por termo |
