.DEFAULT_GOAL := help

.PHONY: help test lint format-check mypy docs build check ruff cov proto \
	deps-upgrade bump

UV_TEST = uv run --locked --group test --all-extras
UV_DEV = uv run --locked --group dev --all-extras
PART ?= patch

help: ## Show available local quality and packaging targets
	@grep -E '^[a-zA-Z0-9_-]+:.*## ' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*## "}; {printf "%-16s %s\n", $$1, $$2}'

test: ## Run pytest with the CI coverage reports and threshold
	$(UV_TEST) pytest --cov=gnmi --cov-report=term-missing --cov-report=xml --cov-fail-under=90 tests/

lint: ## Run Ruff lint checks
	$(UV_TEST) ruff check .

format-check: ## Check formatting with Ruff
	$(UV_TEST) ruff format --check .

mypy: ## Run mypy
	$(UV_DEV) mypy .

docs: ## Build Sphinx documentation with warnings treated as errors
	$(UV_DEV) sphinx-build -W -b html docs docs/_build/html

build: ## Build distributions, check metadata, and install the wheel in a clean environment
	uv build
	uvx --from twine twine check dist/*
	@set -eu; \
	temporary_dir=$$(mktemp -d); \
	trap 'rm -rf "$$temporary_dir"' EXIT; \
	uv venv "$$temporary_dir/venv"; \
	uv pip install --python "$$temporary_dir/venv/bin/python" dist/*.whl; \
	"$$temporary_dir/venv/bin/python" -c "import gnmi; print(gnmi.__version__)"

check: lint format-check mypy test docs build ## Run all local CI checks

# Backward-compatible aliases for the previous target names.
ruff: lint format-check ## Run Ruff lint and format checks

cov: test ## Run the CI coverage test command

proto: ## Regenerate gNMI protobuf modules
	$(UV_DEV) sh scripts/genprotos.sh

bump: ## Bump package version (default patch; set PART=minor or PART=major)
	@case "$(PART)" in \
	  patch|minor|major) ;; \
	  *) echo "PART must be patch, minor, or major (got '$(PART)')" >&2; exit 2 ;; \
	esac
	@echo "Bumping version..."
	uv version --bump "$(PART)"

	@echo "Updating uv.lock..."
	uv lock

	@echo "Version updated. Commit these changes on your PR branch. Tag the merged commit to start a release."

deps-upgrade: ## Upgrade all dependencies, or one with PACKAGE=name; sync the dev environment
	@if [ -n "$(strip $(PACKAGE))" ]; then \
	  uv lock --upgrade-package "$(strip $(PACKAGE))"; \
	else \
	  uv lock --upgrade; \
	fi
	uv sync --locked --group dev --all-extras
