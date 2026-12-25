# TODO

## Workflowz review — 2026-11-10

- [x] **WF-1 (P1)** Pin `.python-version` to a concrete patch release.
  - Outcome: `uv run python --version` resolves without uv fetching/interpreting a bare minor.
  - Evidence: `.python-version:1` contained `3.15`; `pyproject.toml:5` allows `>=3.11`.
  - Resolution: `.python-version:1` now pins `3.15.2`, matching the offline environment and the documented prerequisite.

- [x] **WF-2 (P1)** Replace float arithmetic in `parse_balance_nicks` with integer/Decimal math.
  - Outcome: balances with nock components whose product with 65,536 exceeds 2^53 no longer risk rounding error; reconciliation gate cannot be silently fooled.
  - Resolution: `src/nockchain_migration/cli.py:36-59` now uses `Decimal`, prefers `Balance (raw)`, and matches singular/plural units. Regression tests cover singular units, raw precedence, and a value above 2^53.

- [x] **WF-3 (P1)** Replace float arithmetic in `sweep._field_nicks` for nock-suffixed values.
  - Outcome: per-signer `fee: N nocks M nicks` lines convert exactly; reconciliation sum is precise.
  - Resolution: `src/nockchain_migration/sweep.py:55-67` uses `Decimal` for nock-suffixed values; the existing sweep parser tests cover combined and bare-nick formats.

- [x] **WF-4 (P0)** `scripts/migrate.py broadcast` must not call `phase_5_broadcast` with zero-amount fallback records.
  - Outcome: operator's per-tx confirm prompt shows the real fee and migrated amount; the informed-consent gate is meaningful.
  - Resolution: `sweep` writes `sweep-records.json` (sidecar version 2) with the sweep destination; `broadcast` reloads it, rejects missing/stale/unreconciled records and a mismatched `--destination` before any `send_tx` (`scripts/migrate.py:60-77`, `src/nockchain_migration/sweep.py:117-219`).

- [x] **WF-5 (P2)** Reconcile README Python prerequisite with `.python-version`.
  - Outcome: docs and pin agree; new contributors are not told 3.11 is sufficient when the pin requests 3.15.
  - Resolution: `.python-version:1` pins `3.15.2`; `README.md:15-18` documents the prerequisite and `docs/README.md:35-38` matches the pin.

- [x] **WF-6 (P3)** Drop the redundant `sys.path` insertion and dynamic `__import__("pathlib")` in `tests/test_migration.py`.
  - Outcome: single source of path bootstrap in `tests/conftest.py`; test file imports `migrate_wizard` without re-prepending `scripts/`.
  - Resolution: path bootstrap now lives in `tests/conftest.py:4-5`; `tests/test_migration.py:5-7` no longer mutates `sys.path`.
