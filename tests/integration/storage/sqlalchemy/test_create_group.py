import pytest

from secret_santa.db import errors
from secret_santa.db.models import CreateGroupRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import SantaGroup


def test_returns_members_with_uuid_ids(group: SantaGroup) -> None:
    assert group.name == "family"
    assert [m.name for m in group.members] == ["Alice", "Bob", "Carol"]
    assert all(m.active for m in group.members)
    assert len({m.id for m in group.members} | {group.id}) == 4  # all distinct UUIDs


def test_rejects_duplicate_names(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.DuplicateMemberName, match="Alice"):
        storage.create_group(CreateGroupRequest(name="family", member_names=("Alice", "Bob", "Alice")))


def test_allows_empty_member_list(storage: SqlAlchemyStorage) -> None:
    group = storage.create_group(CreateGroupRequest(name="empty family"))
    assert group.members == ()


def test_rejects_more_members_than_the_size_limit(storage: SqlAlchemyStorage, monkeypatch) -> None:
    import secret_santa.db.models as db_models

    monkeypatch.setattr(db_models, "MAX_GROUP_SIZE", 3)
    with pytest.raises(errors.GroupSizeLimitExceeded):
        storage.create_group(CreateGroupRequest(name="big", member_names=("A", "B", "C", "D")))
