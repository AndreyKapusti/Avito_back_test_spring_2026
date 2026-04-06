import os
import secrets
from typing import Optional

from pydantic import PostgresDsn, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Project
    PROJECT_NAME: str = "Room Booking Service"
    VERSION: str = "1.0.0"
    DEBUG: bool = True

    # Database type
    DATABASE_TYPE: str = "postgres"  # Меняем на postgres

    # Security
    SECRET_KEY: str = os.getenv("SECRET_KEY", secrets.token_urlsafe(32))
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    # Database
    POSTGRES_SERVER: str = "localhost"  # Для локальной разработки
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "room_booking"
    DATABASE_URL: Optional[str] = None

    # Metrics
    METRICS_ENABLED: bool = True

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def assemble_db_connection(cls, v: Optional[str], values) -> str:
        if isinstance(v, str):
            return v

        if values.data.get("DATABASE_TYPE") == "sqlite":
            return "sqlite+aiosqlite:///./room_booking.db"
        else:
            # PostgreSQL
            return str(
                PostgresDsn.build(
                    scheme="postgresql+psycopg",
                    username=values.data.get("POSTGRES_USER"),
                    password=values.data.get("POSTGRES_PASSWORD"),
                    host=values.data.get("POSTGRES_SERVER"),
                    path=values.data.get("POSTGRES_DB") or "",
                )
            )

    # Test users for dummy login
    ADMIN_USER_ID: str = "11111111-1111-1111-1111-111111111111"
    ADMIN_EMAIL: str = "admin@example.com"
    USER_USER_ID: str = "22222222-2222-2222-2222-222222222222"
    USER_EMAIL: str = "user@example.com"

    # Conference service mock
    CONFERENCE_SERVICE_URL: str = "http://mock-conference-service:8081"
    CONFERENCE_SERVICE_TIMEOUT: int = 5

    # Slot generation
    SLOT_DURATION_MINUTES: int = 30
    DEFAULT_SLOTS_LOOKUP_DAYS: int = 7

    # Pagination
    MAX_PAGE_SIZE: int = 100
    DEFAULT_PAGE_SIZE: int = 20

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
