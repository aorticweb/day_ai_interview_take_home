"""Application error -> HTTP status translation, in one place.

Every ``SecretSantaError`` subclass maps to a status code below; anything not
listed (e.g. InvalidAssignments, DuplicateMembers — breaches of internal
invariants, not user mistakes) deliberately falls through to 500 so bugs stay
loud instead of masquerading as client errors.

The response body is always ``{"error": <class name>, "detail": <message>}``
(see ``schemas.ErrorResponse``).
"""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from secret_santa.db import errors as db_errors
from secret_santa.domain.assigner import errors as assigner_errors
from secret_santa.domain.errors import SecretSantaError

logger = logging.getLogger(__name__)

ERROR_STATUS: dict[type[SecretSantaError], int] = {
    # Missing resources.
    db_errors.GroupNotFound: 404,
    db_errors.PersonNotFound: 404,
    db_errors.AssignmentsNotFound: 404,
    db_errors.ExclusionGroupNotFound: 404,
    # Conflicts with current state.
    db_errors.MemberAlreadyActive: 409,
    db_errors.PersonAlreadyInExclusionGroup: 409,
    # Requests that can never succeed as stated.
    db_errors.DuplicateMemberName: 422,
    db_errors.InvalidExclusionGroup: 422,
    db_errors.GroupSizeLimitExceeded: 422,
    assigner_errors.InfeasibleAssignment: 422,
}


def register_error_handlers(app: FastAPI) -> None:
    """Install one handler for the whole SecretSantaError family.

    Starlette resolves handlers by exception MRO, so registering the base
    class catches every subclass; the specific status comes from ERROR_STATUS.
    """

    async def handle(request: Request, exc: SecretSantaError) -> JSONResponse:
        status = next((code for cls, code in ERROR_STATUS.items() if isinstance(exc, cls)), 500)
        if status == 500:
            # Unmapped = internal invariant breach; log loudly with traceback.
            logger.error("unhandled %s on %s %s", type(exc).__name__, request.method, request.url.path, exc_info=exc)
        else:
            logger.warning("%s %s -> %d %s: %s", request.method, request.url.path, status, type(exc).__name__, exc)
        return JSONResponse(status_code=status, content={"error": type(exc).__name__, "detail": str(exc)})

    app.add_exception_handler(SecretSantaError, handle)
