"""Guard against openapi.yaml drifting from the actual API.

The committed spec is generated (scripts/export_openapi.py); if this test
fails, run ``make openapi`` and commit the result.
"""

from pathlib import Path

import yaml

from secret_santa.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_committed_openapi_spec_matches_the_app() -> None:
    committed = yaml.safe_load((REPO_ROOT / "openapi.yaml").read_text())
    assert committed == create_app().openapi(), "openapi.yaml is stale — run `make openapi` and commit it"
