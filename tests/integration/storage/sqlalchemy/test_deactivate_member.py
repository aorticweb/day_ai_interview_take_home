from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import DeactivateMemberRequest, GetActiveMembersRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import SantaGroup


def test_excludes_member_from_active_list(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    carol = next(m for m in group.members if m.name == "Carol")
    storage.deactivate_member(DeactivateMemberRequest(group_id=group.id, person_id=carol.id))

    names = [m.name for m in storage.get_active_members(GetActiveMembersRequest(group_id=group.id))]
    assert names == ["Alice", "Bob"]


def test_unknown_member(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    with pytest.raises(errors.PersonNotFound):
        storage.deactivate_member(DeactivateMemberRequest(group_id=group.id, person_id=uuid4()))


def test_unknown_group(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.GroupNotFound):
        storage.deactivate_member(DeactivateMemberRequest(group_id=uuid4(), person_id=uuid4()))
