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
    AddMemberRequest,
    AssignmentYearsRequest,
    CreateGroupRequest,
    DeactivateMemberRequest,
    DeleteAssignmentsRequest,
    GetActiveMembersRequest,
    GetAssignmentsRequest,
    GetGroupRequest,
    UpsertAssignmentsRequest,
)
from secret_santa.domain.models import Assignment, Person, SantaGroup, Year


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
