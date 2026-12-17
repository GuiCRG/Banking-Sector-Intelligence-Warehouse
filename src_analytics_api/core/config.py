# app/core/config.py



from pathlib import Path
from dotenv import load_dotenv
import os
from pydantic_settings import BaseSettings, SettingsConfigDict



ROOT_DIR = Path(__file__).resolve().parents[2]



load_dotenv(ROOT_DIR / ".env")


class Settings_out(BaseSettings):

    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # --- Coleta sob demanda (quando o dado nao esta no Redis) ---
    HUB_URL: str = os.getenv("HUB_URL", "http://localhost:8000")              # Integration Hub (src/)
    POLL_INTERVAL: float = float(os.getenv("POLL_INTERVAL", "0.5"))          # segundos entre cada "ja chegou?"
    POLL_TIMEOUT: float = float(os.getenv("POLL_TIMEOUT", "30"))             # prazo total (POST no Hub + polling)
    LOCK_TTL: int = int(os.getenv("LOCK_TTL", "60"))                         # segundos que o lock dura
    NEGATIVE_TTL: int = int(os.getenv("NEGATIVE_TTL", "600"))                # "nao existe" lembrado por 10 min


settings = Settings_out()