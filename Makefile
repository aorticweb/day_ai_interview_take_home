# Run `make help` (or just `make`) for a summary.

SRC_DIRS := src tests migrations scripts

.DEFAULT_GOAL := help

.PHONY: help install run test format lint check migrate migration openapi client scenario clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Bootstrap the environment (uv, Python 3.12, .venv, dependencies)
	bash scripts/install.sh

run: ## Start the API server with auto-reload
	uv run uvicorn secret_santa.main:app --reload

test: ## Run the test suite (fails under 95% line coverage)
	uv run pytest --cov=secret_santa --cov-report=term-missing --cov-fail-under=95

format: ## Format code with black + isort
	uv run black $(SRC_DIRS)
	uv run isort $(SRC_DIRS)

lint: ## Lint: flake8 + black/isort in check-only mode
	uv run flake8 $(SRC_DIRS)
	uv run black --check $(SRC_DIRS)
	uv run isort --check-only $(SRC_DIRS)

check: lint test ## Lint then run tests (what CI would run)

openapi: ## Regenerate openapi.yaml from the app
	uv run python scripts/export_openapi.py

client: openapi ## Regenerate the Python API client from the OpenAPI spec
	uvx openapi-python-client generate --path openapi.yaml --output-path clients/python --overwrite --meta uv
	uv sync

scenario: ## Run the live-server scenario script (needs `make run` in another terminal)
	uv run python scripts/scenario.py

migrate: ## Apply all pending DB migrations (alembic upgrade head)
	uv run alembic upgrade head

migration: ## Autogenerate a new migration: make migration m="add foo table"
	@test -n "$(m)" || (echo 'usage: make migration m="describe the change"' && exit 1)
	uv run alembic revision --autogenerate -m "$(m)"

clean: ## Remove caches, local databases, and the virtualenv
	rm -rf .pytest_cache .venv
	rm -f .coverage
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -f secret_santa.db secret_santa.db-journal secret_santa.db-wal secret_santa.db-shm
