"""In-memory test doubles for the two ports.

Because the ports are Protocols (structural typing), these classes satisfy
them without importing or subclassing anything. InMemoryStorage honors the
same contract as SqlAlchemyStorage — same errors, same semantics — so service
tests run against it with no database.
"""

import random
from collections.abc import Mapping, Sequence, Set
from uuid import uuid4

from secret_santa.db import errors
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
    validate_assignment_pairs,
    validate_group_size,
)
from secret_santa.domain.assigner.errors import InfeasibleAssignment
from secret_santa.domain.models import Assignment, GroupId, Person, PersonId, SantaGroup, Year


class InMemoryStorage:
    """Implements ``secret_santa.db.interfaces.Storage`` on plain dicts."""

    def __init__(self) -> None:
        self._group_names: dict[GroupId, str] = {}
        self._members: dict[GroupId, dict[PersonId, Person]] = {}
        self._assignments: dict[tuple[GroupId, Year], dict[PersonId, PersonId]] = {}

    # --- groups & members -------------------------------------------------

    def create_group(self, request: CreateGroupRequest) -> SantaGroup:
        if len(set(request.member_names)) != len(request.member_names):
            raise errors.DuplicateMemberName(f"duplicate member names in {request.member_names}")
        validate_group_size(len(request.member_names))
        group_id = uuid4()
        self._group_names[group_id] = request.name
        self._members[group_id] = {}
        for name in request.member_names:
            person = Person(id=uuid4(), name=name, active=True)
            self._members[group_id][person.id] = person
        return self.get_group(GetGroupRequest(group_id=group_id))

    def get_group(self, request: GetGroupRequest) -> SantaGroup:
        self._require_group(request.group_id)
        members = tuple(sorted(self._members[request.group_id].values(), key=lambda person: person.name))
        return SantaGroup(id=request.group_id, name=self._group_names[request.group_id], members=members)

    def add_member(self, request: AddMemberRequest) -> Person:
        self._require_group(request.group_id)
        members = self._members[request.group_id]
        existing = next((person for person in members.values() if person.name == request.name), None)
        if existing is not None:
            if existing.active:
                raise errors.MemberAlreadyActive(f"'{request.name}' is already an active member")
            revived = Person(id=existing.id, name=existing.name, active=True)
            members[existing.id] = revived
            return revived
        validate_group_size(len(members) + 1)
        person = Person(id=uuid4(), name=request.name, active=True)
        members[person.id] = person
        return person

    def deactivate_member(self, request: DeactivateMemberRequest) -> None:
        self._require_group(request.group_id)
        members = self._members[request.group_id]
        if request.person_id not in members:
            raise errors.PersonNotFound(f"no person {request.person_id} in group {request.group_id}")
        person = members[request.person_id]
        members[person.id] = Person(id=person.id, name=person.name, active=False)

    def get_active_members(self, request: GetActiveMembersRequest) -> list[Person]:
        self._require_group(request.group_id)
        active = [person for person in self._members[request.group_id].values() if person.active]
        return sorted(active, key=lambda person: person.name)

    # --- assignments ------------------------------------------------------

    def get_assignments(self, request: GetAssignmentsRequest) -> list[Assignment]:
        self._require_group(request.group_id)
        return [
            Assignment(group_id=request.group_id, year=year, giver_id=giver, receiver_id=receiver)
            for year in sorted(request.years)
            for giver, receiver in self._assignments.get((request.group_id, year), {}).items()
        ]

    def upsert_assignments(self, request: UpsertAssignmentsRequest) -> list[Assignment]:
        validate_assignment_pairs(request.pairs)
        self._require_group(request.group_id)
        self._assignments[(request.group_id, request.year)] = dict(request.pairs)
        return self.get_assignments(GetAssignmentsRequest(group_id=request.group_id, years=(request.year,)))

    def delete_assignments(self, request: DeleteAssignmentsRequest) -> None:
        self._require_group(request.group_id)
        if (request.group_id, request.year) not in self._assignments:
            raise errors.AssignmentsNotFound(f"group {request.group_id} has no assignments for {request.year}")
        del self._assignments[(request.group_id, request.year)]

    def assignment_years(self, request: AssignmentYearsRequest) -> list[Year]:
        self._require_group(request.group_id)
        return sorted(year for group_id, year in self._assignments if group_id == request.group_id)

    # --- internals --------------------------------------------------------

    def _require_group(self, group_id: GroupId) -> None:
        if group_id not in self._group_names:
            raise errors.GroupNotFound(f"no group with id {group_id}")


class RecordingAssigner:
    """Implements the Assigner port with a deterministic rotation and records
    every call, so service tests can assert exactly what was requested."""

    def __init__(self) -> None:
        self.calls: list[tuple[list[PersonId], dict[PersonId, set[PersonId]]]] = []

    def assign(
        self,
        member_ids: Sequence[PersonId],
        forbidden: Mapping[PersonId, Set[PersonId]],
        rng: random.Random,
    ) -> dict[PersonId, PersonId]:
        self.calls.append((list(member_ids), {giver: set(receivers) for giver, receivers in forbidden.items()}))
        ordered = sorted(member_ids, key=str)
        if len(ordered) < 2:  # honor the port contract
            raise InfeasibleAssignment("a draw needs at least 2 members")
        return {giver: ordered[(index + 1) % len(ordered)] for index, giver in enumerate(ordered)}
