# Verification — nockchain-migration

Run these checks from a clean checkout:

```bash
uv run --frozen --no-progress pytest -q
```

| Surface | Verified by |
| --- | --- |
| Tests | CI runs the locked offline test suite with `uv run --frozen --no-progress pytest -q`. |
| Repository standard | `scripts/check_compliance.py --root .` from the docxology public repository standard tooling |
| Manuscript sources | every section listed in `docs/manuscript/config.yaml` exists, is non-empty, and contains no unresolved placeholders |
| Versioning | version `0.1.0` is aligned across `pyproject.toml`, `CITATION.cff`, `CHANGELOG.md`, and package metadata where present |

## Expected results

All commands above pass from a clean checkout. Record exact command output when
changing results, figures, or manuscript claims.
