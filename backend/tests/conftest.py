"""Shared pytest fixtures using an isolated temporary SQLite database and data dir."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_TMP_DIR = tempfile.TemporaryDirectory(prefix="retailiq_test_")
_DB_FILE = Path(_TMP_DIR.name) / "test_retailiq.db"

os.environ["ENVIRONMENT"] = "testing"
os.environ["DATABASE_URL"] = f"sqlite:///{_DB_FILE.as_posix()}"
os.environ["DATA_DIR"] = str(Path(_TMP_DIR.name) / "data")
os.environ["SEED_DEMO_DATA"] = "false"

from app.core.config import get_settings  # noqa: E402
from app.core.cache import analytics_cache, dataframe_cache  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import configure_database, get_engine, session_scope  # noqa: E402
from app.main import create_app  # noqa: E402

get_settings.cache_clear()
configure_database(os.environ["DATABASE_URL"])
Base.metadata.drop_all(bind=get_engine())
Base.metadata.create_all(bind=get_engine())


@pytest.fixture(scope="session")
def app():
    return create_app()


@pytest.fixture(scope="session")
def client(app):
    with TestClient(app) as tc:
        yield tc
    get_engine().dispose()
    _TMP_DIR.cleanup()


@pytest.fixture(autouse=True)
def _clear_caches():
    analytics_cache.clear()
    dataframe_cache.clear()
    yield


def register_user(client: TestClient, email: str, password: str = "StrongPass!123", name: str = "Test Analyst") -> dict:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": password, "include_demo_dataset": False},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
