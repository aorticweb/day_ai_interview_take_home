from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import CreateExclusionGroupRequest, DeactivateMemberRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import SantaGroup


def test_creates_group_with_distinct_members(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    alice, bob, _ = group.members
    exclusion = storage.create_exclusion_group(
        CreateExclusionGroupRequest(group_id=group.id, name="smiths", person_ids=(alice.id, bob.id, alice.id))
    )
    assert exclusion.name == "smiths"
    assert exclusion.member_ids == {alice.id, bob.id}  # deduped


def test_allows_inactive_members(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    """A removed member is still family; the exclusion must hold if they return."""
    alice, bob, _ = group.members
    storage.deactivate_member(DeactivateMemberRequest(group_id=group.id, person_id=alice.id))

    exclusion = storage.create_exclusion_group(
        CreateExclusionGroupRequest(group_id=group.id, name="smiths", person_ids=(alice.id, bob.id))
    )
    assert exclusion.member_ids == {alice.id, bob.id}


def test_rejects_fewer_than_two_distinct_members(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    alice = group.members[0]
    with pytest.raises(errors.InvalidExclusionGroup):
        storage.create_exclusion_group(
            CreateExclusionGroupRequest(group_id=group.id, name="smiths", person_ids=(alice.id, alice.id))
        )


def test_rejects_people_outside_the_group(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    alice = group.members[0]
    stranger = uuid4()
    with pytest.raises(errors.PersonNotFound, match=str(stranger)):
        storage.create_exclusion_group(
            CreateExclusionGroupRequest(group_id=group.id, name="smiths", person_ids=(alice.id, stranger))
        )


def test_unknown_group(storage: SqlAlchemyStorage) -> None:
    with pytest.raises(errors.GroupNotFound):
        storage.create_exclusion_group(
            CreateExclusionGroupRequest(group_id=uuid4(), name="smiths", person_ids=(uuid4(), uuid4()))
        )
