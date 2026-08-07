"""The Storage port: the persistence interface the service layer depends on.

Defined as a ``typing.Protocol`` (structural typing) — implementations such as
``db.sqlalchemy.storage.SqlAlchemyStorage`` and test fakes satisfy it without
importing or subclassing anything from here. Each method takes a single frozen
request dataclass from ``db.models``.

Implementations raise the storage errors (``db.errors``) documented per method (never
driver-level exceptions) and speak exclusively in domain models.
"""

from typing import Protocol

from secret_santa.db.models import (
    AddExclusionMemberRequest,
    AddMemberRequest,
    AssignmentYearsRequest,
    CreateExclusionGroupRequest,
    CreateGroupRequest,
    DeactivateMemberRequest,
    DeleteAssignmentsRequest,
    GetActiveMembersRequest,
    GetAssignmentsRequest,
    GetExclusionGroupRequest,
    GetExclusionGroupsRequest,
    GetGroupRequest,
    RemoveExclusionMemberRequest,
    UpsertAssignmentsRequest,
)
from secret_santa.domain.models import Assignment, ExclusionGroup, Person, SantaGroup, Year


class Storage(Protocol):
    """All persistence behind the service layer."""

    # --- groups & members -------------------------------------------------

    def create_group(self, request: CreateGroupRequest) -> SantaGroup:
        """Create a group with initial members.

        Raises DuplicateMemberName if the initial names are not unique;
        GroupSizeLimitExceeded beyond ``db.models.MAX_GROUP_SIZE`` members
        (checked via ``db.models.validate_group_size``).
        """
        ...

    def get_group(self, request: GetGroupRequest) -> SantaGroup:
        """Return the group including ALL members (active and inactive).

        Raises GroupNotFound.
        """
        ...

    def add_member(self, request: AddMemberRequest) -> Person:
        """Add a member by name. If the name exists but is inactive, that
        person is reactivated (same id).

        Raises GroupNotFound; MemberAlreadyActive if the name is already
        active in the group; GroupSizeLimitExceeded if the roster (active +
        removed members) is already at ``db.models.MAX_GROUP_SIZE``
        (reactivating a removed member never grows the roster, so it is
        always allowed).
        """
        ...

    def deactivate_member(self, request: DeactivateMemberRequest) -> None:
        """Soft-delete a member (``active = False``); history is untouched.

        Raises GroupNotFound; PersonNotFound.
        """
        ...

    def get_active_members(self, request: GetActiveMembersRequest) -> list[Person]:
        """Members eligible for a draw. Raises GroupNotFound."""
        ...

    # --- assignments ------------------------------------------------------

    def get_assignments(self, request: GetAssignmentsRequest) -> list[Assignment]:
        """All assignments for the requested years (missing years contribute
        nothing). Raises GroupNotFound.
        """
        ...

    def upsert_assignments(self, request: UpsertAssignmentsRequest) -> list[Assignment]:
        """Atomically replace the year's assignments with ``request.pairs``
        (giver -> receiver): in one transaction, delete any existing rows for
        the year and insert the new ones. On any failure the previous draw
        must survive. Raises GroupNotFound.

        Implementations must reject structurally invalid draws (someone as
        their own Secret Santa, or a receiver drawn by more than one giver)
        by calling ``db.models.validate_assignment_pairs`` before writing;
        it raises InvalidAssignments.
        """
        ...

    def delete_assignments(self, request: DeleteAssignmentsRequest) -> None:
        """Delete the year's assignments.

        Raises GroupNotFound; AssignmentsNotFound if the year has none.
        """
        ...

    def assignment_years(self, request: AssignmentYearsRequest) -> list[Year]:
        """Years that have assignments, ascending. Raises GroupNotFound."""
        ...

    # --- exclusion groups (part 3) ----------------------------------------

    def create_exclusion_group(self, request: CreateExclusionGroupRequest) -> ExclusionGroup:
        """Create an exclusion group (people who must not draw each other).
        Implementations must dedupe/validate the ids with
        ``db.models.validate_exclusion_member_ids``. Members may be inactive
        (a removed member is still family when they return).

        Raises GroupNotFound; InvalidExclusionGroup; PersonNotFound if any id
        is not a member of the group.
        """
        ...

    def get_exclusion_groups(self, request: GetExclusionGroupsRequest) -> list[ExclusionGroup]:
        """The group's exclusion groups, ordered by name. Raises GroupNotFound."""
        ...

    def get_exclusion_group(self, request: GetExclusionGroupRequest) -> ExclusionGroup:
        """One exclusion group by id. Raises GroupNotFound; ExclusionGroupNotFound."""
        ...

    def add_exclusion_member(self, request: AddExclusionMemberRequest) -> ExclusionGroup:
        """Add a person to an existing exclusion group; returns the updated
        exclusion group.

        Raises GroupNotFound; ExclusionGroupNotFound; PersonNotFound if the
        person is not a member of the santa group;
        PersonAlreadyInExclusionGroup.
        """
        ...

    def remove_exclusion_member(self, request: RemoveExclusionMemberRequest) -> ExclusionGroup:
        """Remove a person from an exclusion group; returns the updated
        exclusion group.

        Raises GroupNotFound; ExclusionGroupNotFound; PersonNotFound if the
        person is not in the exclusion group; InvalidExclusionGroup if the
        removal would leave fewer than 2 members (the invariant from
        creation holds for the group's whole life).
        """
        ...
