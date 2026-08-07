"""End-to-end journeys for Part 3 (immediate-family exclusion groups) through
the real HTTP app on a real (migrated) SQLite database. The multi-year story
also exercises the Part 2 window alongside the exclusions, since the real
product runs both rules together."""

from fastapi.testclient import TestClient

from tests.e2e.helpers import draw


def test_families_never_draw_each_other_across_the_years(client: TestClient) -> None:
    """Two married-in families of three, drawn over four years: the family
    exclusions and the 3-year rule hold simultaneously."""
    group = client.post(
        "/groups",
        json={"name": "extended family", "member_names": ["Ann", "Al", "Amy", "Ben", "Bo", "Bea"]},
    ).json()
    ids = {member["name"]: member["id"] for member in group["members"]}
    family_a = {ids["Ann"], ids["Al"], ids["Amy"]}
    family_b = {ids["Ben"], ids["Bo"], ids["Bea"]}

    for name, family in (("the As", family_a), ("the Bs", family_b)):
        response = client.post(f"/groups/{group['id']}/exclusions", json={"name": name, "person_ids": list(family)})
        assert response.status_code == 201

    draws = {year: draw(client, group["id"], year) for year in (2024, 2025, 2026, 2027)}

    # Nobody ever draws within their own family, in any year.
    for pairs in draws.values():
        for giver, receiver in pairs:
            assert not (giver in family_a and receiver in family_a)
            assert not (giver in family_b and receiver in family_b)

    # The 3-year rule holds in every window...
    assert draws[2025].isdisjoint(draws[2024])
    assert draws[2026].isdisjoint(draws[2024] | draws[2025])
    assert draws[2027].isdisjoint(draws[2025] | draws[2026])

    # ...and with two families of three the cross-family draws are so
    # constrained that year 4 is forced back to year 1's draw exactly.
    assert draws[2027] == draws[2024]


def test_infeasible_family_setup_fails_loudly_and_keeps_history(client: TestClient) -> None:
    """A family that excludes everyone can never draw; the error says so and
    the previously stored year survives."""
    group = client.post("/groups", json={"name": "family", "member_names": ["Ann", "Al", "Amy"]}).json()
    before = draw(client, group["id"], 2026)

    everyone = [member["id"] for member in group["members"]]
    client.post(f"/groups/{group['id']}/exclusions", json={"name": "all of us", "person_ids": everyone})

    response = client.post(f"/groups/{group['id']}/assignments", json={"year": 2026})
    assert response.status_code == 422
    assert response.json()["error"] == "InfeasibleAssignment"

    kept = client.get(f"/groups/{group['id']}/assignments/2026").json()
    assert {(pair["giver_id"], pair["receiver_id"]) for pair in kept["pairs"]} == before
