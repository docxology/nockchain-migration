# Standalone guide

Requires Python 3.15.2 (`.python-version`) and `uv`.

```bash
uv run --frozen --with pytest-cov python -m pytest -q --cov=nockchain_migration --cov-branch --cov-fail-under=90
```

The operator walkthrough is in [docs/MIGRATION_HOW_TO.md](docs/MIGRATION_HOW_TO.md) and the manuscript guide in [docs/manuscript/README.md](docs/manuscript/README.md). No wallet binary or network access is required for the test suite.
