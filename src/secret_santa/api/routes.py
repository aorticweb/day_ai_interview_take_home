"""API routes.

Thin layer: validate/deserialize with the schemas, delegate to the service,
serialize the result. All application errors are translated to HTTP statuses
by the handlers in ``error_handlers`` — routes never catch domain errors.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from secret_santa.api.dependencies import get_service
from secret_santa.api.schemas import (
    AddMemberBody,
    AssignmentsResponse,
    CreateGroupBody,
    DrawBody,
    ErrorResponse,
    GroupResponse,
    PersonResponse,
)
from secret_santa.services.secret_santa import SecretSantaService

Service = Annotated[SecretSantaService, Depends(get_service)]

# Reusable OpenAPI error documentation, keyed by status code.
NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "Unknown resource"}}
CONFLICT = {status.HTTP_409_CONFLICT: {"model": ErrorResponse, "description": "Conflicts with current state"}}
UNPROCESSABLE = {
    status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse, "description": "Request can never succeed as stated"}
}

router = APIRouter()


@router.get("/health", tags=["meta"], summary="Liveness probe")
def health() -> dict[str, str]:
    return {"status": "ok"}


groups = APIRouter(prefix="/groups", tags=["groups"])


@groups.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=GroupResponse,
    summary="Create a Secret Santa group",
    responses=UNPROCESSABLE,
)
def create_group(body: CreateGroupBody, service: Service) -> GroupResponse:
    """Create a group with its initial members. Member names must be unique
    within the group; members can also be added or removed later."""
    group = service.create_group(name=body.name, member_names=body.member_names)
    return GroupResponse.build(group, assignment_years=[])


@groups.get(
    "/{group_id}",
    response_model=GroupResponse,
    summary="Get a group and its draw history",
    responses=NOT_FOUND,
)
def get_group(group_id: UUID, service: Service) -> GroupResponse:
    """All members (active and removed) plus the years a draw was performed."""
    group = service.get_group(group_id)
    return GroupResponse.build(group, assignment_years=service.get_assignment_years(group_id))


@groups.post(
    "/{group_id}/members",
    status_code=status.HTTP_201_CREATED,
    response_model=PersonResponse,
    summary="Add a member",
    responses=NOT_FOUND | CONFLICT,
)
def add_member(group_id: UUID, body: AddMemberBody, service: Service) -> PersonResponse:
    """Add a member by name. If a previously removed member had this name,
    that person is reactivated (same id, history intact); if the name is
    already active, 409."""
    return PersonResponse.model_validate(service.add_member(group_id, body.name))


@groups.delete(
    "/{group_id}/members/{person_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a member",
    responses=NOT_FOUND,
)
def remove_member(group_id: UUID, person_id: UUID, service: Service) -> None:
    """Soft delete: the member is excluded from future draws but kept on
    record so past assignments remain meaningful."""
    service.remove_member(group_id, person_id)


@groups.post(
    "/{group_id}/assignments",
    response_model=AssignmentsResponse,
    summary="Run the draw for a year",
    responses=NOT_FOUND | UNPROCESSABLE,
)
def draw(group_id: UUID, service: Service, body: DrawBody | None = None) -> AssignmentsResponse:
    """Draw a Secret Santa for every active member (each gives once and
    receives once, never to themselves). Re-running replaces the year's
    previous draw atomically; if the constraints make a draw impossible the
    previous draw is kept and 422 explains what blocked it."""
    year = body.year if body is not None else None
    return AssignmentsResponse.build(service.draw(group_id, year))


@groups.get(
    "/{group_id}/assignments/{year}",
    response_model=AssignmentsResponse,
    summary="View a year's draw",
    responses=NOT_FOUND,
)
def get_assignments(group_id: UUID, year: int, service: Service) -> AssignmentsResponse:
    return AssignmentsResponse.build(service.get_assignments(group_id, year))


@groups.delete(
    "/{group_id}/assignments/{year}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a year's draw",
    responses=NOT_FOUND,
)
def delete_assignments(group_id: UUID, year: int, service: Service) -> None:
    service.delete_assignments(group_id, year)


router.include_router(groups)
