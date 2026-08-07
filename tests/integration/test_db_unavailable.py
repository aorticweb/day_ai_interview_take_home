"""Behavior when the database is unavailable.

The README's design notes call out that the database is a single point of
failure: the app has no degraded mode, so a request that cannot reach the
database fails with a 503 Service Unavailable and the service is effectively
down until the database returns. These tests pin that failure mode — and its
boundaries: the liveness probe stays up (it touches no state), recovery needs
no restart, and an app pointed at an unreachable database fails fast at
startup instead of serving requests it could never answer.

Unavailability is simulated by revoking all permissions on the SQLite file,
so every new connection fails to open it — the file-database analogue of a
database server that stops accepting connections.
"""

import os
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from secret_santa.main import create_app

# Root ignores file permissions, which would defeat the simulation.
pytestmark = pytest.mark.skipif(os.geteuid() == 0, reason="permission-based outage simulation requires non-root")


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "test.db"


@pytest.fixture
def client(db_path: Path) -> Iterator[TestClient]:
    """The full app on a real migrated file database, like the shared
    ``client`` fixture — except server exceptions become 500 responses (as in
    production) instead of being re-raised into the test."""
    app = create_app(db_url=f"sqlite:///{db_path}")
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def make_db_unavailable(db_path: Path) -> None:
    os.chmod(db_path, 0o000)


def restore_db(db_path: Path) -> None:
    os.chmod(db_path, 0o644)


def test_data_endpoints_fail_with_503_while_the_db_is_down(client: TestClient, db_path: Path) -> None:
    """Reads and writes alike surface the outage as 503 Service Unavailable
    in the uniform error shape — a dependency outage, not a bug (500)."""
    make_db_unavailable(db_path)

    response = client.post("/groups", json={"name": "family", "member_names": ["Alice", "Bob"]})
    assert response.status_code == 503
    assert response.json() == {"error": "DatabaseUnavailable", "detail": "the database is temporarily unavailable"}
    assert client.get(f"/groups/{'0' * 32}").status_code == 503
    assert client.post(f"/groups/{'0' * 32}/assignments", json={"year": 2026}).status_code == 503


def test_health_stays_up_while_the_db_is_down(client: TestClient, db_path: Path) -> None:
    """The liveness probe reports process health, not database health, so an
    orchestrator does not restart the app over a database outage."""
    make_db_unavailable(db_path)

    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_service_recovers_without_a_restart(client: TestClient, db_path: Path) -> None:
    """Connections are opened per request, so once the database returns the
    very next request succeeds — no process restart, no reconnect step."""
    make_db_unavailable(db_path)
    assert client.post("/groups", json={"name": "family", "member_names": ["Alice", "Bob"]}).status_code == 503

    restore_db(db_path)
    response = client.post("/groups", json={"name": "family", "member_names": ["Alice", "Bob"]})
    assert response.status_code == 201
    assert [member["name"] for member in response.json()["members"]] == ["Alice", "Bob"]


def test_startup_fails_fast_when_the_db_is_unreachable(tmp_path: Path) -> None:
    """The startup migration is the first database contact: pointing the app
    at an unreachable database (here: a directory that does not exist) aborts
    startup instead of booting a server that cannot answer anything."""
    app = create_app(db_url=f"sqlite:///{tmp_path}/no/such/directory/test.db")
    with pytest.raises(OperationalError):
        with TestClient(app):
            pass
