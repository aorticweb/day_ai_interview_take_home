"""SqlAlchemyStorage — the SQLite/SQLAlchemy implementation of the domain
Storage port.

Transaction policy: one instance wraps one Session (one per request). Every
mutating method is a single transaction — it commits on success and rolls back
on failure — so partial writes can never be observed. Read methods leave the
session untouched.

All errors surface as storage errors from ``db.errors``; SQLAlchemy
exceptions never escape this module.
"""

import logging
from collections import Counter

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from secret_santa.db import errors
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
    validate_assignment_pairs,
    validate_exclusion_member_ids,
    validate_group_size,
)
from secret_santa.db.sqlalchemy.tables import (
    AssignmentRow,
    ExclusionGroupRow,
    ExclusionMemberRow,
    PersonRow,
    SantaGroupRow,
)
from secret_santa.domain.models import Assignment, ExclusionGroup, GroupId, Person, SantaGroup, Year

logger = logging.getLogger(__name__)


class SqlAlchemyStorage:
    """Implements ``secret_santa.db.interfaces.Storage``."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # --- groups & members -------------------------------------------------

    def create_group(self, request: CreateGroupRequest) -> SantaGroup:
        _ensure_unique_names(request.member_names)
        validate_group_size(len(request.member_names))
        row = SantaGroupRow(name=request.name)
        row.members = [PersonRow(name=name) for name in request.member_names]
        self._session.add(row)
        self._commit()
        logger.debug("inserted group %s with %d persons", row.id, len(row.members))
        return _group_to_domain(row)

    def get_group(self, request: GetGroupRequest) -> SantaGroup:
        return _group_to_domain(self._group_row(request.group_id))

    def add_member(self, request: AddMemberRequest) -> Person:
        self._group_row(request.group_id, load_members=False)
        existing = self._session.scalar(
            select(PersonRow).where(PersonRow.group_id == request.group_id, PersonRow.name == request.name)
        )
        if existing is not None:
            if existing.active:
                raise errors.MemberAlreadyActive(f"'{request.name}' is already an active member")
            # Re-adding a removed member: reactivate the same person so their
            # assignment history stays attached to them.
            logger.debug("reactivating inactive member '%s' (%s)", existing.name, existing.id)
            existing.active = True
            self._commit()
            return _person_to_domain(existing)

        # New person: the roster (active + removed) must stay under the cap.
        # Reactivation above never comes through here, so it is exempt.
        roster_size = self._session.scalar(
            select(func.count()).select_from(PersonRow).where(PersonRow.group_id == request.group_id)
        )
        validate_group_size(roster_size + 1)

        row = PersonRow(group_id=request.group_id, name=request.name)
        self._session.add(row)
        try:
            self._commit()
        except IntegrityError as exc:
            # Concurrent add of the same name: the (group_id, name) unique
            # constraint is the race backstop.
            logger.warning("lost add-member race for '%s' in group %s", request.name, request.group_id)
            raise errors.MemberAlreadyActive(f"'{request.name}' is already an active member") from exc
        return _person_to_domain(row)

    def deactivate_member(self, request: DeactivateMemberRequest) -> None:
        self._group_row(request.group_id, load_members=False)
        row = self._session.scalar(
            select(PersonRow).where(PersonRow.group_id == request.group_id, PersonRow.id == request.person_id)
        )
        if row is None:
            raise errors.PersonNotFound(f"no person {request.person_id} in group {request.group_id}")
        row.active = False
        self._commit()

    def get_active_members(self, request: GetActiveMembersRequest) -> list[Person]:
        self._group_row(request.group_id, load_members=False)
        rows = self._session.scalars(
            select(PersonRow).where(PersonRow.group_id == request.group_id, PersonRow.active).order_by(PersonRow.name)
        )
        return [_person_to_domain(row) for row in rows]

    # --- assignments ------------------------------------------------------

    def get_assignments(self, request: GetAssignmentsRequest) -> list[Assignment]:
        self._group_row(request.group_id, load_members=False)
        rows = self._session.scalars(
            select(AssignmentRow)
            .where(AssignmentRow.group_id == request.group_id, AssignmentRow.year.in_(request.years))
            .order_by(AssignmentRow.year)
        )
        return [_assignment_to_domain(row) for row in rows]

    def upsert_assignments(self, request: UpsertAssignmentsRequest) -> list[Assignment]:
        validate_assignment_pairs(request.pairs)
        self._group_row(request.group_id, load_members=False)
        # Delete + insert in ONE transaction: the previous draw survives any
        # failure, and readers never observe a partially replaced year.
        deleted = self._session.execute(
            delete(AssignmentRow).where(AssignmentRow.group_id == request.group_id, AssignmentRow.year == request.year)
        )
        if deleted.rowcount:
            logger.debug(
                "replacing %d existing assignments for group %s, year %d",
                deleted.rowcount,
                request.group_id,
                request.year,
            )
        rows = [
            AssignmentRow(group_id=request.group_id, year=request.year, giver_id=giver, receiver_id=receiver)
            for giver, receiver in request.pairs.items()
        ]
        self._session.add_all(rows)
        self._commit()
        return [_assignment_to_domain(row) for row in rows]

    def delete_assignments(self, request: DeleteAssignmentsRequest) -> None:
        self._group_row(request.group_id, load_members=False)
        result = self._session.execute(
            delete(AssignmentRow).where(AssignmentRow.group_id == request.group_id, AssignmentRow.year == request.year)
        )
        if result.rowcount == 0:
            self._session.rollback()
            raise errors.AssignmentsNotFound(f"group {request.group_id} has no assignments for {request.year}")
        self._commit()

    def assignment_years(self, request: AssignmentYearsRequest) -> list[Year]:
        self._group_row(request.group_id, load_members=False)
        years = self._session.scalars(
            select(AssignmentRow.year)
            .where(AssignmentRow.group_id == request.group_id)
            .distinct()
            .order_by(AssignmentRow.year)
        )
        return list(years)

    # --- exclusion groups -------------------------------------------------

    def create_exclusion_group(self, request: CreateExclusionGroupRequest) -> ExclusionGroup:
        self._group_row(request.group_id, load_members=False)
        member_ids = validate_exclusion_member_ids(request.person_ids)
        known = set(
            self._session.scalars(
                select(PersonRow.id).where(PersonRow.group_id == request.group_id, PersonRow.id.in_(member_ids))
            )
        )
        missing = member_ids - known
        if missing:
            listed = ", ".join(sorted(str(person_id) for person_id in missing))
            raise errors.PersonNotFound(f"not members of group {request.group_id}: {listed}")

        row = ExclusionGroupRow(group_id=request.group_id, name=request.name)
        row.members = [ExclusionMemberRow(person_id=person_id) for person_id in sorted(member_ids, key=str)]
        self._session.add(row)
        self._commit()
        logger.debug("inserted exclusion group %s ('%s') with %d members", row.id, row.name, len(row.members))
        return _exclusion_to_domain(row)

    def get_exclusion_groups(self, request: GetExclusionGroupsRequest) -> list[ExclusionGroup]:
        self._group_row(request.group_id, load_members=False)
        rows = self._session.scalars(
            select(ExclusionGroupRow)
            .where(ExclusionGroupRow.group_id == request.group_id)
            .options(selectinload(ExclusionGroupRow.members))
            .order_by(ExclusionGroupRow.name)
        )
        return [_exclusion_to_domain(row) for row in rows]

    def get_exclusion_group(self, request: GetExclusionGroupRequest) -> ExclusionGroup:
        return _exclusion_to_domain(self._exclusion_row(request.group_id, request.exclusion_group_id))

    def add_exclusion_member(self, request: AddExclusionMemberRequest) -> ExclusionGroup:
        row = self._exclusion_row(request.group_id, request.exclusion_group_id)
        person = self._session.scalar(
            select(PersonRow).where(PersonRow.group_id == request.group_id, PersonRow.id == request.person_id)
        )
        if person is None:
            raise errors.PersonNotFound(f"no person {request.person_id} in group {request.group_id}")
        if any(member.person_id == request.person_id for member in row.members):
            raise errors.PersonAlreadyInExclusionGroup(
                f"person {request.person_id} is already in exclusion group '{row.name}'"
            )
        self._session.add(ExclusionMemberRow(exclusion_group_id=row.id, person_id=request.person_id))
        try:
            self._commit()
        except IntegrityError as exc:
            # Concurrent add of the same person: the unique constraint is the
            # race backstop.
            logger.warning("lost add-exclusion-member race for %s in %s", request.person_id, row.id)
            raise errors.PersonAlreadyInExclusionGroup(
                f"person {request.person_id} is already in exclusion group '{row.name}'"
            ) from exc
        self._session.refresh(row)
        return _exclusion_to_domain(row)

    def remove_exclusion_member(self, request: RemoveExclusionMemberRequest) -> ExclusionGroup:
        row = self._exclusion_row(request.group_id, request.exclusion_group_id)
        membership = next((member for member in row.members if member.person_id == request.person_id), None)
        if membership is None:
            raise errors.PersonNotFound(f"person {request.person_id} is not in exclusion group '{row.name}'")
        if len(row.members) <= 2:
            # The >=2 invariant from creation holds for the group's whole life.
            raise errors.InvalidExclusionGroup(
                f"removing person {request.person_id} would leave exclusion group '{row.name}' "
                "with fewer than 2 members"
            )
        self._session.delete(membership)
        self._commit()
        self._session.refresh(row)
        return _exclusion_to_domain(row)

    # --- internals --------------------------------------------------------

    def _group_row(self, group_id: GroupId, load_members: bool = True) -> SantaGroupRow:
        query = select(SantaGroupRow).where(SantaGroupRow.id == group_id)
        if load_members:
            query = query.options(selectinload(SantaGroupRow.members))
        row = self._session.scalar(query)
        if row is None:
            raise errors.GroupNotFound(f"no group with id {group_id}")
        return row

    def _exclusion_row(self, group_id: GroupId, exclusion_group_id) -> ExclusionGroupRow:
        self._group_row(group_id, load_members=False)
        row = self._session.scalar(
            select(ExclusionGroupRow)
            .where(ExclusionGroupRow.group_id == group_id, ExclusionGroupRow.id == exclusion_group_id)
            .options(selectinload(ExclusionGroupRow.members))
        )
        if row is None:
            raise errors.ExclusionGroupNotFound(f"no exclusion group {exclusion_group_id} in group {group_id}")
        return row

    def _commit(self) -> None:
        try:
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise


def _ensure_unique_names(names: tuple[str, ...]) -> None:
    duplicates = [name for name, count in Counter(names).items() if count > 1]
    if duplicates:
        raise errors.DuplicateMemberName(f"duplicate member names: {', '.join(sorted(duplicates))}")


# --- row -> domain mapping ----------------------------------------------------


def _person_to_domain(row: PersonRow) -> Person:
    return Person(id=row.id, name=row.name, active=row.active)


def _group_to_domain(row: SantaGroupRow) -> SantaGroup:
    members = tuple(_person_to_domain(person) for person in sorted(row.members, key=lambda p: p.name))
    return SantaGroup(id=row.id, name=row.name, members=members)


def _exclusion_to_domain(row: ExclusionGroupRow) -> ExclusionGroup:
    return ExclusionGroup(id=row.id, name=row.name, member_ids=frozenset(member.person_id for member in row.members))


def _assignment_to_domain(row: AssignmentRow) -> Assignment:
    return Assignment(group_id=row.group_id, year=row.year, giver_id=row.giver_id, receiver_id=row.receiver_id)
