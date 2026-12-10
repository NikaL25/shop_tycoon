"""SQLAlchemy 2.x PostgreSQL engine, declarative base, and FastAPI session dependency."""

from collections.abc import Generator
import time
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import mask_database_url, normalize_postgres_url, settings


class Base(DeclarativeBase):
    """Shared SQLAlchemy Declarative Base for all ORM models."""


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create a PostgreSQL SQLAlchemy 2.x engine configured for Docker & Neon."""
    url = normalize_postgres_url(database_url or settings.database_url)
    return create_engine(
        url,
        future=True,
        pool_pre_ping=True,   # Safely recovers connections after Neon scale-to-zero or container restarts
        pool_recycle=300,     # Recycle idle connections every 5 minutes
        pool_size=5,
        max_overflow=10,
        echo=False,
    )


engine = create_db_engine()
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def verify_database_connection(
    target_engine: Engine | None = None,
    *,
    retries: int = 5,
    delay_seconds: float = 1.0,
) -> None:
    """Verify PostgreSQL connectivity at startup with clear, credential-safe error reporting."""
    eng = target_engine or engine
    safe_target = mask_database_url(str(eng.url))
    last_error: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except OperationalError as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(delay_seconds)

    raise RuntimeError(
        f"Unable to connect to PostgreSQL at {safe_target} after {retries} attempts. "
        "Verify that Docker PostgreSQL is running (`docker compose up -d db`) "
        "or check your Neon DATABASE_URL and network/SSL settings in backend/.env."
    ) from last_error


def verify_schema_migrated(target_engine: Engine | None = None) -> None:
    """Ensure Alembic migrations have been applied rather than auto-creating tables."""
    eng = target_engine or engine
    inspector = inspect(eng)
    existing_tables = set(inspector.get_table_names())
    required = {"stores", "products", "operations", "finance_transactions"}
    missing = sorted(required - existing_tables)
    if missing:
        raise RuntimeError(
            f"PostgreSQL schema is missing required tables: {', '.join(missing)}. "
            "Run Alembic migrations first: `cd backend && alembic upgrade head`."
        )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a PostgreSQL database session per HTTP request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
