"""PostgreSQL test database fixtures for Pytest (isolated `shop_tycoon_test` database)."""

from collections.abc import Generator
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse, urlunparse
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import normalize_postgres_url, settings
from app.database.seed import seed_initial_data
from app.database.session import create_db_engine, get_db
from app.main import create_app


ALL_APP_TABLES = [
    "automation_logs",
    "automation_rules",
    "demand_adaptation_logs",
    "demand_profiles",
    "finance_transactions",
    "operation_items",
    "operations",
    "inventories",
    "products",
    "game_days",
    "suppliers",
    "stores",
    "business_state",
]


def _resolve_test_db_url() -> str:
    if settings.test_database_url:
        return settings.test_database_url
    parsed = urlparse(settings.migration_database_url)
    base_db = parsed.path.lstrip("/") or "shop_tycoon"
    test_db = base_db if base_db.endswith("_test") else f"{base_db}_test"
    return normalize_postgres_url(urlunparse(parsed._replace(path=f"/{test_db}")))


def _ensure_test_database_exists(test_url: str) -> None:
    parsed = urlparse(test_url)
    test_db_name = parsed.path.lstrip("/")
    admin_url = urlunparse(parsed._replace(path="/postgres"))
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    try:
        with admin_engine.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": test_db_name},
            ).scalar()
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{test_db_name}"'))
    finally:
        admin_engine.dispose()


def truncate_all_tables(engine: Engine) -> None:
    tables_sql = ", ".join(f'"{t}"' for t in ALL_APP_TABLES)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {tables_sql} RESTART IDENTITY CASCADE"))


@pytest.fixture(scope="session")
def test_db_url() -> str:
    url = _resolve_test_db_url()
    _ensure_test_database_exists(url)

    # Apply real Alembic migrations to the isolated test PostgreSQL database
    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    # Temporarily override settings URL used in alembic/env.py via environment or direct upgrade
    import os
    prev_unpooled = os.environ.get("DATABASE_URL_UNPOOLED")
    prev_db = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = url
    os.environ["DATABASE_URL_UNPOOLED"] = url
    try:
        # Refresh settings cached attribute on alembic env import if needed
        settings.database_url = url
        settings.database_url_unpooled = url
        command.upgrade(alembic_cfg, "head")
    finally:
        if prev_db is not None:
            os.environ["DATABASE_URL"] = prev_db
        if prev_unpooled is not None:
            os.environ["DATABASE_URL_UNPOOLED"] = prev_unpooled

    return url


@pytest.fixture(scope="session")
def pg_engine(test_db_url: str) -> Generator[Engine, None, None]:
    engine = create_db_engine(test_db_url)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(pg_engine: Engine) -> Generator[Session, None, None]:
    truncate_all_tables(pg_engine)
    TestingSession = sessionmaker(
        bind=pg_engine, autocommit=False, autoflush=False, expire_on_commit=False
    )
    session = TestingSession()
    seed_initial_data(session, initial_capital=Decimal("1500.00"))
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(pg_engine: Engine) -> Generator[TestClient, None, None]:
    truncate_all_tables(pg_engine)
    TestingSession = sessionmaker(
        bind=pg_engine, autocommit=False, autoflush=False, expire_on_commit=False
    )
    seed_db = TestingSession()
    seed_initial_data(seed_db, initial_capital=Decimal("1500.00"))
    seed_db.close()

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
