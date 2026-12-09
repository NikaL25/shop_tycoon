"""Isolated SQLite test database fixtures for Pytest."""

from collections.abc import Generator
from decimal import Decimal
from pathlib import Path
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.database.seed import seed_initial_data
from app.database.session import Base, create_db_engine, get_db
from app.main import create_app


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_shop_tycoon.db"


@pytest.fixture()
def db_session(db_path: Path) -> Generator[Session, None, None]:
    engine = create_db_engine(f"sqlite:///{db_path.as_posix()}")
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
    )
    session = TestingSession()
    seed_initial_data(session, initial_capital=Decimal("1500.00"))
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_path: Path) -> Generator[TestClient, None, None]:
    engine = create_db_engine(f"sqlite:///{db_path.as_posix()}")
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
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
    engine.dispose()
