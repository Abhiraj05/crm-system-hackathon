from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    database_url: str = "sqlite:///./crm.db"
    secret_key: str = "local-development-secret-change-me"
    admin_email: str = "admin@example.com"
    admin_password: str = "change-this-before-deploying"
    frontend_origin: str = "http://localhost:3000"
    woocommerce_url: str = ""
    woocommerce_consumer_key: str = ""
    woocommerce_consumer_secret: str = ""
    groq_api_key: str = ""
    groq_model: str = "llama-3.1-8b-instant"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_use_tls: bool = True

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("database_url")
    @classmethod
    def resolve_relative_sqlite_path(cls, value: str) -> str:
        """Resolve relative SQLite files from the backend directory, not the shell cwd."""
        url = make_url(value)
        if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
            return value

        database_path = Path(url.database)
        if not database_path.is_absolute():
            database_path = BACKEND_DIR / database_path
        return url.set(database=database_path.resolve().as_posix()).render_as_string(
            hide_password=False
        )

    @property
    def async_database_url(self) -> str:
        """Return the configured database URL with an async-capable SQLAlchemy driver."""
        url = make_url(self.database_url)
        if url.drivername == "sqlite":
            url = url.set(drivername="sqlite+aiosqlite")
        elif url.drivername == "postgresql":
            url = url.set(drivername="postgresql+psycopg")
        return url.render_as_string(hide_password=False)


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide environment-backed application settings."""
    return Settings()


settings = get_settings()

