"""Composition root.

The only module that knows which concrete implementations exist: it builds the
engine/session factory, wires SqlAlchemyStorage + BacktrackingAssigner into
SecretSantaService (exposed to routes via ``app.state.service_provider``), and
assembles the FastAPI app.
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, Iterator

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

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

    # The composition root is the only module that knows the storage backend,
    # so it also owns the mapping of that backend's outage signal:
    # OperationalError means the database itself is unreachable or unusable
    # (not a bug in a request), so answer 503 Service Unavailable rather than
    # 500. The detail stays generic; the real driver error goes to the log.
    async def handle_db_unavailable(request: Request, exc: OperationalError) -> JSONResponse:
        logger.error("database unavailable on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"error": "DatabaseUnavailable", "detail": "the database is temporarily unavailable"},
        )

    app.add_exception_handler(OperationalError, handle_db_unavailable)
    app.include_router(router)
    return app


app = create_app()
