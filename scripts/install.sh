#!/usr/bin/env bash
#
# One-shot environment bootstrap for macOS / Linux.
# Idempotent: safe to re-run at any time.
#
# What it does:
#   1. Installs uv (fast Python package manager) if it is not already present.
#   2. Installs Python 3.12 via uv (no reliance on a system Python).
#   3. Creates the project-local virtual environment (.venv) and installs all
#      runtime + dev dependencies from the lockfile.
#
# SQLite requires no separate install: it ships with Python's standard library
# on both macOS and Linux.

set -euo pipefail

cd "$(dirname "$0")/.."

# --- 1. uv -------------------------------------------------------------------
if ! command -v uv >/dev/null 2>&1; then
    echo "==> uv not found, installing..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    # The installer drops uv into ~/.local/bin; make it visible to this shell.
    export PATH="$HOME/.local/bin:$PATH"
else
    echo "==> uv already installed: $(uv --version)"
fi

# --- 2. Python ---------------------------------------------------------------
echo "==> Ensuring Python 3.12 is available"
uv python install 3.12

# --- 3. Virtual environment + dependencies -----------------------------------
echo "==> Creating .venv and installing dependencies"
uv sync

# --- Done --------------------------------------------------------------------
cat <<'EOF'

Setup complete. Next steps:

  Run the API server:   uv run uvicorn secret_santa.main:app --reload
  Run the test suite:   uv run pytest

EOF
