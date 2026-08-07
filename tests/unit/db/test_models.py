"""Unit tests for the validation helpers in secret_santa.db.models."""

from uuid import uuid4

import pytest

from secret_santa.db.errors import GroupSizeLimitExceeded, InvalidAssignments, InvalidExclusionGroup
from secret_santa.db.models import (
    MAX_GROUP_SIZE,
    validate_assignment_pairs,
    validate_exclusion_member_ids,
    validate_group_size,
)


def test_accepts_a_valid_rotation() -> None:
    alice, bob, carol = uuid4(), uuid4(), uuid4()
    validate_assignment_pairs({alice: bob, bob: carol, carol: alice})  # no raise


def test_accepts_a_mutual_pair() -> None:
    # A two-person cycle (A<->B) is a legal hat draw, not a "circular" defect.
    alice, bob = uuid4(), uuid4()
    validate_assignment_pairs({alice: bob, bob: alice})


def test_accepts_empty_pairs() -> None:
    validate_assignment_pairs({})


def test_rejects_self_assignment() -> None:
    alice, bob = uuid4(), uuid4()
    with pytest.raises(InvalidAssignments, match="own Secret Santa"):
        validate_assignment_pairs({alice: alice, bob: alice})


def test_rejects_receiver_drawn_by_multiple_givers() -> None:
    alice, bob, carol = uuid4(), uuid4(), uuid4()
    with pytest.raises(InvalidAssignments, match="more than one giver"):
        validate_assignment_pairs({alice: carol, bob: carol})


def test_error_message_names_every_offender() -> None:
    a, b = sorted((uuid4(), uuid4()), key=str)
    with pytest.raises(InvalidAssignments, match=f"{a}, {b}"):
        validate_assignment_pairs({a: a, b: b})


# --- validate_exclusion_member_ids --------------------------------------------


def test_exclusion_members_are_deduped() -> None:
    alice, bob = uuid4(), uuid4()
    assert validate_exclusion_member_ids([alice, bob, alice]) == {alice, bob}


def test_exclusion_group_needs_two_distinct_members() -> None:
    alice = uuid4()
    for too_few in ([], [alice], [alice, alice]):
        with pytest.raises(InvalidExclusionGroup, match="at least 2 distinct"):
            validate_exclusion_member_ids(too_few)


# --- validate_group_size ------------------------------------------------------


def test_group_size_limit_is_ten_thousand() -> None:
    assert MAX_GROUP_SIZE == 10_000


def test_group_size_at_the_limit_is_allowed() -> None:
    validate_group_size(MAX_GROUP_SIZE)  # no raise


def test_group_size_above_the_limit_is_rejected() -> None:
    with pytest.raises(GroupSizeLimitExceeded, match="10000"):
        validate_group_size(MAX_GROUP_SIZE + 1)
