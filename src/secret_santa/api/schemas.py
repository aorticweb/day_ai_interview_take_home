"""Pydantic request/response models for the HTTP API.

These are the wire format only — routes translate between them and the domain
models; nothing below the API layer ever sees them.
"""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from secret_santa.domain.models import Assignment, ExclusionGroup, SantaGroup, Year

# --- request bodies -----------------------------------------------------------


class CreateGroupBody(BaseModel):
    name: str = Field(min_length=1, description="Display name of the group", examples=["Smith family"])
    member_names: list[str] = Field(
        default_factory=list,
        description="Initial members; names must be unique within the group. More can be added later.",
        examples=[["Alice", "Bob", "Carol"]],
    )


class AddMemberBody(BaseModel):
    name: str = Field(
        min_length=1,
        description="Member name, unique within the group. Re-adding a previously removed name reactivates that person.",
        examples=["Dave"],
    )


class DrawBody(BaseModel):
    year: Year | None = Field(
        default=None,
        description="Exchange year to draw for; defaults to the current year. "
        "An existing draw for the year is replaced.",
        examples=[2026],
    )


class AddExclusionMemberBody(BaseModel):
    person_id: UUID = Field(description="Id of a group member to add to the exclusion group")


class CreateExclusionGroupBody(BaseModel):
    name: str = Field(min_length=1, description="Family name, for display", examples=["The Smiths"])
    person_ids: list[UUID] = Field(
        description="Group members who must never draw each other (both directions); at least 2 distinct ids.",
    )


# --- responses ----------------------------------------------------------------


class PersonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    active: bool = Field(description="False for removed members (kept for history, excluded from new draws)")


class ExclusionGroupResponse(BaseModel):
    id: UUID
    name: str
    person_ids: list[UUID]

    @classmethod
    def build(cls, exclusion: ExclusionGroup) -> "ExclusionGroupResponse":
        return cls(id=exclusion.id, name=exclusion.name, person_ids=sorted(exclusion.member_ids, key=str))


class GroupResponse(BaseModel):
    id: UUID
    name: str
    members: list[PersonResponse] = Field(description="All members, including removed (inactive) ones")
    assignment_years: list[Year] = Field(description="Years in which a draw was performed, ascending")
    exclusion_group_count: int = Field(description="Number of exclusion groups; list them via /exclusions")

    @classmethod
    def build(cls, group: SantaGroup, assignment_years: list[Year], exclusion_group_count: int) -> "GroupResponse":
        return cls(
            id=group.id,
            name=group.name,
            members=[PersonResponse.model_validate(member) for member in group.members],
            assignment_years=assignment_years,
            exclusion_group_count=exclusion_group_count,
        )


class AssignmentPair(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    giver_id: UUID
    receiver_id: UUID


class AssignmentsResponse(BaseModel):
    group_id: UUID
    year: Year
    pairs: list[AssignmentPair] = Field(description="Who gets a gift for whom; every member appears exactly once")

    @classmethod
    def build(cls, assignments: list[Assignment]) -> "AssignmentsResponse":
        first = assignments[0]
        return cls(
            group_id=first.group_id,
            year=first.year,
            pairs=[AssignmentPair.model_validate(assignment) for assignment in assignments],
        )


class ErrorResponse(BaseModel):
    """Shape of every application error (see api.error_handlers)."""

    error: str = Field(description="Error class name, e.g. GroupNotFound", examples=["GroupNotFound"])
    detail: str = Field(description="Human-readable explanation", examples=["no group with id 1b9d6bcd-..."])
