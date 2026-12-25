from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./veyro.db"
    auto_create_tables: bool = True  # Set false in production and use Alembic migrations instead
    jwt_secret_key: str = "dev-only-change-me-to-a-long-random-secret"
    jwt_audience: str = "rentpilot"
    cors_origins: list[str] = ["http://localhost:3000"]
    frontend_url: str = "http://localhost:3000"
    backend_public_url: str = "http://localhost:8001"
    google_client_id: str = ""
    google_client_secret: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True

    # Paystack secret key (test or live). Webhooks are refused with 503 while this is empty.
    paystack_secret_key: str = ""

    @field_validator("database_url")
    @classmethod
    def use_async_postgres_driver(cls, value: str) -> str:
        # Render gives "postgres://" or "postgresql://". The async engine needs "postgresql+asyncpg://".
        if value.startswith("postgres://"):
            value = "postgresql://" + value[len("postgres://"):]
        if value.startswith("postgresql://"):
            value = "postgresql+asyncpg://" + value[len("postgresql://"):]
        return value


settings = Settings()