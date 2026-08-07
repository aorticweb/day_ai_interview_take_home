"""Export the application's OpenAPI schema to openapi.yaml at the repo root.

The committed file is a generated artifact — regenerate it with
``make openapi`` whenever the API changes. A test
(tests/integration/test_openapi_sync.py) fails if it drifts from the code.
"""

from pathlib import Path

import yaml

from secret_santa.main import create_app

OUTPUT = Path(__file__).resolve().parents[1] / "openapi.yaml"


def main() -> None:
    spec = create_app().openapi()
    OUTPUT.write_text(yaml.safe_dump(spec, sort_keys=False, allow_unicode=True))
    print(f"wrote {OUTPUT}")


if __name__ == "__main__":
    main()
