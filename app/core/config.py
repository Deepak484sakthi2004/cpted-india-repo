"""
app/core/config.py
------------------
Central configuration via Pydantic Settings.
All env vars are typed, validated at startup.
"""
import os
from functools import lru_cache
from typing import List, Literal

from pydantic import AnyHttpUrl, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve project root from this file's location — never from CWD.
# app/core/config.py → up two levels = project root
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_ENV_FILE = os.path.join(_PROJECT_ROOT, ".env")

# Eagerly load the .env into os.environ BEFORE pydantic-settings reads it.
# This is the most reliable method — works regardless of CWD, virtualenv,
# subprocess spawning (uvicorn --reload), or Alembic invocation.
from dotenv import load_dotenv  # noqa: E402
load_dotenv(_ENV_FILE, override=False)  # override=False: real env vars win


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application ---
    APP_ENV: Literal["development", "staging", "production"] = "development"
    APP_NAME: str = "ELearn Platform"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # --- Server ---
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4

    # --- Database ---
    DATABASE_URL: str
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    DATABASE_POOL_TIMEOUT: int = 30
    DATABASE_ECHO: bool = False

    # --- JWT ---
    JWT_ACCESS_SECRET: str
    JWT_REFRESH_SECRET: str
    JWT_ACCESS_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_EXPIRE_DAYS: int = 30
    JWT_ALGORITHM: str = "HS256"

    # --- Payment ---
    PAYMENT_PROVIDER: str = "razorpay"
    PAYMENT_KEY_ID: str = ""
    PAYMENT_KEY_SECRET: str = ""
    PAYMENT_WEBHOOK_SECRET: str = ""
    PAYMENT_CURRENCY: str = "INR"

    # --- CORS ---
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]
    CORS_ALLOW_CREDENTIALS: bool = True

    # --- Rate Limiting ---
    RATE_LIMIT_PER_MINUTE: int = 60
    RATE_LIMIT_AUTH_PER_MINUTE: int = 10

    # --- Logging ---
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: Literal["json", "text"] = "json"
    LOG_FILE: str = "/var/log/elearn/app.log"

    # --- Security ---
    BCRYPT_ROUNDS: int = 12
    ALLOWED_HOSTS: List[str] = ["localhost"]

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_db_url(cls, v: str) -> str:
        if not v.startswith("postgresql"):
            raise ValueError("Only PostgreSQL is supported")
        # Ensure async driver
        if "postgresql://" in v and "asyncpg" not in v:
            v = v.replace("postgresql://", "postgresql+asyncpg://")
        return v

    @model_validator(mode="after")
    def validate_secrets_in_production(self) -> "Settings":
        if self.APP_ENV == "production":
            if self.JWT_ACCESS_SECRET == "CHANGE_ME_generate_with_openssl_rand_hex_32":
                raise ValueError("JWT_ACCESS_SECRET must be changed in production")
            if len(self.JWT_ACCESS_SECRET) < 32:
                raise ValueError("JWT_ACCESS_SECRET must be at least 32 chars")
        return self

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings singleton. Call get_settings() everywhere."""
    return Settings()


settings = get_settings()