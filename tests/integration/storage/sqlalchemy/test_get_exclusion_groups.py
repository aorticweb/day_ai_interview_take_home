from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import CreateExclusionGroupRequest, GetExclusionGroupsRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import SantaGroup


def test_no_exclusions_yet(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    assert storage.get_exclusion_groups(GetExclusionGroupsRequest(group_id=group.id)) == []


def test_returns_exclusions_sorted_by_name(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    alice, bob, carol = group.members
    storage.create_exclusion_group(
        CreateExclusionGroupRequest(group_id=group.id, name="zimmers", person_ids=(alice.id, bob.id))
    )
    storage.create_exclusion_group(
        CreateExclusionGroupRequest(group_id=group.id, name="does", person_ids=(bob.id, carol.id))
    )

    exclusions = storage.get_exclusion_groups(GetExclusionGroupsRequest(group_id=group.id))
    assert [exclusion.name for exclusion in exclusions] == ["does", "zimmers"]
    assert exclusions[0].member_ids == {bob.id, carol.id}


def test_unknown_group(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.GroupNotFound):
        storage.get_exclusion_groups(GetExclusionGroupsRequest(group_id=uuid4()))
