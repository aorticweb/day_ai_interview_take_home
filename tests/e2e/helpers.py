"""Shared helpers for the end-to-end journeys."""

from fastapi.testclient import TestClient


def draw(client: TestClient, group_id: str, year: int) -> set[tuple[str, str]]:
    """Run the draw for a year and return it as a set of (giver, receiver) pairs."""
    response = client.post(f"/groups/{group_id}/assignments", json={"year": year})
    assert response.status_code == 200, response.text
    return {(pair["giver_id"], pair["receiver_id"]) for pair in response.json()["pairs"]}
