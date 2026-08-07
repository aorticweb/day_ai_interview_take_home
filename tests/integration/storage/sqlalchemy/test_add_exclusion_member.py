from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import AddExclusionMemberRequest, CreateExclusionGroupRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import ExclusionGroup, SantaGroup


@pytest.fixture
def exclusion(storage: SqlAlchemyStorage, group: SantaGroup) -> ExclusionGroup:
    alice, bob, _ = group.members
    return storage.create_exclusion_group(
        CreateExclusionGroupRequest(group_id=group.id, name="smiths", person_ids=(alice.id, bob.id))
    )


def test_adds_a_group_member(storage: SqlAlchemyStorage, group: SantaGroup, exclusion: ExclusionGroup) -> None:
    carol = group.members[2]
    updated = storage.add_exclusion_member(
        AddExclusionMemberRequest(group_id=group.id, exclusion_group_id=exclusion.id, person_id=carol.id)
    )
    assert updated.member_ids == exclusion.member_ids | {carol.id}


def test_rejects_person_already_in_the_exclusion_group(
    storage: SqlAlchemyStorage, group: SantaGroup, exclusion: ExclusionGroup
) -> None:
    alice = group.members[0]
    with pytest.raises(errors.PersonAlreadyInExclusionGroup):
        storage.add_exclusion_member(
            AddExclusionMemberRequest(group_id=group.id, exclusion_group_id=exclusion.id, person_id=alice.id)
        )


def test_rejects_person_outside_the_santa_group(
    storage: SqlAlchemyStorage, group: SantaGroup, exclusion: ExclusionGroup
) -> None:
    with pytest.raises(errors.PersonNotFound):
        storage.add_exclusion_member(
            AddExclusionMemberRequest(group_id=group.id, exclusion_group_id=exclusion.id, person_id=uuid4())
        )


def test_unknown_exclusion_group(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    with pytest.raises(errors.ExclusionGroupNotFound):
        storage.add_exclusion_member(
            AddExclusionMemberRequest(group_id=group.id, exclusion_group_id=uuid4(), person_id=group.members[0].id)
        )
