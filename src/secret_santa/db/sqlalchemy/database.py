"""Engine/session construction and programmatic Alembic migrations.

The database URL is resolved from the ``SECRET_SANTA_DB_URL`` environment
variable, defaulting to a SQLite file in the current working directory. Tests
pass their own URL (temp file or in-memory) instead.
"""

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

DEFAULT_DB_URL = "sqlite:///./secret_santa.db"

# Repo root relative to this file (src/secret_santa/db/database.py). Valid for
# the editable install this take-home uses; a packaged deployment would ship
# migrations as package data instead.
_REPO_ROOT = Path(__file__).resolve().parents[4]
MIGRATIONS_DIR = _REPO_ROOT / "migrations"


def database_url() -> str:
    """Database URL for the running application."""
    return os.environ.get("SECRET_SANTA_DB_URL", DEFAULT_DB_URL)


def create_db_engine(url: str, **engine_kwargs) -> Engine:
    """Create a SQLite-appropriate engine.

    - ``check_same_thread=False``: FastAPI may service a request on any worker
      thread; SQLAlchemy's pool still hands each session its own connection.
    - Foreign-key enforcement is OFF by default in SQLite, so it is switched on
      for every new connection.

    ``engine_kwargs`` are forwarded to ``create_engine`` (tests use this to
    pin an in-memory database to a StaticPool).
    """
    engine = create_engine(url, connect_args={"check_same_thread": False}, **engine_kwargs)

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    # expire_on_commit=False lets us return ORM-loaded data after the session
    # commits without triggering surprise lazy loads.
    return sessionmaker(bind=engine, expire_on_commit=False)


def upgrade_to_head(url: str) -> None:
    """Apply all pending Alembic migrations to the given database.

    Called from the app's startup lifespan so a fresh checkout gets a ready
    database with no manual steps; equivalent to ``alembic upgrade head``.
    """
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
