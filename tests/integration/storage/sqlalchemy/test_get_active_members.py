from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import GetActiveMembersRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import SantaGroup


def test_returns_members_sorted_by_name(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    names = [m.name for m in storage.get_active_members(GetActiveMembersRequest(group_id=group.id))]
    assert names == ["Alice", "Bob", "Carol"]


def test_unknown_group(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.GroupNotFound):
        storage.get_active_members(GetActiveMembersRequest(group_id=uuid4()))
