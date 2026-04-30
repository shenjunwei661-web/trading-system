"""Application configuration using pydantic-settings."""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    model_config = {"extra": "ignore", "env_file": "../.env.oi", "env_file_encoding": "utf-8"}

    # App
    APP_NAME: str = "Crypto Trading System"
    DEBUG: bool = True
    SECRET_KEY: str = "change-me-in-production"

    # Database - auto-detect: SQLite for local dev, PostgreSQL for production
    DATABASE_URL: str = "sqlite+aiosqlite:///./trading.db"
    DATABASE_URL_SYNC: str = "sqlite:///./trading.db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # API
    API_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173", "http://localhost:3001"]

    # JWT
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_HOURS: int = 24

    # Proxy (for Binance API)
    PROXY: Optional[str] = "http://127.0.0.1:7890"

    # Default exchange
    DEFAULT_EXCHANGE: str = "binance"

    # Trading defaults
    DEFAULT_LEVERAGE: int = 3
    MAX_POSITIONS: int = 5
    RISK_PER_TRADE_PCT: float = 2.0

    # Binance API (from .env.oi)
    BINANCE_API_KEY: Optional[str] = None
    BINANCE_API_SECRET: Optional[str] = None

    # Telegram (from .env.oi)
    TG_BOT_TOKEN: Optional[str] = None
    TG_CHAT_ID: Optional[str] = None

    # Intelligence / News API
    CRYPTOPANIC_TOKEN: Optional[str] = None

    # Paths
    EXISTING_DATA_DIR: str = "/Users/mac/trading-scanner"


settings = Settings()
