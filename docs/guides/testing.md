# Testing

CI runs the locked offline test suite with `uv run --frozen --no-progress pytest -q`.

Run the local test checks with:

```bash
uv run --frozen --no-progress pytest -q
```

Keep tests deterministic, offline, and based on real files or crafted temporary fixtures.
