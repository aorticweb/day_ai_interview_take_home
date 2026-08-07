# Run `make help` (or just `make`) for a summary.

SRC_DIRS := scripts

.DEFAULT_GOAL := help

.PHONY: help install format lint clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Bootstrap the environment (uv, Python 3.12, .venv, dependencies)
	bash scripts/install.sh

format: ## Format code with black + isort
	uv run black $(SRC_DIRS)
	uv run isort $(SRC_DIRS)

lint: ## Lint: flake8 + black/isort in check-only mode
	uv run flake8 $(SRC_DIRS)
	uv run black --check $(SRC_DIRS)
	uv run isort --check-only $(SRC_DIRS)

clean: ## Remove caches, local databases, and the virtualenv
	rm -rf .pytest_cache .venv
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -f secret_santa.db secret_santa.db-journal secret_santa.db-wal secret_santa.db-shm
