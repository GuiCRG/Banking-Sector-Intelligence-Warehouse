from typing import Optional

from pydantic import BaseModel, Field


class IngestBankFinancialsRequest(BaseModel):
    identifiers: list[str] = Field(..., description="bank_code, cnpj_8 ou nome livre da instituicao")
    start: str = Field(..., description="Competencia inicial, formato YYYY-MM")
    end: str = Field(..., description="Competencia final, formato YYYY-MM")
    escopo: str = Field("prudencial", description="individual | prudencial | financeiro")


class BankFinancialResult(BaseModel):
    bank_code: str
    events_published: int
    unstable_status: Optional[str] = None  # "ok" | "skipped_no_range" | "failed" | None
    unstable_error: Optional[str] = None


class IngestBankFinancialsResponse(BaseModel):
    status: str
    results: list[BankFinancialResult]
    failures: list[dict]  # falha real na parte estavel (< 2025-01)