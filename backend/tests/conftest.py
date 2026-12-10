"""Async PostgreSQL test fixtures for Pytest (isolated `shop_tycoon_test` database)."""

import asyncio
from collections.abc import AsyncGenerator, Callable, Coroutine
import os
from pathlib import Path
import sys
from typing import Any
from urllib.parse import urlparse, urlunparse

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from alembic import command
from alembic.config import Config
import httpx
from httpx import ASGITransport
import pytest
import pytest_asyncio
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import normalize_postgres_url, settings
from app.database.seed import ensure_global_catalog
from app.database.session import get_db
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
    "refresh_tokens",
    "users",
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


async def truncate_all_tables(engine: AsyncEngine) -> None:
    tables_sql = ", ".join(f'"{t}"' for t in ALL_APP_TABLES)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE TABLE {tables_sql} RESTART IDENTITY CASCADE"))


@pytest.fixture(scope="session")
def test_db_url() -> str:
    url = _resolve_test_db_url()
    _ensure_test_database_exists(url)

    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))

    prev_unpooled = os.environ.get("DATABASE_URL_UNPOOLED")
    prev_db = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = url
    os.environ["DATABASE_URL_UNPOOLED"] = url
    try:
        settings.database_url = url
        settings.database_url_unpooled = url
        command.upgrade(alembic_cfg, "head")
    finally:
        if prev_db is not None:
            os.environ["DATABASE_URL"] = prev_db
        if prev_unpooled is not None:
            os.environ["DATABASE_URL_UNPOOLED"] = prev_unpooled

    return url


@pytest_asyncio.fixture()
async def pg_engine(test_db_url: str) -> AsyncGenerator[AsyncEngine, None]:
    # NullPool ensures clean event-loop isolation across tests and real parallel PG connections
    engine = create_async_engine(test_db_url, future=True, poolclass=NullPool)
    await truncate_all_tables(engine)
    factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, autocommit=False, autoflush=False, expire_on_commit=False
    )
    async with factory() as db:
        await ensure_global_catalog(db, commit=True)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture()
async def session_factory(pg_engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=pg_engine,
        class_=AsyncSession,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )


@pytest_asyncio.fixture()
async def app_instance(session_factory: async_sessionmaker[AsyncSession]):
    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield app
    finally:
        app.dependency_overrides.clear()


@pytest_asyncio.fixture()
async def anon_client(app_instance) -> AsyncGenerator[httpx.AsyncClient, None]:
    transport = ASGITransport(app=app_instance)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest_asyncio.fixture()
async def make_user_client(
    app_instance,
) -> AsyncGenerator[
    Callable[[str, str], Coroutine[Any, Any, tuple[httpx.AsyncClient, dict[str, Any]]]],
    None,
]:
    created_clients: list[httpx.AsyncClient] = []

    async def _factory(
        email: str, password: str = "SecurePass123!"
    ) -> tuple[httpx.AsyncClient, dict[str, Any]]:
        transport = ASGITransport(app=app_instance)
        ac = httpx.AsyncClient(transport=transport, base_url="http://testserver")
        created_clients.append(ac)
        resp = await ac.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password},
        )
        assert resp.status_code == 201, resp.text
        csrf = ac.cookies.get("csrf_token")
        if csrf:
            ac.headers["X-CSRF-Token"] = csrf
        return ac, resp.json()

    try:
        yield _factory
    finally:
        for ac in created_clients:
            await ac.aclose()


@pytest_asyncio.fixture()
async def client(make_user_client) -> httpx.AsyncClient:
    ac, _ = await make_user_client("owner@shoptycoon.app", "SecurePass123!")
    return ac
