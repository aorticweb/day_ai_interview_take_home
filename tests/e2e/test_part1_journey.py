"""End-to-end journey for Part 1: a family running its gift exchange over
several years through the real HTTP app on a real (migrated) SQLite database.

Unlike the per-endpoint integration tests, this exercises how the operations
compose over time: membership changes between draws, redraws replacing years,
and history surviving member removal.
"""

from fastapi.testclient import TestClient


def valid_permutation(pairs: list[dict], expected_ids: set[str]) -> bool:
    givers = [pair["giver_id"] for pair in pairs]
    receivers = [pair["receiver_id"] for pair in pairs]
    no_self = all(pair["giver_id"] != pair["receiver_id"] for pair in pairs)
    return set(givers) == set(receivers) == expected_ids and len(set(receivers)) == len(pairs) and no_self


def test_family_gift_exchange_over_the_years(client: TestClient) -> None:
    # The Smiths set up their exchange with five family members.
    group = client.post(
        "/groups", json={"name": "Smith family", "member_names": ["Alice", "Bob", "Carol", "Dave", "Eve"]}
    ).json()
    group_id = group["id"]
    ids_by_name = {member["name"]: member["id"] for member in group["members"]}

    # Year 1: first draw — everyone gives and receives exactly once.
    year1 = client.post(f"/groups/{group_id}/assignments", json={"year": 2024}).json()
    assert valid_permutation(year1["pairs"], set(ids_by_name.values()))

    # The organizer redraws year 1 (someone leaked their match): the old draw
    # is replaced wholesale, not mixed with the new one.
    redraw = client.post(f"/groups/{group_id}/assignments", json={"year": 2024}).json()
    assert valid_permutation(redraw["pairs"], set(ids_by_name.values()))
    assert client.get(f"/groups/{group_id}/assignments/2024").json() == redraw

    # Year 2: Frank marries into the family and joins the exchange.
    frank = client.post(f"/groups/{group_id}/members", json={"name": "Frank"}).json()
    year2 = client.post(f"/groups/{group_id}/assignments", json={"year": 2025}).json()
    assert valid_permutation(year2["pairs"], set(ids_by_name.values()) | {frank["id"]})

    # Year 3: Eve moves abroad and sits out; the draw shrinks accordingly...
    client.delete(f"/groups/{group_id}/members/{ids_by_name['Eve']}")
    year3 = client.post(f"/groups/{group_id}/assignments", json={"year": 2026}).json()
    drawn_year3 = {pair["giver_id"] for pair in year3["pairs"]}
    assert valid_permutation(year3["pairs"], (set(ids_by_name.values()) | {frank["id"]}) - {ids_by_name["Eve"]})
    assert ids_by_name["Eve"] not in drawn_year3

    # ...but her year-2 assignment is still on record.
    year2_givers = {pair["giver_id"] for pair in client.get(f"/groups/{group_id}/assignments/2025").json()["pairs"]}
    assert ids_by_name["Eve"] in year2_givers

    # Year 4: Eve returns — re-adding her by name restores the SAME person.
    returned = client.post(f"/groups/{group_id}/members", json={"name": "Eve"}).json()
    assert returned["id"] == ids_by_name["Eve"]

    # The group page tells the whole story: 6 members all active again, and
    # a draw on record for every year.
    final = client.get(f"/groups/{group_id}").json()
    assert {member["name"]: member["active"] for member in final["members"]} == {
        name: True for name in ["Alice", "Bob", "Carol", "Dave", "Eve", "Frank"]
    }
    assert final["assignment_years"] == [2024, 2025, 2026]

    # The 2024 draw is scrapped from the records.
    assert client.delete(f"/groups/{group_id}/assignments/2024").status_code == 204
    assert client.get(f"/groups/{group_id}").json()["assignment_years"] == [2025, 2026]
