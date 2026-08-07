"""Shared test fixtures."""

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from secret_santa.main import create_app


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    """A TestClient running the full app against a throwaway file-backed
    SQLite database. Entering the client context triggers the startup
    lifespan, so real Alembic migrations run against the temp database."""
    app = create_app(db_url=f"sqlite:///{tmp_path / 'test.db'}")
    with TestClient(app) as test_client:
        yield test_client
