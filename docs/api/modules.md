# Internal Python contracts

Use the [API index](README.md) for the operator entry points and external
wallet boundary. These modules support the scripts and offline tests.

| Module | Contract |
| --- | --- |
| [`cli`](../../src/nockchain_migration/cli.py) | `parse_balance_nicks` returns integer nicks from balance output (preferring `Balance (raw)`, using exact `Decimal` arithmetic for nocks, and accepting singular/plural units) or raises `WalletError` when it finds no recognized value. Phase functions coordinate environment checks, seed import, destination and backup, transaction preparation, confirmation, and final verification. A failed `tx-accepted` query is logged as a warning and does not abort remaining broadcasts. |
| [`wallet`](../../src/nockchain_migration/wallet.py) | A `Wallet` binds one workspace, executable, and optional endpoint. `run` returns cleaned stdout and never includes argument values in error messages. `import_seed` sends the phrase over stdin to the wallet's own prompt. `export_keys` returns a checked path. The caller owns the confirmation gate for `send_tx`. The wrapper checks that the workspace exists and that the transaction file exists before invoking the wallet. `tx_accepted` passes exactly one `--client` flag in endpoint mode. |
| [`sweep`](../../src/nockchain_migration/sweep.py) | `parse_sweep_output` returns `MigrationTx` records with a path, fee, and expected amount in nicks. With no recognized transaction in the text, it lists workspace transaction files with zeros standing in for missing values. `reconcile` checks migrated value against the known pre-migration balance minus fees with a default tolerance of one nick. `save_sweep_records` / `load_sweep_records` persist and validate the reconciled record sidecar, including the sweep destination, used by standalone broadcast and verification. |
| [`confirm`](../../src/nockchain_migration/confirm.py) | `address_groups` shows the review groups and flags short input. `confirm_destination` requires the matching first and last groups. `confirm` accepts an affirmative response only. Both confirmation functions accept a prompt callable for offline tests. |
| [`units`](../../src/nockchain_migration/units.py) | A nock is 65,536 nicks. Keep balances and fees in integer nicks for reconciliation. `nicks_to_nocks` returns a float for display, and `format_amount` shows whole nocks and the remaining nicks. |

A failed reconciliation stops the current sweep before the wizard can
continue to broadcast. Preserve that check and the per-transaction operator
gate when changing the scripts. Parser precision, sweep-summary drift, and
sidecar validation are tracked in the [maintenance backlog](../README.md#maintenance-backlog).

Run the [offline unit suite](../README.md#development-verification) for parsing,
reconciliation, confirmation, units, and adapter guardrail coverage.
