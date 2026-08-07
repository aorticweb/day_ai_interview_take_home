from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import AddMemberRequest, DeactivateMemberRequest, GetActiveMembersRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import SantaGroup


def test_creates_new_person(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    dave = storage.add_member(AddMemberRequest(group_id=group.id, name="Dave"))
    assert dave.active
    names = [m.name for m in storage.get_active_members(GetActiveMembersRequest(group_id=group.id))]
    assert names == ["Alice", "Bob", "Carol", "Dave"]


def test_rejects_already_active_name(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    with pytest.raises(errors.MemberAlreadyActive):
        storage.add_member(AddMemberRequest(group_id=group.id, name="Bob"))


def test_readding_removed_member_reactivates_same_person(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    bob = next(m for m in group.members if m.name == "Bob")
    storage.deactivate_member(DeactivateMemberRequest(group_id=group.id, person_id=bob.id))

    restored = storage.add_member(AddMemberRequest(group_id=group.id, name="Bob"))
    assert restored.id == bob.id  # same person, history preserved
    assert restored.active


def test_unknown_group(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.GroupNotFound):
        storage.add_member(AddMemberRequest(group_id=uuid4(), name="Eve"))


def test_rejects_adding_beyond_the_size_limit(storage: SqlAlchemyStorage, group: SantaGroup, monkeypatch) -> None:
    import secret_santa.db.models as db_models

    monkeypatch.setattr(db_models, "MAX_GROUP_SIZE", 3)  # group already has 3 members
    with pytest.raises(errors.GroupSizeLimitExceeded):
        storage.add_member(AddMemberRequest(group_id=group.id, name="Dave"))


def test_reactivation_is_allowed_at_the_size_limit(storage: SqlAlchemyStorage, group: SantaGroup, monkeypatch) -> None:
    """Removed members still count toward the roster, so bringing one back
    never grows it."""
    import secret_santa.db.models as db_models

    monkeypatch.setattr(db_models, "MAX_GROUP_SIZE", 3)
    bob = next(m for m in group.members if m.name == "Bob")
    storage.deactivate_member(DeactivateMemberRequest(group_id=group.id, person_id=bob.id))

    restored = storage.add_member(AddMemberRequest(group_id=group.id, name="Bob"))
    assert restored.id == bob.id
