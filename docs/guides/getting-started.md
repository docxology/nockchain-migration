# Getting started

Operator-gated wizard and tooling that implements the Nockchain legacy v0 → v1 P2PKH wallet migration runbook as executable phases.

## Install and run local checks

```bash
uv sync --frozen
```

## Verification

```bash
uv run --frozen --no-progress pytest -q
```

Inspect [../verification.md](../verification.md) for what each check proves and
[../repository-standard.md](../repository-standard.md) for the repository
contract. See [../README.md](../README.md) for the documentation front door.
