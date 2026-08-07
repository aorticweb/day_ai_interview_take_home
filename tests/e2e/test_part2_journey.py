"""End-to-end journey for Part 2 (the 3-year rule) through the real HTTP app
on a real (migrated) SQLite database.

The 4-member story exploits a neat combinatorial fact: with 4 people, the
identity plus two disjoint derangements leave exactly one candidate per giver,
so year 3's draw is fully forced — and year 4 (which may reuse year 1's pairs
again) is forced to be EXACTLY year 1's draw. That turns "the same Secret
Santa at most once every 3 years" into a deterministic assertion.
"""

from fastapi.testclient import TestClient

from tests.e2e.helpers import draw


def test_three_year_rule_cycles_after_the_window(client: TestClient) -> None:
    """Four grandparents draw for four consecutive years."""
    group = client.post(
        "/groups", json={"name": "grandparents", "member_names": ["June", "Frank", "Rose", "Walt"]}
    ).json()

    draws = {year: draw(client, group["id"], year) for year in (2024, 2025, 2026)}

    # No giver->receiver pairing repeats anywhere inside a 3-year window.
    assert draws[2025].isdisjoint(draws[2024])
    assert draws[2026].isdisjoint(draws[2024] | draws[2025])

    # Year 4 looks back only at years 2 and 3 — and with four people that
    # leaves exactly one legal draw: year 1's. The cycle provably restarts.
    assert draw(client, group["id"], 2027) == draws[2024]
