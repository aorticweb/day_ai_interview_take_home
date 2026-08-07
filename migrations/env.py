"""Alembic migration environment.

Wired to the ORM metadata in ``secret_santa.db.sqlalchemy.tables`` so that
``alembic revision --autogenerate`` diffs migrations against the models.
"""

import os

from alembic import context
from sqlalchemy import engine_from_config, pool

from secret_santa.db.sqlalchemy.tables import Base

config = context.config

# Allow the environment variable to override the URL from alembic.ini, so CLI
# runs and the application target the same database.
_env_url = os.environ.get("SECRET_SANTA_DB_URL")
if _env_url:
    config.set_main_option("sqlalchemy.url", _env_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Emit SQL to stdout instead of executing it (``alembic upgrade --sql``)."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        # SQLite cannot ALTER most things in place; batch mode recreates
        # tables safely instead.
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against a live database connection."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
