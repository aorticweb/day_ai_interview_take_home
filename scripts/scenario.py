"""Live-server scenario: the full Secret Santa story through the AUTO-GENERATED
API client (clients/python, built by openapi-python-client from openapi.yaml).

Requires a running server (default http://127.0.0.1:8000 — override with
SECRET_SANTA_BASE_URL):

    make run          # terminal 1
    make scenario     # terminal 2

The story exercises every endpoint and the documented error cases:

  Part 1  — group creation, membership changes (soft delete + reactivation),
            drawing, redrawing, viewing and deleting draws.
  Part 3  — two families (Alpha: Ann/Al/Amy, Beta: Ben/Bo/Bea) that never
            draw within themselves; exclusion-group reads and member edits.
  Part 2+3 — year 1 and year 2 drawn; Bo then marries into family Alpha,
            leaving him nobody to draw: year 3 is INFEASIBLE (422). Removing
            Bo from Alpha makes year 3 feasible, and it passes.
"""

import os
import sys
import time
from collections.abc import Iterable
from uuid import UUID, uuid4

import httpx
from secret_santa_client import Client
from secret_santa_client.api.groups import (
    add_exclusion_member,
    add_member,
    create_exclusion_group,
    create_group,
    delete_assignments,
    draw,
    get_assignments,
    get_exclusion_group,
    get_group,
    list_exclusion_groups,
    remove_exclusion_member,
    remove_member,
)
from secret_santa_client.api.meta import health
from secret_santa_client.models import (
    AddExclusionMemberBody,
    AddMemberBody,
    CreateExclusionGroupBody,
    CreateGroupBody,
    DrawBody,
)

BASE_URL = os.environ.get("SECRET_SANTA_BASE_URL", "http://127.0.0.1:8000")

_step = 0


def step(message: str) -> None:
    global _step
    _step += 1
    print(f"[{_step:2}] ✓ {message}")


def check(response, expected_status: int):
    """Assert the HTTP status and return the parsed body."""
    if response.status_code != expected_status:
        print(f"\nFAILED: expected HTTP {expected_status}, got {response.status_code}")
        print(f"        body: {response.content.decode()[:500]}")
        sys.exit(1)
    return response.parsed


def check_error(response, expected_status: int, expected_error: str):
    parsed = check(response, expected_status)
    assert parsed.error == expected_error, f"expected error {expected_error}, got {parsed.error}"
    return parsed


def pairs_of(assignments) -> set[tuple[UUID, UUID]]:
    return {(pair.giver_id, pair.receiver_id) for pair in assignments.pairs}


def assert_valid_draw(pairs: set[tuple[UUID, UUID]], expected_ids: set[UUID]) -> None:
    assert {giver for giver, _ in pairs} == expected_ids, "every active member must give exactly once"
    assert {receiver for _, receiver in pairs} == expected_ids, "every active member must receive exactly once"
    assert all(giver != receiver for giver, receiver in pairs), "nobody may draw themselves"


def assert_cross_family(pairs: set[tuple[UUID, UUID]], families: Iterable[set[UUID]]) -> None:
    for family in families:
        for giver, receiver in pairs:
            assert not (giver in family and receiver in family), "family members must never draw each other"


def show_draw(year: int, pairs: set[tuple[UUID, UUID]], names_by_id: dict[UUID, str]) -> None:
    """Print a draw as the cycles of its permutation, e.g. ``Ann → Ben → Amy → Ann``.

    Every valid draw is a permutation of the members, and a permutation is a
    set of disjoint cycles — one arrow chain per cycle, each closed back on
    its (alphabetically first) starting member, is the most compact faithful
    picture of the whole graph.
    """
    receiver_of = {names_by_id[giver]: names_by_id[receiver] for giver, receiver in pairs}
    cycles: list[list[str]] = []
    remaining = set(receiver_of)
    while remaining:
        name = min(remaining)  # deterministic: start each cycle at its first name
        cycle = []
        while name in remaining:
            cycle.append(name)
            remaining.remove(name)
            name = receiver_of[name]
        cycles.append(cycle)
    print(f"       {year}:  " + "    ".join(" → ".join(cycle + [cycle[0]]) for cycle in cycles))


def wait_for_server(client: Client) -> None:
    for _ in range(20):
        try:
            if health.sync_detailed(client=client).status_code == 200:
                return
        except httpx.ConnectError:
            time.sleep(0.25)
    print(f"Cannot reach the server at {BASE_URL} — start it with `make run` first.")
    sys.exit(2)


