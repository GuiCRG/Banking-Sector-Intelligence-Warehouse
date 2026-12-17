from pydantic import BaseModel, Field
from typing import Any, Optional




class SeriesResult(BaseModel):
    codigo: int
    data: Optional[list[dict[str, Any]]] = None
    error: Optional[str] = None




class IngestMacroRequest(BaseModel):
    meses: int = Field(default=12, ge=1, le=120, description="Quantidade de meses a recuperar")
    series_customizadas: Optional[dict[str, int]] = Field(
        default=None,
        description="Dicionário opcional com nomes e códigos do BCB. Se omitido, usa a lista padrão."
    )




class IngestMacroResponse(BaseModel):
    status: str
    total_coletado: int
    total_erros: int
    # resultados: dict[str, SeriesResult] --- remoção para evitar um http gigantesco no retorno, que pode ser pesado demais para o FastAPI lidar. Mantemos apenas o status e os totais.