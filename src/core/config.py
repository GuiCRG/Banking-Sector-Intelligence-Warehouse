# app/core/config.py



from pydantic_settings import BaseSettings, SettingsConfigDict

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

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True
    )


settings = Settings()