def main() -> None:
    client = Client(base_url=BASE_URL)
    wait_for_server(client)
    step(f"server is healthy at {BASE_URL}")

    # --- Part 1: group + membership ------------------------------------------

    names = ["Ann", "Al", "Amy", "Ben", "Bo", "Bea"]
    check_error(
        create_group.sync_detailed(client=client, body=CreateGroupBody(name="family", member_names=names + ["Ann"])),
        422,
        "DuplicateMemberName",
    )
    step("creating a group with a duplicated name is rejected (422 DuplicateMemberName)")

    group = check(
        create_group.sync_detailed(client=client, body=CreateGroupBody(name="family", member_names=names)), 201
    )
    ids = {member.name: member.id for member in group.members}
    names_by_id = {member.id: member.name for member in group.members}
    step(f"group '{group.name}' created with {len(group.members)} members")

    check_error(get_group.sync_detailed(uuid4(), client=client), 404, "GroupNotFound")
    step("fetching an unknown group is rejected (404 GroupNotFound)")

    cody = check(add_member.sync_detailed(group.id, client=client, body=AddMemberBody(name="Cody")), 201)
    check_error(
        add_member.sync_detailed(group.id, client=client, body=AddMemberBody(name="Cody")), 409, "MemberAlreadyActive"
    )
    step("Cody joins; adding him twice is rejected (409 MemberAlreadyActive)")

    check_error(remove_member.sync_detailed(group.id, uuid4(), client=client), 404, "PersonNotFound")
    check(remove_member.sync_detailed(group.id, cody.id, client=client), 204)
    revived = check(add_member.sync_detailed(group.id, client=client, body=AddMemberBody(name="Cody")), 201)
    assert revived.id == cody.id, "re-adding a removed name must reactivate the same person"
    check(remove_member.sync_detailed(group.id, cody.id, client=client), 204)
    step("Cody leaves, returns as the SAME person (soft delete + reactivation), then moves away for good")

    # --- Part 3 setup: the two families ---------------------------------------

    check_error(
        create_exclusion_group.sync_detailed(
            group.id, client=client, body=CreateExclusionGroupBody(name="alpha", person_ids=[ids["Ann"]])
        ),
        422,
        "InvalidExclusionGroup",
    )
    check_error(
        create_exclusion_group.sync_detailed(
            group.id, client=client, body=CreateExclusionGroupBody(name="alpha", person_ids=[ids["Ann"], uuid4()])
        ),
        404,
        "PersonNotFound",
    )
    step("exclusion groups with one member or with strangers are rejected (422 / 404)")

    alpha = check(
        create_exclusion_group.sync_detailed(
            group.id,
            client=client,
            body=CreateExclusionGroupBody(name="alpha", person_ids=[ids["Ann"], ids["Al"], ids["Amy"]]),
        ),
        201,
    )
    check(
        create_exclusion_group.sync_detailed(
            group.id,
            client=client,
            body=CreateExclusionGroupBody(name="beta", person_ids=[ids["Ben"], ids["Bo"], ids["Bea"]]),
        ),
        201,
    )
    family_alpha = {ids["Ann"], ids["Al"], ids["Amy"]}
    family_beta = {ids["Ben"], ids["Bo"], ids["Bea"]}
    step("families alpha (Ann, Al, Amy) and beta (Ben, Bo, Bea) declared as exclusion groups")

    listed = check(list_exclusion_groups.sync_detailed(group.id, client=client), 200)
    assert [exclusion.name for exclusion in listed] == ["alpha", "beta"]
    fetched_alpha = check(get_exclusion_group.sync_detailed(group.id, alpha.id, client=client), 200)
    assert set(fetched_alpha.person_ids) == family_alpha
    check_error(get_exclusion_group.sync_detailed(group.id, uuid4(), client=client), 404, "ExclusionGroupNotFound")
    assert check(get_group.sync_detailed(group.id, client=client), 200).exclusion_group_count == 2
    step("exclusion groups are listable, fetchable by id, counted on the group page (404 for unknown ids)")

    check_error(
        add_exclusion_member.sync_detailed(
            group.id, alpha.id, client=client, body=AddExclusionMemberBody(person_id=ids["Ann"])
        ),
        409,
        "PersonAlreadyInExclusionGroup",
    )
    check_error(
        add_exclusion_member.sync_detailed(
            group.id, alpha.id, client=client, body=AddExclusionMemberBody(person_id=uuid4())
        ),
        404,
        "PersonNotFound",
    )
    check_error(
        remove_exclusion_member.sync_detailed(group.id, alpha.id, ids["Ben"], client=client), 404, "PersonNotFound"
    )
    step("exclusion-member edits reject duplicates, strangers, and non-members (409 / 404 / 404)")

    shrunk = check(remove_exclusion_member.sync_detailed(group.id, alpha.id, ids["Amy"], client=client), 200)
    assert set(shrunk.person_ids) == {ids["Ann"], ids["Al"]}
    check_error(
        remove_exclusion_member.sync_detailed(group.id, alpha.id, ids["Al"], client=client),
        422,
        "InvalidExclusionGroup",
    )
    restored = check(
        add_exclusion_member.sync_detailed(
            group.id, alpha.id, client=client, body=AddExclusionMemberBody(person_id=ids["Amy"])
        ),
        200,
    )
    assert set(restored.person_ids) == family_alpha
    step("Amy briefly leaves alpha; shrinking it below 2 members is refused (422); Amy is restored")

    # --- draws: years 1 and 2 --------------------------------------------------

    check_error(draw.sync_detailed(uuid4(), client=client, body=DrawBody(year=2024)), 404, "GroupNotFound")
    check_error(get_assignments.sync_detailed(group.id, 2024, client=client), 404, "AssignmentsNotFound")
    check_error(delete_assignments.sync_detailed(group.id, 2024, client=client), 404, "AssignmentsNotFound")
    step("drawing for an unknown group and reading/deleting a year with no draw are rejected (404s)")

    active_ids = set(ids.values())  # Cody is inactive and takes no part
    first_try = pairs_of(check(draw.sync_detailed(group.id, client=client, body=DrawBody(year=2024)), 200))
    assert_valid_draw(first_try, active_ids)
    redrawn = pairs_of(check(draw.sync_detailed(group.id, client=client, body=DrawBody(year=2024)), 200))
    stored = pairs_of(check(get_assignments.sync_detailed(group.id, 2024, client=client), 200))
    assert stored == redrawn, "a redraw must replace the stored year wholesale"
    check(delete_assignments.sync_detailed(group.id, 2024, client=client), 204)
    year1 = pairs_of(check(draw.sync_detailed(group.id, client=client, body=DrawBody(year=2024)), 200))
    assert_valid_draw(year1, active_ids)
    assert_cross_family(year1, [family_alpha, family_beta])
    step("year 1 (2024): drawn, redrawn (replaces), deleted, drawn again — all cross-family")
    show_draw(2024, year1, names_by_id)

    year2 = pairs_of(check(draw.sync_detailed(group.id, client=client, body=DrawBody(year=2025)), 200))
    assert_valid_draw(year2, active_ids)
    assert_cross_family(year2, [family_alpha, family_beta])
    assert year2.isdisjoint(year1), "the 3-year rule: no pairing may repeat from year 1"
    step("year 2 (2025): drawn — cross-family and fully disjoint from year 1")
    show_draw(2025, year2, names_by_id)

    # --- year 3: infeasible, then fixed ----------------------------------------

    check(
        add_exclusion_member.sync_detailed(
            group.id, alpha.id, client=client, body=AddExclusionMemberBody(person_id=ids["Bo"])
        ),
        200,
    )
    step("Bo marries into family alpha — he is now excluded from BOTH families")

    error = check_error(
        draw.sync_detailed(group.id, client=client, body=DrawBody(year=2026)), 422, "InfeasibleAssignment"
    )
    assert str(ids["Bo"]) in error.detail, "the error should name Bo as the giver with no options"
    check_error(get_assignments.sync_detailed(group.id, 2026, client=client), 404, "AssignmentsNotFound")
    step(f"year 3 (2026) is INFEASIBLE — nobody is left for Bo to draw ({error.detail!r}); nothing was stored")

    check(remove_exclusion_member.sync_detailed(group.id, alpha.id, ids["Bo"], client=client), 200)
    step("family alpha is edited: Bo is removed again")

    year3 = pairs_of(check(draw.sync_detailed(group.id, client=client, body=DrawBody(year=2026)), 200))
    assert_valid_draw(year3, active_ids)
    assert_cross_family(year3, [family_alpha, family_beta])
    assert year3.isdisjoint(year1 | year2), "the 3-year rule must hold against BOTH previous years"
    step("year 3 (2026) now passes — cross-family and disjoint from years 1 and 2")
    show_draw(2026, year3, names_by_id)

    # --- finale ----------------------------------------------------------------

    final = check(get_group.sync_detailed(group.id, client=client), 200)
    assert final.assignment_years == [2024, 2025, 2026]
    assert final.exclusion_group_count == 2
    assert {member.name: member.active for member in final.members} == {
        "Ann": True,
        "Al": True,
        "Amy": True,
        "Ben": True,
        "Bo": True,
        "Bea": True,
        "Cody": False,
    }
    step("group page tells the whole story: 3 draws on record, 2 families, Cody kept in the history books")

    # A scratch group proves the default-year behavior without touching the story.
    scratch = check(
        create_group.sync_detailed(client=client, body=CreateGroupBody(name="scratch", member_names=["Pat", "Sam"])),
        201,
    )
    # The generated client cannot send an ABSENT body (it serializes UNSET);
    # an explicit JSON null exercises the same server default-year path.
    default_drawn = check(draw.sync_detailed(scratch.id, client=client, body=None), 200)
    step(f"a draw with no year given defaults to the current year ({default_drawn.year})")
    show_draw(default_drawn.year, pairs_of(default_drawn), {member.id: member.name for member in scratch.members})

    print(f"\nAll {_step} steps passed.")


if __name__ == "__main__":
    main()
