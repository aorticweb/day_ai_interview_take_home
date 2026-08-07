"""SecretSantaService — the application's use cases.

Pure orchestration: builds storage requests, computes the ``forbidden`` map
for the assigner (part 1: nothing beyond the assigner's own self-ban; parts 2
and 3 will add history and family exclusions here), and never contains
persistence or search logic itself.

Constructed with its collaborators (dependency injection): a Storage and an
Assigner implementation, plus an rng and a current-year provider so tests
control randomness and the clock.
"""

import logging
import random
from collections.abc import Callable, Sequence
from datetime import datetime, timezone

from secret_santa.db.errors import AssignmentsNotFound
from secret_santa.db.interfaces import Storage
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
from secret_santa.domain.assigner.interface import Assigner
from secret_santa.domain.models import Assignment, GroupId, Person, PersonId, SantaGroup, Year

logger = logging.getLogger(__name__)


def _utc_year() -> Year:
    return datetime.now(timezone.utc).year


class SecretSantaService:
    def __init__(
        self,
        storage: Storage,
        assigner: Assigner,
        rng: random.Random | None = None,
        current_year: Callable[[], Year] = _utc_year,
    ) -> None:
        self._storage = storage
        self._assigner = assigner
        self._rng = rng if rng is not None else random.Random()
        self._current_year = current_year

    # --- groups & members -------------------------------------------------

    def create_group(self, name: str, member_names: Sequence[str]) -> SantaGroup:
        """Create a group with its initial members (may be empty — the "enough
        members" rule is enforced at draw time, not here).

        Raises DuplicateMemberName.
        """
        group = self._storage.create_group(CreateGroupRequest(name=name, member_names=tuple(member_names)))
        logger.info("created group '%s' (%s) with %d members", group.name, group.id, len(group.members))
        return group

    def get_group(self, group_id: GroupId) -> SantaGroup:
        """Group with all members, active and inactive. Raises GroupNotFound."""
        return self._storage.get_group(GetGroupRequest(group_id=group_id))

    def get_assignment_years(self, group_id: GroupId) -> list[Year]:
        """Years in which a draw was performed. Raises GroupNotFound."""
        return self._storage.assignment_years(AssignmentYearsRequest(group_id=group_id))

    def add_member(self, group_id: GroupId, name: str) -> Person:
        """Add a member by name; a previously removed member with that name is
        reactivated with their history intact.

        Raises GroupNotFound; MemberAlreadyActive.
        """
        person = self._storage.add_member(AddMemberRequest(group_id=group_id, name=name))
        logger.info("added member '%s' (%s) to group %s", person.name, person.id, group_id)
        return person

    def remove_member(self, group_id: GroupId, person_id: PersonId) -> None:
        """Soft-delete a member: excluded from future draws, history kept.

        Raises GroupNotFound; PersonNotFound.
        """
        self._storage.deactivate_member(DeactivateMemberRequest(group_id=group_id, person_id=person_id))
        logger.info("removed member %s from group %s", person_id, group_id)

    # --- draws ------------------------------------------------------------

    def draw(self, group_id: GroupId, year: Year | None = None) -> list[Assignment]:
        """Run the Secret Santa draw for ``year`` (default: current year) over
        the group's active members, atomically replacing any existing draw for
        that year.

        The assigner runs BEFORE anything is written, so on infeasibility the
        previous draw for the year survives untouched.

        Raises GroupNotFound; InfeasibleAssignment.
        """
        target_year = year if year is not None else self._current_year()
        if year is None:
            logger.debug("no year given for group %s, defaulting to %d", group_id, target_year)
        members = self._storage.get_active_members(GetActiveMembersRequest(group_id=group_id))
        logger.info("running draw for group %s, year %d, %d active members", group_id, target_year, len(members))

        pairs = self._assigner.assign([member.id for member in members], {}, self._rng)
        assignments = self._storage.upsert_assignments(
            UpsertAssignmentsRequest(group_id=group_id, year=target_year, pairs=pairs)
        )
        logger.info("draw stored for group %s, year %d (%d assignments)", group_id, target_year, len(assignments))
        return assignments

    def get_assignments(self, group_id: GroupId, year: Year) -> list[Assignment]:
        """The year's draw. Raises GroupNotFound; AssignmentsNotFound."""
        assignments = self._storage.get_assignments(GetAssignmentsRequest(group_id=group_id, years=(year,)))
        if not assignments:
            raise AssignmentsNotFound(f"group {group_id} has no assignments for {year}")
        return assignments

    def delete_assignments(self, group_id: GroupId, year: Year) -> None:
        """Delete the year's draw. Raises GroupNotFound; AssignmentsNotFound."""
        self._storage.delete_assignments(DeleteAssignmentsRequest(group_id=group_id, year=year))
        logger.info("deleted assignments of group %s for year %d", group_id, year)
