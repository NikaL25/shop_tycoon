"""Async FastAPI application entrypoint for Shop Tycoon (PostgreSQL + Auth + Row Locking)."""

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.catalog import router as catalog_router
from app.api.gameplay import router as gameplay_router
from app.api.operations_finance import router as operations_finance_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.database.seed import ensure_global_catalog
from app.database.session import (
    AsyncSessionLocal,
    dispose_engine,
    verify_database_connection,
    verify_schema_migrated,
)
import app.models  # noqa: F401

logger = logging.getLogger("shop_tycoon")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Verify PostgreSQL connectivity and Alembic-managed schema (no create_all() in production!)
    await verify_database_connection()
    await verify_schema_migrated()
    logger.info("Connected asynchronously to PostgreSQL target: %s", settings.safe_database_target)

    # Ensure shared starter suppliers & global product catalog exist (per-user business is created on register)
    async with AsyncSessionLocal() as db:
        await ensure_global_catalog(db, commit=True)

    try:
        yield
    finally:
        await dispose_engine()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        description=(
            "Full-stack retail tycoon simulation API powered by async SQLAlchemy 2.x + psycopg 3 "
            "on PostgreSQL (Docker & Neon), JWT + HttpOnly cookie multi-user authentication with "
            "strict per-user data isolation, pessimistic PostgreSQL SELECT FOR UPDATE inventory "
            "row locking, Alembic migrations, strict Decimal accounting, seeded day simulation, "
            "auto-reordering, exponential smoothing demand adaptation, and multi-store progression."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-CSRF-Token"],
    )

    register_exception_handlers(app)

    @app.get("/api/v1/health", tags=["Health"])
    async def health_check() -> dict[str, str]:
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": settings.app_version,
            "env": settings.app_env,
            "database": "postgresql+async",
        }

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(catalog_router, prefix="/api/v1")
    app.include_router(operations_finance_router, prefix="/api/v1")
    app.include_router(gameplay_router, prefix="/api/v1")
    return app


app = create_app()
