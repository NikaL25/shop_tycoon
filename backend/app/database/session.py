"""SQLAlchemy 2.x Async PostgreSQL engine, declarative base, and FastAPI AsyncSession dependency."""

import asyncio
from collections.abc import AsyncGenerator
import sys
from sqlalchemy import inspect, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import mask_database_url, normalize_postgres_url, settings


# psycopg 3 async requires SelectorEventLoop on Windows (ProactorEventLoop is unsupported)
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


class Base(DeclarativeBase):
    """Shared SQLAlchemy Declarative Base for all ORM models."""


def create_async_db_engine(database_url: str | None = None) -> AsyncEngine:
    """Create an async PostgreSQL SQLAlchemy 2.x engine powered by psycopg 3."""
    url = normalize_postgres_url(database_url or settings.database_url)
    return create_async_engine(
        url,
        future=True,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=10,
        echo=False,
    )


async_engine = create_async_db_engine()
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


async def verify_database_connection(
    target_engine: AsyncEngine | None = None,
    *,
    retries: int = 5,
    delay_seconds: float = 1.0,
) -> None:
    """Verify async PostgreSQL connectivity at startup with credential-safe error reporting."""
    eng = target_engine or async_engine
    safe_target = mask_database_url(str(eng.url))
    last_error: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            async with eng.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return
        except OperationalError as exc:
            last_error = exc
            if attempt < retries:
                await asyncio.sleep(delay_seconds)

    raise RuntimeError(
        f"Unable to connect to PostgreSQL at {safe_target} after {retries} attempts. "
        "Verify that Docker PostgreSQL is running (`docker compose up -d db`) "
        "or check your Neon DATABASE_URL and network/SSL settings in backend/.env."
    ) from last_error


async def verify_schema_migrated(target_engine: AsyncEngine | None = None) -> None:
    """Ensure Alembic migrations have been applied rather than auto-creating tables."""
    eng = target_engine or async_engine
    async with eng.connect() as conn:
        existing_tables = await conn.run_sync(
            lambda sync_conn: set(inspect(sync_conn).get_table_names())
        )
    required = {
        "users",
        "refresh_tokens",
        "business_state",
        "stores",
        "products",
        "operations",
        "finance_transactions",
    }
    missing = sorted(required - existing_tables)
    if missing:
        raise RuntimeError(
            f"PostgreSQL schema is missing required tables: {', '.join(missing)}. "
            "Run Alembic migrations first: `cd backend && alembic upgrade head`."
        )


async def dispose_engine(target_engine: AsyncEngine | None = None) -> None:
    """Dispose the async connection pool cleanly during application shutdown."""
    eng = target_engine or async_engine
    await eng.dispose()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI async dependency yielding an AsyncSession per HTTP request."""
    async with AsyncSessionLocal() as session:
        yield session
