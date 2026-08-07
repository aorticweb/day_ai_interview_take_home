"""Unit tests for BacktrackingAssigner — pure algorithm, no I/O."""

import random
from uuid import UUID, uuid4

import pytest

from secret_santa.domain.assigner.backtracking import BacktrackingAssigner
from secret_santa.domain.assigner.errors import DuplicateMembers, InfeasibleAssignment


@pytest.fixture
def assigner() -> BacktrackingAssigner:
    return BacktrackingAssigner()


def members(count: int) -> list[UUID]:
    return [uuid4() for _ in range(count)]


def assert_valid_draw(result: dict, member_ids: list[UUID], forbidden: dict) -> None:
    """The three invariants of any legal draw."""
    assert set(result.keys()) == set(member_ids)  # everyone gives exactly once
    assert set(result.values()) == set(member_ids)  # everyone receives exactly once
    for giver, receiver in result.items():
        assert giver != receiver  # no self-assignment
        assert receiver not in forbidden.get(giver, set())  # constraints respected


# --- normal operation ---------------------------------------------------------


def test_produces_valid_permutation_across_many_seeds(assigner: BacktrackingAssigner) -> None:
    ids = members(6)
    for seed in range(25):
        result = assigner.assign(ids, {}, random.Random(seed))
        assert_valid_draw(result, ids, {})


def test_two_members_draw_each_other(assigner: BacktrackingAssigner) -> None:
    alice, bob = members(2)
    result = assigner.assign([alice, bob], {}, random.Random(0))
    assert result == {alice: bob, bob: alice}  # the only legal 2-person draw


def test_respects_arbitrary_forbidden_pairs(assigner: BacktrackingAssigner) -> None:
    ids = members(5)
    # Forbid a specific pair in both directions and check it never appears.
    forbidden = {ids[0]: {ids[1]}, ids[1]: {ids[0]}}
    for seed in range(25):
        result = assigner.assign(ids, forbidden, random.Random(seed))
        assert_valid_draw(result, ids, forbidden)


def test_same_seed_reproduces_the_draw(assigner: BacktrackingAssigner) -> None:
    ids = members(8)
    first = assigner.assign(ids, {}, random.Random(42))
    second = assigner.assign(ids, {}, random.Random(42))
    assert first == second


def test_tight_but_feasible_instance_always_solves(assigner: BacktrackingAssigner) -> None:
    """Two families of 3 where nobody may draw within their family: exactly
    the shape where shuffle-and-retry gets flaky, but a complete search must
    always find one of the valid cross-family draws."""
    family_a, family_b = members(3), members(3)
    ids = family_a + family_b
    forbidden = {p: set(family_a) for p in family_a} | {p: set(family_b) for p in family_b}
    for seed in range(50):
        result = assigner.assign(ids, forbidden, random.Random(seed))
        assert_valid_draw(result, ids, forbidden)


# --- infeasible and invalid inputs -------------------------------------------


@pytest.mark.parametrize("count", [0, 1])
def test_too_few_members(assigner: BacktrackingAssigner, count: int) -> None:
    with pytest.raises(InfeasibleAssignment, match="at least 2"):
        assigner.assign(members(count), {}, random.Random(0))


def test_giver_with_no_candidates_is_named(assigner: BacktrackingAssigner) -> None:
    alice, bob, carol = members(3)
    forbidden = {alice: {bob, carol}}  # alice cannot draw anyone
    with pytest.raises(InfeasibleAssignment, match=str(alice)):
        assigner.assign([alice, bob, carol], forbidden, random.Random(0))


def test_jointly_unsatisfiable_constraints(assigner: BacktrackingAssigner) -> None:
    """Each giver individually has candidates, but the draw is impossible:
    alice and bob may both ONLY draw carol, and carol can be drawn once."""
    alice, bob, carol, dave = members(4)
    forbidden = {
        alice: {bob, dave},
        bob: {alice, dave},
    }
    with pytest.raises(InfeasibleAssignment, match="cannot all be satisfied"):
        assigner.assign([alice, bob, carol, dave], forbidden, random.Random(0))


