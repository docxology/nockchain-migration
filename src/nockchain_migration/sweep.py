"""Sweep output parsing and reconciliation (runbook Phase 4 exit criteria).

`migrate-v0-notes` prints a signer-by-signer summary with the saved tx path,
fee, and expected migrated amount, and saves one ./txs/<name>.tx per
spend-capable signer bucket. This module parses that output and reconciles
the expected migration total against the pre-migration v0 balance minus fees.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from .units import NICKS_PER_NOCK

# Real v0.1.15 per-signer block format (fields are bare nicks, no unit):
#   master
#   - signer address: <b58>
#   - selected notes: 2
#   - selected total: 8000000000
#   - fee: 466944
#   - migrated amount: 7999533056
#   - tx path: txs/<name>.tx
# Also accept unit-suffixed variants ('fee: 7 nocks 8192 nicks').
_BLOCK = re.compile(r"(?m)^(?=\s*-\s*signer address:)")
_TX_PATH = re.compile(r"^\s*-\s*tx path:\s*(\S+\.tx)\s*$", re.M)
_FEE_COMBINED = re.compile(
    r"^\s*-\s*fee:\s*([0-9]+)\s*nocks?\s+([0-9]+)\s*nicks\s*$", re.M
)
_FEE = re.compile(
    r"^\s*-\s*fee:\s*([0-9]+(?:\.[0-9]+)?)\s*(nocks?|nicks)?\s*$", re.M
)
_AMOUNT_COMBINED = re.compile(
    r"^\s*-\s*(?:migrated amount|expected migrated amount):\s*"
    r"([0-9]+)\s*nocks?\s+([0-9]+)\s*nicks\s*$",
    re.M,
)
_AMOUNT = re.compile(
    r"^\s*-\s*(?:migrated amount|expected migrated amount):\s*"
    r"([0-9]+(?:\.[0-9]+)?)\s*(nocks?|nicks)?\s*$",
    re.M,
)


@dataclass(frozen=True)
class MigrationTx:
    tx_path: Path
    fee_nicks: int
    expected_nicks: int


def _field_nicks(combined: re.Pattern[str], plain: re.Pattern[str],
                 block: str) -> int:
    m = combined.search(block)
    if m:  # 'N nocks M nicks'
        return int(m.group(1)) * NICKS_PER_NOCK + int(m.group(2))
    m = plain.search(block)
    if not m:
        return 0
    value, unit = m.group(1), m.group(2)
    if unit and unit.startswith("nock"):
        nocks = Decimal(value) * NICKS_PER_NOCK
        return int(nocks.to_integral_value(rounding=ROUND_HALF_UP))
    return int(value)  # bare nicks (real v0.1.15 format) or explicit nicks


def _parse_block(block: str, txs_dir: Path) -> MigrationTx | None:
    tx_m = _TX_PATH.search(block)
    if not tx_m:
        return None
    name = Path(tx_m.group(1)).name
    return MigrationTx(
        txs_dir / name,
        _field_nicks(_FEE_COMBINED, _FEE, block),
        _field_nicks(_AMOUNT_COMBINED, _AMOUNT, block),
    )


def parse_sweep_output(text: str, txs_dir: Path) -> list[MigrationTx]:
    """Extract per-signer tx records from migrate-v0-notes output.

    On summary-format drift (no .tx paths found), falls back to files present
    in txs_dir with zero fees; reconciliation then fails loudly — intentional.
    """
    records = []
    for block in _BLOCK.split(text):
        rec = _parse_block(block, txs_dir)
        if rec:
            records.append(rec)
    if not records:
        records = [
            MigrationTx(p, 0, 0) for p in sorted(txs_dir.glob("*.tx"))
        ]
    return records


def reconcile(
    records: list[MigrationTx], pre_v0_balance_nicks: int, tolerance_nicks: int = 1
) -> bool:
    """Sum of expected migrated amounts ≈ pre-migration balance minus fees."""
    total_fees = sum(r.fee_nicks for r in records)
    total_migrated = sum(r.expected_nicks for r in records)
    expected = pre_v0_balance_nicks - total_fees
    return abs(total_migrated - expected) <= tolerance_nicks


SIDECAR_NAME = "sweep-records.json"


class SweepRecordError(RuntimeError):
    pass


def save_sweep_records(manifest_path: Path, records: list[MigrationTx],
                       pre_v0_balance_nicks: int,
                       destination: str) -> Path:
    """Persist reconciled sweep records so standalone broadcast can reuse them.

    The destination is bound into the sidecar so a later broadcast cannot
    confirm a different address than the one the signed transactions pay.
    """
    if not destination:
        raise SweepRecordError("sweep destination is required")
    payload: dict = {
        "version": 2,
        "destination": destination,
        "pre_v0_balance_nicks": pre_v0_balance_nicks,
        "records": [],
    }
    for record in records:
        if not record.tx_path.exists():
            raise SweepRecordError(f"missing tx file: {record.tx_path}")
        stat = record.tx_path.stat()
        payload["records"].append({
            "tx_name": record.tx_path.name,
            "fee_nicks": record.fee_nicks,
            "expected_nicks": record.expected_nicks,
            "size": stat.st_size,
            "mtime_ns": stat.st_mtime_ns,
        })
    manifest_path.write_text(json.dumps(payload, indent=2) + "\n")
    return manifest_path


def load_sweep_records(manifest_path: Path, txs_dir: Path,
                       expected_destination: str | None = None
                       ) -> list[MigrationTx]:
    """Load sidecar records, refusing missing/stale/unreconciled state.

    When ``expected_destination`` is supplied (broadcast or verify), the
    recorded sweep destination must match it exactly.
    """
    if not manifest_path.exists():
        raise SweepRecordError(
            "no sweep record found — run `migrate.py sweep` first"
        )
    try:
        payload = json.loads(manifest_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise SweepRecordError(f"cannot read sweep record: {exc}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
        raise SweepRecordError("malformed sweep record")
    if payload.get("version") != 2:
        raise SweepRecordError(
            "unsupported sweep record version — re-run sweep"
        )
    destination = payload.get("destination")
    if not isinstance(destination, str) or not destination:
        raise SweepRecordError(
            "malformed sweep record: missing destination — re-run sweep"
        )
    if expected_destination is not None and expected_destination != destination:
        raise SweepRecordError(
            f"sweep destination mismatch: sweep recorded {destination}, "
            f"but received {expected_destination} — re-run sweep"
        )
    records: list[MigrationTx] = []
    for item in payload.get("records", []):
        try:
            name = str(item["tx_name"])
            fee_nicks = int(item["fee_nicks"])
            expected_nicks = int(item["expected_nicks"])
            size = int(item["size"])
            mtime_ns = int(item["mtime_ns"])
        except (KeyError, TypeError, ValueError) as exc:
            raise SweepRecordError(f"malformed sweep record: {exc}") from exc
        path = txs_dir / name
        if not path.exists():
            raise SweepRecordError(
                f"sweep record is stale: missing {name} — re-run sweep"
            )
        stat = path.stat()
        if stat.st_size != size or stat.st_mtime_ns != mtime_ns:
            raise SweepRecordError(
                f"sweep record is stale: {name} changed — re-run sweep"
            )
        records.append(MigrationTx(path, fee_nicks, expected_nicks))
    if not records:
        raise SweepRecordError(
            "sweep record contains no transactions — re-run sweep"
        )
    try:
        pre_v0_balance_nicks = int(payload["pre_v0_balance_nicks"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SweepRecordError(f"malformed sweep record: {exc}") from exc
    if pre_v0_balance_nicks < 0 or not reconcile(
            records, pre_v0_balance_nicks):
        raise SweepRecordError(
            "sweep record failed reconciliation — re-run sweep"
        )
    return records


def summary_table(records: list[MigrationTx]) -> str:
    """Operator-facing per-tx summary (nicks; use units.format_amount to render)."""
    lines = [f"{'tx':<40} {'fee (nicks)':>12} {'expected (nicks)':>18}"]
    for r in records:
        lines.append(f"{r.tx_path.name:<40} {r.fee_nicks:>12} {r.expected_nicks:>18}")
    total_fees = sum(r.fee_nicks for r in records)
    total = sum(r.expected_nicks for r in records)
    lines.append(f"{'TOTAL':<40} {total_fees:>12} {total:>18}")
    return "\n".join(lines)
