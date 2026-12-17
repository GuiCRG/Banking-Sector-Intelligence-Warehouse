# app/core/config.py



from pathlib import Path
import os
from pydantic_settings import BaseSettings, SettingsConfigDict

# Raiz do projeto (src/core/config.py -> parents[2]); assim o .env é achado
# independente do diretório de onde o uvicorn é iniciado.
ROOT_DIR = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):

    ''' Pydantic valida o tipo e garante que a variável existe.  '''


    ENVIRONMENT: str = "development"
    URL_IPCA_ACUM_12: str
    URL_SELIC_LAST12: str
    EXTERNAL_API_TIMEOUT: float = 5.0
    BRAPI_TOKEN: str | None = None
    KAFKA_ENABLED: bool = False
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:19092"
    KAFKA_CLIENT_ID: str = "bsiw-ingestion-api"
    NEWS_KEY: str | None = None 
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5433
    POSTGRES_DB: str = "bsiw"
    POSTGRES_USER: str = "bsiw"
    POSTGRES_PASSWORD: str | None = None   # sem padrão no código: vem só do .env

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True
    )

    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")


settings = Settings()