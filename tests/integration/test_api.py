"""Per-endpoint API tests via the FastAPI TestClient.

One section per endpoint: happy path plus every documented error status,
asserting the uniform error shape {"error": <class>, "detail": <message>}.
"""

from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

UNKNOWN_ID = str(uuid4())


def create_group(client: TestClient, names: list[str]) -> dict:
    response = client.post("/groups", json={"name": "family", "member_names": names})
    assert response.status_code == 201
    return response.json()


# --- GET /health --------------------------------------------------------------


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# --- POST /groups -------------------------------------------------------------


def test_create_group(client: TestClient) -> None:
    body = create_group(client, ["Alice", "Bob"])
    assert body["name"] == "family"
    assert [member["name"] for member in body["members"]] == ["Alice", "Bob"]
    assert all(member["active"] for member in body["members"])
    assert body["assignment_years"] == []


def test_create_group_with_duplicate_names(client: TestClient) -> None:
    response = client.post("/groups", json={"name": "family", "member_names": ["Alice", "Alice"]})
    assert response.status_code == 422
    assert response.json()["error"] == "DuplicateMemberName"
    assert "Alice" in response.json()["detail"]


# --- GET /groups/{id} ---------------------------------------------------------


def test_get_group(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    response = client.get(f"/groups/{group['id']}")
    assert response.status_code == 200
    assert response.json() == group  # no draws yet, so identical to creation response


def test_get_group_unknown(client: TestClient) -> None:
    response = client.get(f"/groups/{UNKNOWN_ID}")
    assert response.status_code == 404
    assert response.json()["error"] == "GroupNotFound"
    assert UNKNOWN_ID in response.json()["detail"]


# --- POST /groups/{id}/members ------------------------------------------------


def test_add_member(client: TestClient) -> None:
    group = create_group(client, ["Alice"])
    response = client.post(f"/groups/{group['id']}/members", json={"name": "Bob"})
    assert response.status_code == 201
    assert response.json()["name"] == "Bob"
    assert response.json()["active"] is True


def test_add_member_already_active(client: TestClient) -> None:
    group = create_group(client, ["Alice"])
    response = client.post(f"/groups/{group['id']}/members", json={"name": "Alice"})
    assert response.status_code == 409
    assert response.json()["error"] == "MemberAlreadyActive"


def test_add_member_unknown_group(client: TestClient) -> None:
    response = client.post(f"/groups/{UNKNOWN_ID}/members", json={"name": "Bob"})
    assert response.status_code == 404
    assert response.json()["error"] == "GroupNotFound"


def test_readding_removed_member_reactivates_the_same_person(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    alice = group["members"][0]
    assert client.delete(f"/groups/{group['id']}/members/{alice['id']}").status_code == 204

    response = client.post(f"/groups/{group['id']}/members", json={"name": "Alice"})
    assert response.status_code == 201
    assert response.json() == {"id": alice["id"], "name": "Alice", "active": True}


# --- DELETE /groups/{id}/members/{person_id} ----------------------------------


def test_remove_member(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    alice = group["members"][0]
    assert client.delete(f"/groups/{group['id']}/members/{alice['id']}").status_code == 204

    members = {m["name"]: m["active"] for m in client.get(f"/groups/{group['id']}").json()["members"]}
    assert members == {"Alice": False, "Bob": True}


def test_remove_member_unknown_person(client: TestClient) -> None:
    group = create_group(client, ["Alice"])
    response = client.delete(f"/groups/{group['id']}/members/{UNKNOWN_ID}")
    assert response.status_code == 404
    assert response.json()["error"] == "PersonNotFound"


# --- POST /groups/{id}/assignments --------------------------------------------


def test_draw_defaults_to_current_year(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob", "Carol"])
    response = client.post(f"/groups/{group['id']}/assignments")
    assert response.status_code == 200
    assert response.json()["year"] == datetime.now(timezone.utc).year


def test_draw_is_a_valid_permutation(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob", "Carol", "Dave"])
    member_ids = {member["id"] for member in group["members"]}

    pairs = client.post(f"/groups/{group['id']}/assignments", json={"year": 2026}).json()["pairs"]

    assert {pair["giver_id"] for pair in pairs} == member_ids
    assert {pair["receiver_id"] for pair in pairs} == member_ids
    assert all(pair["giver_id"] != pair["receiver_id"] for pair in pairs)


def test_draw_infeasible_with_too_few_members(client: TestClient) -> None:
    group = create_group(client, ["Alice"])
    response = client.post(f"/groups/{group['id']}/assignments", json={"year": 2026})
    assert response.status_code == 422
    assert response.json()["error"] == "InfeasibleAssignment"
    assert "at least 2" in response.json()["detail"]


def test_draw_unknown_group(client: TestClient) -> None:
    response = client.post(f"/groups/{UNKNOWN_ID}/assignments", json={"year": 2026})
    assert response.status_code == 404


# --- GET /groups/{id}/assignments/{year} --------------------------------------


def test_get_assignments_roundtrip(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob", "Carol"])
    drawn = client.post(f"/groups/{group['id']}/assignments", json={"year": 2026}).json()
    response = client.get(f"/groups/{group['id']}/assignments/2026")
    assert response.status_code == 200
    assert response.json() == drawn


def test_get_assignments_year_without_draw(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    response = client.get(f"/groups/{group['id']}/assignments/1999")
    assert response.status_code == 404
    assert response.json()["error"] == "AssignmentsNotFound"


# --- DELETE /groups/{id}/assignments/{year} -----------------------------------


def test_delete_assignments(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    client.post(f"/groups/{group['id']}/assignments", json={"year": 2026})
    assert client.delete(f"/groups/{group['id']}/assignments/2026").status_code == 204
    assert client.get(f"/groups/{group['id']}/assignments/2026").status_code == 404


def test_delete_assignments_year_without_draw(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    response = client.delete(f"/groups/{group['id']}/assignments/1999")
    assert response.status_code == 404
    assert response.json()["error"] == "AssignmentsNotFound"


# --- POST /groups/{id}/exclusions ---------------------------------------------


def test_create_exclusion_group(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob", "Carol"])
    alice, bob = group["members"][0], group["members"][1]

    response = client.post(
        f"/groups/{group['id']}/exclusions", json={"name": "smiths", "person_ids": [alice["id"], bob["id"]]}
    )
    assert response.status_code == 201
    assert response.json()["name"] == "smiths"
    assert sorted(response.json()["person_ids"]) == sorted([alice["id"], bob["id"]])

    # The group page shows only a count; the list endpoint has the details.
    assert client.get(f"/groups/{group['id']}").json()["exclusion_group_count"] == 1
    listed = client.get(f"/groups/{group['id']}/exclusions").json()
    assert [exclusion["name"] for exclusion in listed] == ["smiths"]


# --- GET /groups/{id}/exclusions/{exclusion_id} -------------------------------


def test_get_exclusion_group(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    ids = [member["id"] for member in group["members"]]
    created = client.post(f"/groups/{group['id']}/exclusions", json={"name": "smiths", "person_ids": ids}).json()

    response = client.get(f"/groups/{group['id']}/exclusions/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_exclusion_group_unknown(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    response = client.get(f"/groups/{group['id']}/exclusions/{UNKNOWN_ID}")
    assert response.status_code == 404
    assert response.json()["error"] == "ExclusionGroupNotFound"


# --- POST /groups/{id}/exclusions/{eid}/members -------------------------------


def test_add_person_to_exclusion_group(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob", "Carol"])
    alice, bob, carol = group["members"]
    created = client.post(
        f"/groups/{group['id']}/exclusions", json={"name": "smiths", "person_ids": [alice["id"], bob["id"]]}
    ).json()

    response = client.post(f"/groups/{group['id']}/exclusions/{created['id']}/members", json={"person_id": carol["id"]})
    assert response.status_code == 200
    assert sorted(response.json()["person_ids"]) == sorted([alice["id"], bob["id"], carol["id"]])


def test_add_person_already_in_exclusion_group(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    alice, bob = group["members"]
    created = client.post(
        f"/groups/{group['id']}/exclusions", json={"name": "smiths", "person_ids": [alice["id"], bob["id"]]}
    ).json()

    response = client.post(f"/groups/{group['id']}/exclusions/{created['id']}/members", json={"person_id": alice["id"]})
    assert response.status_code == 409
    assert response.json()["error"] == "PersonAlreadyInExclusionGroup"


def test_add_stranger_to_exclusion_group(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    alice, bob = group["members"]
    created = client.post(
        f"/groups/{group['id']}/exclusions", json={"name": "smiths", "person_ids": [alice["id"], bob["id"]]}
    ).json()

    response = client.post(f"/groups/{group['id']}/exclusions/{created['id']}/members", json={"person_id": UNKNOWN_ID})
    assert response.status_code == 404
    assert response.json()["error"] == "PersonNotFound"


# --- DELETE /groups/{id}/exclusions/{eid}/members/{person_id} -----------------


def test_remove_person_from_exclusion_group(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob", "Carol"])
    alice, bob, carol = group["members"]
    created = client.post(
        f"/groups/{group['id']}/exclusions",
        json={"name": "smiths", "person_ids": [alice["id"], bob["id"], carol["id"]]},
    ).json()

    response = client.delete(f"/groups/{group['id']}/exclusions/{created['id']}/members/{carol['id']}")
    assert response.status_code == 200
    assert sorted(response.json()["person_ids"]) == sorted([alice["id"], bob["id"]])


def test_remove_person_would_leave_too_few(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    alice, bob = group["members"]
    created = client.post(
        f"/groups/{group['id']}/exclusions", json={"name": "smiths", "person_ids": [alice["id"], bob["id"]]}
    ).json()

    response = client.delete(f"/groups/{group['id']}/exclusions/{created['id']}/members/{alice['id']}")
    assert response.status_code == 422
    assert response.json()["error"] == "InvalidExclusionGroup"


def test_remove_person_not_in_exclusion_group(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob", "Carol"])
    alice, bob, carol = group["members"]
    created = client.post(
        f"/groups/{group['id']}/exclusions", json={"name": "smiths", "person_ids": [alice["id"], bob["id"]]}
    ).json()

    response = client.delete(f"/groups/{group['id']}/exclusions/{created['id']}/members/{carol['id']}")
    assert response.status_code == 404
    assert response.json()["error"] == "PersonNotFound"


# --- group size limit ---------------------------------------------------------


def test_create_group_over_the_size_limit(client: TestClient, monkeypatch) -> None:
    import secret_santa.db.models as db_models

    monkeypatch.setattr(db_models, "MAX_GROUP_SIZE", 3)
    response = client.post("/groups", json={"name": "big", "member_names": ["A", "B", "C", "D"]})
    assert response.status_code == 422
    assert response.json()["error"] == "GroupSizeLimitExceeded"


def test_add_member_to_a_full_group(client: TestClient, monkeypatch) -> None:
    import secret_santa.db.models as db_models

    monkeypatch.setattr(db_models, "MAX_GROUP_SIZE", 2)
    group = create_group(client, ["Alice", "Bob"])

    response = client.post(f"/groups/{group['id']}/members", json={"name": "Carol"})
    assert response.status_code == 422
    assert response.json()["error"] == "GroupSizeLimitExceeded"

    # Reactivating a removed member never grows the roster, so it works even
    # when the group is at the cap.
    alice = group["members"][0]
    client.delete(f"/groups/{group['id']}/members/{alice['id']}")
    response = client.post(f"/groups/{group['id']}/members", json={"name": "Alice"})
    assert response.status_code == 201
    assert response.json()["id"] == alice["id"]


def test_create_exclusion_group_with_too_few_members(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    alice = group["members"][0]
    response = client.post(f"/groups/{group['id']}/exclusions", json={"name": "smiths", "person_ids": [alice["id"]]})
    assert response.status_code == 422
    assert response.json()["error"] == "InvalidExclusionGroup"


def test_create_exclusion_group_with_unknown_person(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob"])
    alice = group["members"][0]
    response = client.post(
        f"/groups/{group['id']}/exclusions", json={"name": "smiths", "person_ids": [alice["id"], UNKNOWN_ID]}
    )
    assert response.status_code == 404
    assert response.json()["error"] == "PersonNotFound"


def test_create_exclusion_group_unknown_group(client: TestClient) -> None:
    response = client.post(
        f"/groups/{UNKNOWN_ID}/exclusions", json={"name": "smiths", "person_ids": [str(uuid4()), str(uuid4())]}
    )
    assert response.status_code == 404
    assert response.json()["error"] == "GroupNotFound"


# --- draw constraints (parts 2 and 3) through the API -------------------------


def test_draws_never_repeat_a_pair_within_three_years(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob", "Carol", "Dave", "Eve"])

    pairs_by_year = {}
    for year in (2024, 2025, 2026):
        drawn = client.post(f"/groups/{group['id']}/assignments", json={"year": year}).json()
        pairs_by_year[year] = {(pair["giver_id"], pair["receiver_id"]) for pair in drawn["pairs"]}

    assert pairs_by_year[2025].isdisjoint(pairs_by_year[2024])
    assert pairs_by_year[2026].isdisjoint(pairs_by_year[2024] | pairs_by_year[2025])


def test_draw_never_pairs_excluded_members(client: TestClient) -> None:
    group = create_group(client, ["Alice", "Bob", "Carol", "Dave"])
    alice, bob = group["members"][0], group["members"][1]
    client.post(f"/groups/{group['id']}/exclusions", json={"name": "smiths", "person_ids": [alice["id"], bob["id"]]})

    # Redraw the same year repeatedly: the excluded pair must never appear.
    for _ in range(10):
        drawn = client.post(f"/groups/{group['id']}/assignments", json={"year": 2026}).json()
        pairs = {(pair["giver_id"], pair["receiver_id"]) for pair in drawn["pairs"]}
        assert (alice["id"], bob["id"]) not in pairs
        assert (bob["id"], alice["id"]) not in pairs
