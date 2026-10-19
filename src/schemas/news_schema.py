from typing import Optional, List   
from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl




class IngestNewsRequest(BaseModel):
    termos: list[str] = Field(..., min_length=1)
    idioma: str = "pt"
    buscar_apenas_no_titulo: bool = True
    page_size: int = Field(100, ge=1, le=100)


class NewsTermResult(BaseModel):
    termo: str
    status: str            # "ok" | "empty" | "failed"
    total_results: int = 0
    published: int = 0     # quantos artigos foram pro Kafka
    error: Optional[str] = None


class IngestNewsResponse(BaseModel):
    status: str
    results: list[NewsTermResult]
