"""Shared pytest fixtures.

Tests run against an isolated SQLite database (the ORM is written with portable
column types), so the suite needs no live Postgres. The FastAPI ``get_db``
dependency is overridden to use the test session.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# Make `app` importable (backend/ on path).
BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("OPENFORGE_DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("OPENFORGE_ARTIFACT_ROOT", str(tmp_path / "artifacts"))

    # Import AFTER env is set so Settings picks up the SQLite URL.
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.db.models import Base
    from app.db.session import get_db
    from app.main import app

    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
    os.environ.pop("OPENFORGE_DATABASE_URL", None)
