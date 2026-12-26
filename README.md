# nockchain — legacy v0 → v1 wallet migration

Open-source, operator-gated tooling that implements the Nockchain legacy v0 → v1
P2PKH wallet migration runbook as executable phases.

Every transaction broadcast requires an explicit operator confirmation for that
transaction. The [operator walkthrough](docs/MIGRATION_HOW_TO.md) describes the
gates and the failure playbook.

![Nockchain migration architecture overview](docs/assets/architecture-overview.svg)

Start with the [documentation index](docs/README.md) for the runbook, code map,
test command, and [manuscript source and build instructions](docs/manuscript/README.md).

## Prerequisites

Python 3.15.2 (pinned in `.python-version`) and `uv`. Run the locked offline
test suite with `uv run --frozen --no-progress pytest -q`.

## License and citation

This repository is released under the [MIT License](LICENSE). Cite the migration tooling using [CITATION.cff](CITATION.cff).
