from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import DeleteAssignmentsRequest, GetAssignmentsRequest, UpsertAssignmentsRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import PersonId, SantaGroup


def test_deletes_the_year(storage: SqlAlchemyStorage, group: SantaGroup, pairs: dict[PersonId, PersonId]) -> None:
    storage.upsert_assignments(UpsertAssignmentsRequest(group_id=group.id, year=2026, pairs=pairs))
    storage.delete_assignments(DeleteAssignmentsRequest(group_id=group.id, year=2026))
    assert storage.get_assignments(GetAssignmentsRequest(group_id=group.id, years=(2026,))) == []


def test_only_deletes_the_requested_year(
    storage: SqlAlchemyStorage, group: SantaGroup, pairs: dict[PersonId, PersonId]
) -> None:
    storage.upsert_assignments(UpsertAssignmentsRequest(group_id=group.id, year=2025, pairs=pairs))
    storage.upsert_assignments(UpsertAssignmentsRequest(group_id=group.id, year=2026, pairs=pairs))
    storage.delete_assignments(DeleteAssignmentsRequest(group_id=group.id, year=2025))

    remaining = storage.get_assignments(GetAssignmentsRequest(group_id=group.id, years=(2025, 2026)))
    assert {a.year for a in remaining} == {2026}


def test_missing_year(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    with pytest.raises(errors.AssignmentsNotFound):
        storage.delete_assignments(DeleteAssignmentsRequest(group_id=group.id, year=1999))


def test_unknown_group(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.GroupNotFound):
        storage.delete_assignments(DeleteAssignmentsRequest(group_id=uuid4(), year=2026))
