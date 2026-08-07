from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import GetAssignmentsRequest, UpsertAssignmentsRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import PersonId, SantaGroup


def test_roundtrip(storage: SqlAlchemyStorage, group: SantaGroup, pairs: dict[PersonId, PersonId]) -> None:
    created = storage.upsert_assignments(UpsertAssignmentsRequest(group_id=group.id, year=2026, pairs=pairs))
    fetched = storage.get_assignments(GetAssignmentsRequest(group_id=group.id, years=(2026,)))

    assert {(a.giver_id, a.receiver_id) for a in fetched} == {(a.giver_id, a.receiver_id) for a in created}
    assert all(a.year == 2026 and a.group_id == group.id for a in fetched)


def test_leaves_no_stale_rows(storage: SqlAlchemyStorage, group: SantaGroup, pairs: dict[PersonId, PersonId]) -> None:
    storage.upsert_assignments(UpsertAssignmentsRequest(group_id=group.id, year=2026, pairs=pairs))
    reversed_pairs = {receiver: giver for giver, receiver in pairs.items()}
    storage.upsert_assignments(UpsertAssignmentsRequest(group_id=group.id, year=2026, pairs=reversed_pairs))

    fetched = storage.get_assignments(GetAssignmentsRequest(group_id=group.id, years=(2026,)))
    assert len(fetched) == len(group.members)  # exactly one draw's worth of rows
    assert {(a.giver_id, a.receiver_id) for a in fetched} == set(reversed_pairs.items())


def test_unknown_group(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.GroupNotFound):
        storage.upsert_assignments(UpsertAssignmentsRequest(group_id=uuid4(), year=2026, pairs={}))


# Full validation behavior is unit-tested in tests/unit/db/test_models.py;
# here we only verify the storage method runs it and stays atomic.


def test_invalid_draw_does_not_touch_stored_assignments(
    storage: SqlAlchemyStorage, group: SantaGroup, pairs: dict
) -> None:
    storage.upsert_assignments(UpsertAssignmentsRequest(group_id=group.id, year=2026, pairs=pairs))
    alice = group.members[0]
    with pytest.raises(errors.InvalidAssignments):
        storage.upsert_assignments(UpsertAssignmentsRequest(group_id=group.id, year=2026, pairs={alice.id: alice.id}))

    fetched = storage.get_assignments(GetAssignmentsRequest(group_id=group.id, years=(2026,)))
    assert {(a.giver_id, a.receiver_id) for a in fetched} == set(pairs.items())  # previous draw untouched
