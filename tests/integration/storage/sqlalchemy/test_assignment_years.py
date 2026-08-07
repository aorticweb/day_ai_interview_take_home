from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import AssignmentYearsRequest, UpsertAssignmentsRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import PersonId, SantaGroup


def test_years_sorted_ascending(storage: SqlAlchemyStorage, group: SantaGroup, pairs: dict[PersonId, PersonId]) -> None:
    for year in (2026, 2024, 2025):
        storage.upsert_assignments(UpsertAssignmentsRequest(group_id=group.id, year=year, pairs=pairs))

    assert storage.assignment_years(AssignmentYearsRequest(group_id=group.id)) == [2024, 2025, 2026]


def test_no_draws_yet(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    assert storage.assignment_years(AssignmentYearsRequest(group_id=group.id)) == []


def test_unknown_group(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.GroupNotFound):
        storage.assignment_years(AssignmentYearsRequest(group_id=uuid4()))
