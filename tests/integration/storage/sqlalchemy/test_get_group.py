from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import DeactivateMemberRequest, GetGroupRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import SantaGroup


def test_unknown_id(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.GroupNotFound):
        storage.get_group(GetGroupRequest(group_id=uuid4()))


def test_includes_inactive_members(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    alice = group.members[0]
    storage.deactivate_member(DeactivateMemberRequest(group_id=group.id, person_id=alice.id))

    reloaded = storage.get_group(GetGroupRequest(group_id=group.id))
    assert {m.name: m.active for m in reloaded.members} == {"Alice": False, "Bob": True, "Carol": True}
