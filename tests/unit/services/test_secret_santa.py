"""Unit tests for SecretSantaService against in-memory fakes.

These pin the service's own responsibilities — year defaulting, which members
enter the draw, what constraints are passed, ordering of assign-then-persist —
not the behavior of storage or assigner (each tested on its own).
"""

import random

import pytest

from secret_santa.db.errors import AssignmentsNotFound
from secret_santa.services.secret_santa import SecretSantaService
from tests.fakes import InMemoryStorage, RecordingAssigner


@pytest.fixture
def storage() -> InMemoryStorage:
    return InMemoryStorage()


@pytest.fixture
def assigner() -> RecordingAssigner:
    return RecordingAssigner()


@pytest.fixture
def service(storage: InMemoryStorage, assigner: RecordingAssigner) -> SecretSantaService:
    return SecretSantaService(storage=storage, assigner=assigner, rng=random.Random(0), current_year=lambda: 2030)


@pytest.fixture
def group(service: SecretSantaService):
    return service.create_group("family", ["Alice", "Bob", "Carol"])


def test_draw_defaults_to_the_injected_current_year(service: SecretSantaService, group) -> None:
    assignments = service.draw(group.id)
    assert all(assignment.year == 2030 for assignment in assignments)
    assert service.get_assignment_years(group.id) == [2030]


def test_draw_uses_an_explicit_year(service: SecretSantaService, group) -> None:
    assignments = service.draw(group.id, year=2026)
    assert all(assignment.year == 2026 for assignment in assignments)


def test_draw_includes_only_active_members(service: SecretSantaService, assigner: RecordingAssigner, group) -> None:
    bob = next(member for member in group.members if member.name == "Bob")
    service.remove_member(group.id, bob.id)

    service.draw(group.id)

    drawn_ids, _ = assigner.calls[-1]
    assert set(drawn_ids) == {member.id for member in group.members} - {bob.id}


def test_part1_draw_passes_no_constraints(service: SecretSantaService, assigner: RecordingAssigner, group) -> None:
    """Part 1: the self-ban lives inside the assigner; the service has no
    history or exclusions to contribute yet."""
    service.draw(group.id)
    _, forbidden = assigner.calls[-1]
    assert forbidden == {}


def test_draw_persists_exactly_the_assigner_result(service: SecretSantaService, storage: InMemoryStorage, group) -> None:
    assignments = service.draw(group.id, year=2026)
    ordered = sorted((member.id for member in group.members), key=str)
    expected_pairs = {giver: ordered[(index + 1) % 3] for index, giver in enumerate(ordered)}
    assert {a.giver_id: a.receiver_id for a in assignments} == expected_pairs
    assert {a.giver_id: a.receiver_id for a in service.get_assignments(group.id, 2026)} == expected_pairs


def test_infeasible_draw_leaves_the_previous_draw_untouched(service: SecretSantaService, group) -> None:
    """The assigner runs before anything is written, so a draw that fails
    (here: too few active members) must not disturb the stored year."""
    before = service.draw(group.id, year=2026)
    for member in group.members[:2]:
        service.remove_member(group.id, member.id)

    from secret_santa.domain.assigner.errors import InfeasibleAssignment

    with pytest.raises(InfeasibleAssignment):
        service.draw(group.id, year=2026)

    assert service.get_assignments(group.id, 2026) == before


def test_get_assignments_raises_for_a_year_without_a_draw(service: SecretSantaService, group) -> None:
    with pytest.raises(AssignmentsNotFound):
        service.get_assignments(group.id, 1999)


# --- part 2: the 3-year rule ---------------------------------------------------


def as_pairs(assignments) -> dict:
    return {assignment.giver_id: assignment.receiver_id for assignment in assignments}


def test_draw_forbids_pairs_from_the_previous_two_years(
    service: SecretSantaService, assigner: RecordingAssigner, group
) -> None:
    year_2024 = as_pairs(service.draw(group.id, year=2024))
    year_2025 = as_pairs(service.draw(group.id, year=2025))

    service.draw(group.id, year=2026)

    _, forbidden = assigner.calls[-1]
    for giver, receiver in year_2024.items():
        assert receiver in forbidden[giver]
    for giver, receiver in year_2025.items():
        assert receiver in forbidden[giver]


def test_draw_ignores_history_older_than_the_lookback(
    service: SecretSantaService, assigner: RecordingAssigner, group
) -> None:
    service.draw(group.id, year=2023)  # 3 years before 2026 — outside the window

    service.draw(group.id, year=2026)

    _, forbidden = assigner.calls[-1]
    assert forbidden == {}


# --- part 3: exclusion groups --------------------------------------------------


def test_draw_forbids_exclusion_pairs_in_both_directions(
    service: SecretSantaService, assigner: RecordingAssigner, group
) -> None:
    alice, bob, carol = group.members
    service.create_exclusion_group(group.id, "smiths", [alice.id, bob.id])

    service.draw(group.id)

    _, forbidden = assigner.calls[-1]
    assert forbidden[alice.id] == {bob.id}
    assert forbidden[bob.id] == {alice.id}
    assert carol.id not in forbidden


def test_draw_combines_history_and_exclusion_constraints(
    service: SecretSantaService, assigner: RecordingAssigner, group
) -> None:
    alice, bob, carol = group.members
    year_2025 = as_pairs(service.draw(group.id, year=2025))
    service.create_exclusion_group(group.id, "smiths", [alice.id, carol.id])

    service.draw(group.id, year=2026)

    _, forbidden = assigner.calls[-1]
    assert forbidden[alice.id] >= {year_2025[alice.id], carol.id}  # union of both rules
    assert forbidden[carol.id] >= {year_2025[carol.id], alice.id}


def test_overlapping_exclusion_groups_union(service: SecretSantaService, assigner: RecordingAssigner, group) -> None:
    """Bob belongs to two families (spouse's and his own): both apply."""
    alice, bob, carol = group.members
    service.create_exclusion_group(group.id, "smiths", [alice.id, bob.id])
    service.create_exclusion_group(group.id, "does", [bob.id, carol.id])

    service.draw(group.id)

    _, forbidden = assigner.calls[-1]
    assert forbidden[bob.id] == {alice.id, carol.id}
