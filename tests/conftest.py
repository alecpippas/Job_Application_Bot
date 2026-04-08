"""Pytest fixtures for API contract tests (M2)."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text


def _postgres_url() -> str:
    from backend.core.settings import get_settings

    return get_settings().database_url


@pytest.fixture(scope="session")
def postgres_available() -> bool:
    try:
        eng = create_engine(
            _postgres_url(),
            pool_pre_ping=True,
            connect_args={"connect_timeout": 5},
        )
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@pytest.fixture
def client(postgres_available: bool):
    if not postgres_available:
        pytest.skip("Postgres not reachable (start docker compose + migrations)")
    from fastapi.testclient import TestClient

    from backend.api.main import app

    with TestClient(app) as tc:
        yield tc


@pytest.fixture
def no_discovery_cooldown(monkeypatch: pytest.MonkeyPatch):
    """Avoid 429 between discovery tests in the same process."""

    def _noop() -> None:
        return None

    monkeypatch.setattr("backend.discovery.pipeline.check_discovery_cooldown", _noop)
