"""Pytest fixtures. Environment is configured before importing the app."""

from __future__ import annotations

import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="judolint-test-")

os.environ.setdefault("APP_ENV", "test")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP}/test.db"
os.environ["WORKER_ENABLED"] = "false"
os.environ["RENDER_ENABLED"] = "false"
# Force provider credentials empty so unit tests never depend on a local .env.
# Live integration tests read .env directly instead (see test_live_integrations).
os.environ["TAVILY_API_KEY"] = ""
os.environ["SEARXNG_BASE_URL"] = ""
os.environ["TOKENHARBOR_API_KEY"] = ""
os.environ["EVIDENCE_DIR"] = f"{_TMP}/evidence"
os.environ["OUTPUT_DIR"] = f"{_TMP}/output"
os.environ["REQUEST_DELAY"] = "0"
os.environ["API_AUTH_TOKEN"] = ""

import pytest  # noqa: E402

from judolint.config import Settings  # noqa: E402
from judolint.db import (  # noqa: E402
    Base,
    configure_database,
    get_engine,
    get_session_factory,
    init_db,
)
from judolint.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _database_schema():
    configure_database(os.environ["DATABASE_URL"])
    init_db()
    yield
    Base.metadata.drop_all(bind=get_engine())


@pytest.fixture(autouse=True)
def _clean_tables():
    Base.metadata.drop_all(bind=get_engine())
    Base.metadata.create_all(bind=get_engine())
    yield


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url=os.environ["DATABASE_URL"],
        allow_private_network=True,
        request_delay=0.0,
        render_enabled=False,
        evidence_dir=os.environ["EVIDENCE_DIR"],
        output_dir=os.environ["OUTPUT_DIR"],
        tokenharbor_api_key="",
        tavily_api_key="",
    )


@pytest.fixture
def session():
    factory = get_session_factory()
    db = factory()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client
