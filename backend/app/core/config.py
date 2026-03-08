from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_NAME: str = "TGArb"
    DEBUG: bool = False
    SECRET_KEY: str = "change_me"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 дней

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://tgarb:tgarb_secret@localhost:5432/tgarb"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Telegram MTProto
    TG_API_ID: int = 0
    TG_API_HASH: str = ""

    # Telegram Bot
    BOT_TOKEN: str = ""

    # Admin
    ADMIN_TG_ID: int = 0
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin"

    # Tracker
    TRACKER_BASE_URL: str = "https://yourdomain.com/r"

    # CPA
    ADMITAD_PUBLISHER_ID: Optional[str] = None
    ADMITAD_TOKEN: Optional[str] = None
    LEADGID_API_KEY: Optional[str] = None
    ALFALEADS_API_KEY: Optional[str] = None

    # Sessions path
    SESSIONS_DIR: str = "./sessions"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
