"""Composition root.

The only module that knows which concrete implementations exist: it builds the
engine/session factory, wires SqlAlchemyStorage + BacktrackingAssigner into
SecretSantaService (exposed to routes via ``app.state.service_provider``), and
assembles the FastAPI app.
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, Iterator

from fastapi import FastAPI

from secret_santa.api.error_handlers import register_error_handlers
from secret_santa.api.routes import router
from secret_santa.db.sqlalchemy.database import (
    create_db_engine,
    create_session_factory,
    database_url,
    upgrade_to_head,
)
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.assigner.backtracking import BacktrackingAssigner
from secret_santa.logging_config import configure_logging
from secret_santa.services.secret_santa import SecretSantaService

logger = logging.getLogger(__name__)

DESCRIPTION = """\
Family Secret Santa gift exchange.

Create a group, manage its members over the years, and run a yearly draw where
every active member is Secret Santa for exactly one other member (never
themselves). Re-running a year's draw replaces it atomically.
"""


def create_app(db_url: str | None = None) -> FastAPI:
    """Build the application.

    ``db_url`` overrides the environment-derived database URL — used by tests
    to point the app at a temporary database.
    """
    configure_logging()
    url = db_url or database_url()
    engine = create_db_engine(url)
    session_factory = create_session_factory(engine)

    def service_provider() -> Iterator[SecretSantaService]:
        """One session-backed service per request (see api.dependencies)."""
        with session_factory() as session:
            yield SecretSantaService(storage=SqlAlchemyStorage(session), assigner=BacktrackingAssigner())

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        # Migrate on startup so a fresh checkout needs no manual DB steps.
        logger.info("applying database migrations to %s", url)
        upgrade_to_head(url)
        logger.info("startup complete, serving on database %s", url)
        yield
        engine.dispose()
        logger.info("shutdown complete")

    app = FastAPI(
        title="Secret Santa",
        version="1.0.0",
        description=DESCRIPTION,
        lifespan=lifespan,
        # Use the route function's name as the OpenAPI operationId so
        # generated clients get clean function names (create_group, draw, ...).
        generate_unique_id_function=lambda route: route.name,
    )
    app.state.service_provider = service_provider
    register_error_handlers(app)
    app.include_router(router)
    return app


app = create_app()
