from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import CreateExclusionGroupRequest, GetExclusionGroupRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import SantaGroup


def test_returns_the_exclusion_group(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    alice, bob, _ = group.members
    created = storage.create_exclusion_group(
        CreateExclusionGroupRequest(group_id=group.id, name="smiths", person_ids=(alice.id, bob.id))
    )
    fetched = storage.get_exclusion_group(GetExclusionGroupRequest(group_id=group.id, exclusion_group_id=created.id))
    assert fetched == created


def test_unknown_exclusion_group(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    with pytest.raises(errors.ExclusionGroupNotFound):
        storage.get_exclusion_group(GetExclusionGroupRequest(group_id=group.id, exclusion_group_id=uuid4()))


def test_unknown_group(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.GroupNotFound):
        storage.get_exclusion_group(GetExclusionGroupRequest(group_id=uuid4(), exclusion_group_id=uuid4()))
