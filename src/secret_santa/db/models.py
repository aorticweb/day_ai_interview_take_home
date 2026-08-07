"""Request payloads for the Storage interface.

Every Storage method takes exactly one of these frozen dataclasses instead of
bare arguments: adding a field to a request never changes a method signature,
so implementations, fakes, and call sites stay source-compatible as the
contract grows.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from uuid import UUID

from secret_santa.db.errors import GroupSizeLimitExceeded, InvalidAssignments, InvalidExclusionGroup
from secret_santa.domain.models import GroupId, PersonId, Year

# Hard cap on members per group (active + removed): a safety valve against
# unbounded growth, enforced at group creation and when adding members.
MAX_GROUP_SIZE = 10_000


@dataclass(frozen=True, slots=True)
class CreateGroupRequest:
    name: str
    member_names: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class GetGroupRequest:
    group_id: GroupId


@dataclass(frozen=True, slots=True)
class AddMemberRequest:
    group_id: GroupId
    name: str


@dataclass(frozen=True, slots=True)
class DeactivateMemberRequest:
    group_id: GroupId
    person_id: PersonId


@dataclass(frozen=True, slots=True)
class GetActiveMembersRequest:
    group_id: GroupId


@dataclass(frozen=True, slots=True)
class GetAssignmentsRequest:
    group_id: GroupId
    years: tuple[Year, ...]


@dataclass(frozen=True, slots=True)
class UpsertAssignmentsRequest:
    group_id: GroupId
    year: Year
    pairs: Mapping[PersonId, PersonId] = field(default_factory=dict)  # giver -> receiver


@dataclass(frozen=True, slots=True)
class DeleteAssignmentsRequest:
    group_id: GroupId
    year: Year


@dataclass(frozen=True, slots=True)
class AssignmentYearsRequest:
    group_id: GroupId


@dataclass(frozen=True, slots=True)
class CreateExclusionGroupRequest:
    group_id: GroupId
    name: str
    person_ids: tuple[PersonId, ...] = ()


@dataclass(frozen=True, slots=True)
class GetExclusionGroupsRequest:
    group_id: GroupId


@dataclass(frozen=True, slots=True)
class GetExclusionGroupRequest:
    group_id: GroupId
    exclusion_group_id: UUID


@dataclass(frozen=True, slots=True)
class AddExclusionMemberRequest:
    group_id: GroupId
    exclusion_group_id: UUID
    person_id: PersonId


@dataclass(frozen=True, slots=True)
class RemoveExclusionMemberRequest:
    group_id: GroupId
    exclusion_group_id: UUID
    person_id: PersonId


# --- validation helpers ------------------------------------------------------
# Standalone functions (not request-model methods) so they are unit-testable
# in isolation; every Storage implementation calls them at the top of the
# corresponding method.


def validate_assignment_pairs(pairs: Mapping[PersonId, PersonId]) -> None:
    """Reject structurally invalid draws.

    Unique givers come free (mapping keys); what needs checking is
    self-assignment and a receiver drawn by more than one giver.

    Raises InvalidAssignments.
    """
    self_assigned = sorted(str(giver) for giver, receiver in pairs.items() if giver == receiver)
    if self_assigned:
        raise InvalidAssignments(f"a person cannot be their own Secret Santa: {', '.join(self_assigned)}")
    repeated = sorted(str(r) for r, count in Counter(pairs.values()).items() if count > 1)
    if repeated:
        raise InvalidAssignments(f"receivers drawn by more than one giver: {', '.join(repeated)}")


def validate_group_size(member_count: int) -> None:
    """Raises GroupSizeLimitExceeded when a group would exceed MAX_GROUP_SIZE
    members (removed members count too: they remain on the roster)."""
    if member_count > MAX_GROUP_SIZE:
        raise GroupSizeLimitExceeded(f"a group cannot exceed {MAX_GROUP_SIZE} members (would have {member_count})")


def validate_exclusion_member_ids(person_ids: Sequence[PersonId]) -> frozenset[PersonId]:
    """Dedupe an exclusion group's member list and require at least 2 distinct
    people (fewer cannot exclude anyone from anything).

    Returns the distinct ids; raises InvalidExclusionGroup.
    """
    distinct = frozenset(person_ids)
    if len(distinct) < 2:
        raise InvalidExclusionGroup("an exclusion group needs at least 2 distinct members")
    return distinct
