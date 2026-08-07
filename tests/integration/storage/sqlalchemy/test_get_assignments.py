from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import GetAssignmentsRequest, UpsertAssignmentsRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import PersonId, SantaGroup


def test_filters_by_year(storage: SqlAlchemyStorage, group: SantaGroup, pairs: dict[PersonId, PersonId]) -> None:
    storage.upsert_assignments(UpsertAssignmentsRequest(group_id=group.id, year=2025, pairs=pairs))
    storage.upsert_assignments(UpsertAssignmentsRequest(group_id=group.id, year=2026, pairs=pairs))

    fetched = storage.get_assignments(GetAssignmentsRequest(group_id=group.id, years=(2026, 2030)))
    assert all(a.year == 2026 for a in fetched)
    assert len(fetched) == len(group.members)


def test_missing_years_contribute_nothing(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    assert storage.get_assignments(GetAssignmentsRequest(group_id=group.id, years=(1999, 2000))) == []


def test_unknown_group(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.GroupNotFound):
        storage.get_assignments(GetAssignmentsRequest(group_id=uuid4(), years=(2026,)))
