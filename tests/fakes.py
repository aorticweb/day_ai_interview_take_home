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
from secret_santa.domain.assigner.errors import InfeasibleAssignment
from secret_santa.domain.models import Assignment, ExclusionGroup, GroupId, Person, PersonId, SantaGroup, Year


class InMemoryStorage:
    """Implements ``secret_santa.db.interfaces.Storage`` on plain dicts."""

    def __init__(self) -> None:
        self._group_names: dict[GroupId, str] = {}
        self._members: dict[GroupId, dict[PersonId, Person]] = {}
        self._assignments: dict[tuple[GroupId, Year], dict[PersonId, PersonId]] = {}
        self._exclusions: dict[GroupId, dict] = {}  # group -> {exclusion id -> ExclusionGroup}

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

    # --- exclusion groups -------------------------------------------------

    def create_exclusion_group(self, request: CreateExclusionGroupRequest) -> ExclusionGroup:
        self._require_group(request.group_id)
        member_ids = validate_exclusion_member_ids(request.person_ids)
        missing = member_ids - set(self._members[request.group_id])
        if missing:
            raise errors.PersonNotFound(f"not members of group {request.group_id}: {sorted(map(str, missing))}")
        exclusion = ExclusionGroup(id=uuid4(), name=request.name, member_ids=member_ids)
        self._exclusions.setdefault(request.group_id, {})[exclusion.id] = exclusion
        return exclusion

    def get_exclusion_groups(self, request: GetExclusionGroupsRequest) -> list[ExclusionGroup]:
        self._require_group(request.group_id)
        return sorted(self._exclusions.get(request.group_id, {}).values(), key=lambda exclusion: exclusion.name)

    def get_exclusion_group(self, request: GetExclusionGroupRequest) -> ExclusionGroup:
        return self._require_exclusion(request.group_id, request.exclusion_group_id)

    def add_exclusion_member(self, request: AddExclusionMemberRequest) -> ExclusionGroup:
        exclusion = self._require_exclusion(request.group_id, request.exclusion_group_id)
        if request.person_id not in self._members[request.group_id]:
            raise errors.PersonNotFound(f"no person {request.person_id} in group {request.group_id}")
        if request.person_id in exclusion.member_ids:
            raise errors.PersonAlreadyInExclusionGroup(f"person {request.person_id} is already in '{exclusion.name}'")
        updated = ExclusionGroup(
            id=exclusion.id, name=exclusion.name, member_ids=exclusion.member_ids | {request.person_id}
        )
        self._exclusions[request.group_id][exclusion.id] = updated
        return updated

    def remove_exclusion_member(self, request: RemoveExclusionMemberRequest) -> ExclusionGroup:
        exclusion = self._require_exclusion(request.group_id, request.exclusion_group_id)
        if request.person_id not in exclusion.member_ids:
            raise errors.PersonNotFound(f"person {request.person_id} is not in '{exclusion.name}'")
        if len(exclusion.member_ids) <= 2:
            raise errors.InvalidExclusionGroup("removal would leave fewer than 2 members")
        updated = ExclusionGroup(
            id=exclusion.id, name=exclusion.name, member_ids=exclusion.member_ids - {request.person_id}
        )
        self._exclusions[request.group_id][exclusion.id] = updated
        return updated

    # --- internals --------------------------------------------------------

    def _require_group(self, group_id: GroupId) -> None:
        if group_id not in self._group_names:
            raise errors.GroupNotFound(f"no group with id {group_id}")

    def _require_exclusion(self, group_id: GroupId, exclusion_group_id) -> ExclusionGroup:
        self._require_group(group_id)
        exclusion = self._exclusions.get(group_id, {}).get(exclusion_group_id)
        if exclusion is None:
            raise errors.ExclusionGroupNotFound(f"no exclusion group {exclusion_group_id} in group {group_id}")
        return exclusion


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