def test_duplicate_member_ids(assigner: BacktrackingAssigner) -> None:
    alice, bob = members(2)
    with pytest.raises(DuplicateMembers):
        assigner.assign([alice, bob, alice], {}, random.Random(0))


# --- completeness and search behavior ----------------------------------------


def test_dead_end_branches_are_backtracked_out_of(assigner: BacktrackingAssigner) -> None:
    """Cross-family cycle structure (everyone has exactly 2 candidates)
    whose search space contains real dead ends: e.g. after a1->b1, a2->b3,
    giver a3's candidates {b3, b1} are both taken, forcing the search to
    backtrack. Across 40 seeds the wrong branch is taken first with
    overwhelming probability, so this pins the undo path; every result must
    still be one of the exactly four valid draws."""
    a1, a2, a3, b1, b2, b3 = members(6)
    ids = [a1, a2, a3, b1, b2, b3]
    candidates = {a1: {b1, b2}, a2: {b2, b3}, a3: {b3, b1}, b1: {a1, a2}, b2: {a2, a3}, b3: {a3, a1}}
    forbidden = {giver: set(ids) - allowed for giver, allowed in candidates.items()}
    a_rotations = ({a1: b1, a2: b2, a3: b3}, {a1: b2, a2: b3, a3: b1})
    b_rotations = ({b1: a1, b2: a2, b3: a3}, {b1: a2, b2: a3, b3: a1})
    valid_draws = [a | b for a in a_rotations for b in b_rotations]
    for seed in range(40):
        assert assigner.assign(ids, forbidden, random.Random(seed)) in valid_draws


def test_every_valid_draw_is_reachable(assigner: BacktrackingAssigner) -> None:
    """Three unconstrained members have exactly two valid draws (the two
    rotations); a sweep of seeds must produce both, or the claimed sampling
    property ('every valid assignment reachable') is broken."""
    a, b, c = members(3)
    rotations = ({a: b, b: c, c: a}, {a: c, b: a, c: b})
    seen = {tuple(sorted(assigner.assign([a, b, c], {}, random.Random(seed)).items(), key=str)) for seed in range(40)}
    assert seen == {tuple(sorted(rotation.items(), key=str)) for rotation in rotations}


# --- input handling -----------------------------------------------------------


def test_forbidden_entries_for_non_members_are_ignored(assigner: BacktrackingAssigner) -> None:
    """History can reference removed members: keys and values in ``forbidden``
    that are not in ``member_ids`` must simply not participate."""
    ids = members(4)
    removed = uuid4()
    forbidden = {removed: {ids[0]}, ids[0]: {removed}}  # both directions reference an outsider
    result = assigner.assign(ids, forbidden, random.Random(0))
    assert_valid_draw(result, ids, forbidden)
    assert removed not in result


def test_inputs_are_not_mutated(assigner: BacktrackingAssigner) -> None:
    ids = members(5)
    ids_snapshot = list(ids)
    forbidden = {ids[0]: {ids[1], ids[2]}, ids[3]: {ids[0]}}
    forbidden_snapshot = {giver: set(receivers) for giver, receivers in forbidden.items()}

    assigner.assign(ids, forbidden, random.Random(0))

    assert ids == ids_snapshot
    assert forbidden == forbidden_snapshot


def test_member_order_does_not_change_the_draw(assigner: BacktrackingAssigner) -> None:
    """Reproducibility contract: the draw depends on the seed and the SET of
    members, not on the order the caller happened to list them in."""
    ids = members(6)
    forward = assigner.assign(ids, {}, random.Random(7))
    backward = assigner.assign(list(reversed(ids)), {}, random.Random(7))
    assert forward == backward


# --- scale --------------------------------------------------------------------


def test_family_scale_smoke(assigner: BacktrackingAssigner) -> None:
    """200 members in 20 families of 10, nobody may draw within their family:
    completes instantly. Guards against an accidental exponential regression
    in the search."""
    families = [members(10) for _ in range(20)]
    ids = [person for family in families for person in family]
    forbidden = {person: set(family) for family in families for person in family}
    result = assigner.assign(ids, forbidden, random.Random(0))
    assert_valid_draw(result, ids, forbidden)
