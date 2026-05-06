import sys
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from alembic.config import Config
from alembic import command

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import app.db as db_module
from app.main import app


@pytest.fixture
def patch_checkout_session(monkeypatch):
    def _patch(session_id: str, url: str = "https://checkout.stripe.test/session") -> None:
        def fake(**kwargs):
            return SimpleNamespace(id=session_id, url=url)

        monkeypatch.setattr("app.api.v1.subscriptions.create_checkout_session", fake)

    return _patch


@pytest.fixture(autouse=True)
def setup_test_db():
    test_database_url = os.getenv("TEST_DATABASE_URL")
    if not test_database_url:
        raise RuntimeError("TEST_DATABASE_URL is required for tests")
    if not test_database_url.startswith("postgresql"):
        raise RuntimeError("TEST_DATABASE_URL must point to PostgreSQL")

    test_db_url = make_url(test_database_url)
    admin_db_name = os.getenv("TEST_DATABASE_ADMIN_DB", "postgres")
    admin_engine = create_engine(test_db_url.set(database=admin_db_name), isolation_level="AUTOCOMMIT")
    quoted_test_db_name = test_db_url.database.replace('"', '""')
    with admin_engine.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :db_name"),
            {"db_name": test_db_url.database},
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{quoted_test_db_name}"'))
    admin_engine.dispose()

    test_engine = create_engine(test_database_url)
    db_module.engine = test_engine

    from app.core import config as app_config
    app_config.settings.DATABASE_URL = test_database_url

    with test_engine.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))

    alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(alembic_cfg, "head")
    yield


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client
