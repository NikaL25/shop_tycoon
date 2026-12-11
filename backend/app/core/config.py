"""Application settings loaded from environment variables (Async PostgreSQL / Neon + JWT Auth)."""

import os
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


def normalize_postgres_url(raw_url: str, *, field_name: str = "DATABASE_URL") -> str:
    """
    Validate and normalize a PostgreSQL connection string for SQLAlchemy 2.x + async psycopg 3.
    - Rejects empty strings and SQLite URLs (no silent SQLite fallback).
    - Converts standard `postgres://` or `postgresql://` (e.g. Neon URLs) to `postgresql+psycopg://`.
    - Ensures `sslmode=require` is set automatically for Neon cloud hostnames.
    """
    url = (raw_url or "").strip()
    if not url:
        raise ValueError(
            f"{field_name} is required. Configure a PostgreSQL connection string in backend/.env "
            f"(see backend/.env.example)."
        )

    if url.startswith("sqlite"):
        raise ValueError(
            f"{field_name} must point to PostgreSQL, not SQLite. "
            "Start local PostgreSQL via `docker compose up -d db` or configure Neon in backend/.env."
        )

    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    elif not url.startswith("postgresql+psycopg://"):
        raise ValueError(
            f"{field_name} must use a PostgreSQL scheme (postgresql:// or postgresql+psycopg://)."
        )

    parsed = urlparse(url)
    if not parsed.hostname or not parsed.path.strip("/"):
        raise ValueError(
            f"{field_name} is missing a valid PostgreSQL hostname or database name."
        )

    # Neon cloud endpoints require TLS/SSL
    if parsed.hostname.endswith(".neon.tech"):
        query_params = dict(parse_qsl(parsed.query, keep_blank_values=True))
        query_params.setdefault("sslmode", "require")
        url = urlunparse(parsed._replace(query=urlencode(query_params)))

    return url


def mask_database_url(raw_url: str) -> str:
    """Return a log-safe connection description with password redacted."""
    parsed = urlparse(raw_url)
    host = parsed.hostname or "unknown-host"
    port = f":{parsed.port}" if parsed.port else ""
    db_name = parsed.path.lstrip("/") or "unknown-db"
    user = parsed.username or "user"
    return f"{parsed.scheme}://{user}:***@{host}{port}/{db_name}"


class Settings(BaseSettings):
    app_name: str = "Shop Tycoon API"
    app_version: str = "3.0.0"
    app_env: str = "development"
    debug: bool = False

    # Required PostgreSQL URL (local Docker PostgreSQL or Neon pooled endpoint)
    database_url: str
    # Optional direct (unpooled) PostgreSQL URL recommended by Neon for Alembic migrations
    database_url_unpooled: str | None = None
    # Optional dedicated PostgreSQL database for Pytest
    test_database_url: str | None = None

    # JWT & Cookie Authentication settings (never hardcode real secrets in source code)
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    cookie_secure: bool | None = None
    cookie_samesite: str | None = None

    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,"
        "https://shop-tycoon-chi.vercel.app"
    )
    # Allows Vercel preview deployments for this project alongside exact CORS_ORIGINS
    cors_origin_regex: str | None = r"^https://shop-tycoon(-[a-z0-9-]+)?\.vercel\.app$"
    max_simulation_days_per_run: int = 30
    max_operations_per_simulation: int = 2000
    default_adaptation_alpha: Decimal = Decimal("0.30")

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("database_url")
    @classmethod
    def _validate_database_url(cls, value: str) -> str:
        return normalize_postgres_url(value, field_name="DATABASE_URL")

    @field_validator("database_url_unpooled")
    @classmethod
    def _validate_unpooled_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return normalize_postgres_url(value, field_name="DATABASE_URL_UNPOOLED")

    @field_validator("test_database_url")
    @classmethod
    def _validate_test_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return normalize_postgres_url(value, field_name="TEST_DATABASE_URL")

    @field_validator("jwt_secret_key")
    @classmethod
    def _validate_jwt_secret(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if len(cleaned) < 16:
            raise ValueError(
                "JWT_SECRET_KEY must be set in backend/.env and be at least 16 characters long."
            )
        return cleaned

    @field_validator("cookie_samesite")
    @classmethod
    def _validate_cookie_samesite(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        normalized = value.strip().lower()
        if normalized not in {"lax", "strict", "none"}:
            raise ValueError("COOKIE_SAMESITE must be one of: lax, strict, none.")
        return normalized

    @field_validator("cors_origin_regex")
    @classmethod
    def _validate_cors_origin_regex(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return value.strip()

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production" or bool(os.getenv("RENDER"))

    @property
    def effective_cookie_samesite(self) -> str:
        """Default to SameSite=none in production/Render (cross-origin Vercel -> Render), lax locally."""
        if self.cookie_samesite is not None:
            return self.cookie_samesite
        return "none" if self.is_production else "lax"

    @property
    def effective_cookie_secure(self) -> bool:
        """Browsers require Secure=True whenever SameSite=None or running on HTTPS production."""
        if self.effective_cookie_samesite == "none":
            return True
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.is_production

    @property
    def migration_database_url(self) -> str:
        """Direct connection URL for Alembic migrations (prefers DATABASE_URL_UNPOOLED for Neon)."""
        return self.database_url_unpooled or self.database_url

    @property
    def safe_database_target(self) -> str:
        return mask_database_url(self.database_url)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
