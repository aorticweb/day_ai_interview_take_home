from uuid import uuid4

import pytest

from secret_santa.db import errors
from secret_santa.db.models import CreateExclusionGroupRequest, RemoveExclusionMemberRequest
from secret_santa.db.sqlalchemy.storage import SqlAlchemyStorage
from secret_santa.domain.models import ExclusionGroup, SantaGroup


@pytest.fixture
def exclusion(storage: SqlAlchemyStorage, group: SantaGroup) -> ExclusionGroup:
    """All three members of the group, so one removal is legal."""
    return storage.create_exclusion_group(
        CreateExclusionGroupRequest(group_id=group.id, name="smiths", person_ids=tuple(m.id for m in group.members))
    )


def test_removes_a_member(storage: SqlAlchemyStorage, group: SantaGroup, exclusion: ExclusionGroup) -> None:
    carol = group.members[2]
    updated = storage.remove_exclusion_member(
        RemoveExclusionMemberRequest(group_id=group.id, exclusion_group_id=exclusion.id, person_id=carol.id)
    )
    assert updated.member_ids == exclusion.member_ids - {carol.id}


def test_rejects_removal_below_two_members(
    storage: SqlAlchemyStorage, group: SantaGroup, exclusion: ExclusionGroup
) -> None:
    alice, bob, carol = group.members
    storage.remove_exclusion_member(
        RemoveExclusionMemberRequest(group_id=group.id, exclusion_group_id=exclusion.id, person_id=carol.id)
    )
    with pytest.raises(errors.InvalidExclusionGroup, match="fewer than 2"):
        storage.remove_exclusion_member(
            RemoveExclusionMemberRequest(group_id=group.id, exclusion_group_id=exclusion.id, person_id=bob.id)
        )


def test_rejects_person_not_in_the_exclusion_group(
    storage: SqlAlchemyStorage, group: SantaGroup, exclusion: ExclusionGroup
) -> None:
    with pytest.raises(errors.PersonNotFound):
        storage.remove_exclusion_member(
            RemoveExclusionMemberRequest(group_id=group.id, exclusion_group_id=exclusion.id, person_id=uuid4())
        )


def test_unknown_exclusion_group(storage: SqlAlchemyStorage, group: SantaGroup) -> None:
    with pytest.raises(errors.ExclusionGroupNotFound):
        storage.remove_exclusion_member(
            RemoveExclusionMemberRequest(group_id=group.id, exclusion_group_id=uuid4(), person_id=group.members[0].id)
        )
