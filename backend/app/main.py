"""FastAPI application entrypoint for Shop Tycoon (PostgreSQL + Alembic)."""

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.catalog import router as catalog_router
from app.api.gameplay import router as gameplay_router
from app.api.operations_finance import router as operations_finance_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.database.seed import seed_initial_data
from app.database.session import (
    SessionLocal,
    verify_database_connection,
    verify_schema_migrated,
)
import app.models  # noqa: F401

logger = logging.getLogger("shop_tycoon")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Verify PostgreSQL connectivity and Alembic-managed schema (no create_all() in production!)
    verify_database_connection()
    verify_schema_migrated()
    logger.info("Connected to PostgreSQL target: %s", settings.safe_database_target)

    # Seed initial starter store ONLY when the PostgreSQL database has zero stores
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        description=(
            "Full-stack retail tycoon simulation API powered by PostgreSQL (Docker & Neon), "
            "SQLAlchemy 2.x, Alembic migrations, strict Decimal accounting, atomic operations, "
            "seeded day simulation, auto-reordering, exponential smoothing demand adaptation, "
            "and multi-store progression."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    @app.get("/api/v1/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": settings.app_version,
            "env": settings.app_env,
            "database": "postgresql",
        }

    app.include_router(catalog_router, prefix="/api/v1")
    app.include_router(operations_finance_router, prefix="/api/v1")
    app.include_router(gameplay_router, prefix="/api/v1")
    return app


app = create_app()
