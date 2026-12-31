# Verification — nockchain-migration

Run the local offline fixture suite from a clean checkout.

```bash
uv run --frozen --no-progress pytest -q
```

| Surface | Verified by |
| --- | --- |
| Local tests | The command above runs the locked pytest suite without a coverage threshold. |
| [CI tests](../.github/workflows/ci.yml) | `uv run --frozen --no-progress --with pytest-cov python -m pytest -q --cov=nockchain_migration --cov-branch --cov-fail-under=90` measures branch coverage and requires at least 90% total coverage. |
| Repository standard | `scripts/check_compliance.py --root .` from the docxology public repository standard tooling |
| Manuscript sources | every section listed in `docs/manuscript/config.yaml` exists, is non-empty, and contains no unresolved placeholders |
| Versioning | `uv run --frozen --no-progress pytest --noconftest -q tests/test_metadata.py` checks the [development and release metadata](guides/versioning-and-releases.md) without importing the application. |

## Expected results

All commands above pass from a clean checkout. Record exact command output when
changing results, figures, or manuscript claims.
