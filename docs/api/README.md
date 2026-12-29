# Nockchain migration interfaces

The project exposes two Python scripts for operators and Python helpers for
the migration workflow. The external boundary is the `nockchain-wallet`
subprocess, which selects its own public gRPC service by default. Use the
[operator walkthrough](../MIGRATION_HOW_TO.md) for the full sequence and
recovery procedures.

## Entry points

| Entry point | Inputs | Behavior |
| --- | --- | --- |
| [`scripts/migrate.py`](../../scripts/migrate.py) | A command and `--workspace`. Optional `--endpoint` selects a public gRPC override. | Dispatches `phase0`, `import`, `sweep`, `broadcast`, or `verify`. |
| [`scripts/migrate_wizard.py`](../../scripts/migrate_wizard.py) | `--workspace`, optional `--endpoint`, and an optional previously recorded `--destination`. | Prompts through the migration phases in one process and carries parsed sweep records into the per-transaction confirmation prompts. |

The phase driver accepts `--version` 0 or 1 for seed import and defaults to 0.
`import` can select the supplied `--master` after import. `sweep`,
`broadcast`, and `verify` require `--destination`, and `verify` also requires
`--master`. Both scripts offer `--help` for argument discovery without invoking
a wallet.

The wizard checks reconciliation before moving to broadcast. The standalone
`sweep` writes reconciled fee and amount records to `sweep-records.json` in the
workspace. A standalone `broadcast` reloads that record and refuses to proceed
when it is missing, stale relative to the `.tx` files, or fails reconciliation;
re-run the sweep if prompted. The operator workflow rechecks that the backup
exists and is nonempty before broadcast, requires the destination
character-group confirmation, and prompts for each transaction separately.
Standalone `verify` also requires that original record and the referenced
files. It checks the destination, the recorded migrated total against the
v1 balance, and a zero v0 balance. An invalid record, a balance mismatch
or a wallet failure returns a nonzero status. The operator still checks the
displayed notes and chain inclusion. Both verification paths attempt to
restore the v1 master after inspecting v0.
Treat wallet diagnostics from key-handling steps as sensitive.

## Wallet subprocess contract

The [wallet adapter](../../src/nockchain_migration/wallet.py) runs the external
command in the dedicated workspace. Unless overridden, the executable is
`nockchain-wallet` on PATH. The adapter passes a caller-supplied endpoint as a
public-client override, captures stdout and stderr, and strips ANSI escapes
from successful stdout. Its default subprocess timeout is 300 seconds.
Seed imports are sent to the wallet's own hidden prompt over stdin, never in
process arguments, and failure messages omit argument values. A missing
workspace, missing binary, timed-out call, or nonzero wallet exit becomes
`WalletError` with a message that distinguishes the cause.

| External surface | Workspace or result |
| --- | --- |
| Master, note, and balance queries | Return wallet CLI text. The balance parser normalizes supported units to integer nicks. |
| Key handling and active master selection | Affect local wallet state. Backup validation checks for a nonempty `keys.export` in the workspace. |
| Sweep and transaction inspection | A sweep leaves signed `txs/*.tx` for operator review. Inspection displays transaction data. |
| Submission and acceptance | Submission goes through the gated operator workflow. The acceptance query returns a provisional boolean indication. Use the walkthrough's closeout checks for canonical-chain inclusion. |

See [internal modules](modules.md) for Python return values and the boundaries
between the phase driver, adapter, and offline helpers.
