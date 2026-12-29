"""Tests for pure migration logic. No wallet binary, no network, no mocks of
the wallet itself — the wrapper is thin and gated by construction."""

import json
from pathlib import Path

import pytest

from nockchain_migration.confirm import address_groups, confirm, confirm_destination
from nockchain_migration.sweep import (
    MigrationTx, SweepRecordError, load_sweep_records, parse_sweep_output,
    reconcile, save_sweep_records, summary_table)
from nockchain_migration.units import NICKS_PER_NOCK, format_amount, nicks_to_nocks
from nockchain_migration.wallet import Wallet, WalletError


# ── units ────────────────────────────────────────────────────────────────
def test_nicks_to_nocks():
    assert nicks_to_nocks(NICKS_PER_NOCK) == 1.0
    assert nicks_to_nocks(0) == 0.0
    with pytest.raises(ValueError):
        nicks_to_nocks(-1)


def test_format_amount_whole_and_remainder():
    assert format_amount(NICKS_PER_NOCK) == "1 nock"
    assert format_amount(2 * NICKS_PER_NOCK) == "2 nocks"
    out = format_amount(NICKS_PER_NOCK + 5)
    assert "1 nocks + 5 nicks" in out


# ── destination discipline ───────────────────────────────────────────────
ADDR = "3uPqrs9wXyZ1abcdefgh"


def test_address_groups():
    assert address_groups(ADDR) == "3uPq...efgh"


def test_confirm_destination_requires_exact_groups():
    inputs = iter(["3uPq efgh"])
    assert confirm_destination(ADDR, prompt=lambda _: next(inputs))
    inputs = iter(["3uPq efgX"])
    assert not confirm_destination(ADDR, prompt=lambda _: next(inputs))
    inputs = iter(["3uPqefgh"])  # missing separator is a fail — be strict
    assert not confirm_destination(ADDR, prompt=lambda _: next(inputs))


def test_confirm_gate_yes_only():
    assert confirm("go?", prompt_fn=lambda _: "yes")
    assert confirm("go?", prompt_fn=lambda _: "y")
    assert not confirm("go?", prompt_fn=lambda _: "y es")
    assert not confirm("go?", prompt_fn=lambda _: "")


# ── sweep parsing / reconciliation ───────────────────────────────────────
SWEEP_OUTPUT = """\
V0 Migration Sweep
- destination: DEMOaKtE18rsN7px6cCxccTG9t81MS3Xf8FXVVnjvYsdp7FWRWJSBjV
- active signing keys examined: 1
- migration txs created: 1

master
- signer address: EXAMPLemasterBase58Address111111111111111111111111111111111111111
- signer version: 0
- selected notes: 2
- selected total: 8000000000
- result: created
- fee: 466944
- migrated amount: 7999533056
- tx path: txs/DEMOtxExample1111111111111111111111111111111111111.tx
- submit with: nockchain-wallet send-tx "txs/DEMOtxExample1111111111111111111111111111111111111.tx"

master
- signer address: EXAMPLechildAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
- signer version: 0
- selected notes: 1
- selected total: 100
- result: created
- fee: 7 nocks 8192 nicks
- migrated amount: 0 nocks 90 nicks
- tx path: txs/childB.tx
"""


def test_parse_sweep_output_extracts_buckets(tmp_path: Path):
    records = parse_sweep_output(SWEEP_OUTPUT, tmp_path / "txs")
    names = [r.tx_path.name for r in records]
    assert names == [
        "DEMOtxExample1111111111111111111111111111111111111.tx",
        "childB.tx",
    ]
    assert records[0].fee_nicks == 466944
    assert records[0].expected_nicks == 7999533056
    assert records[1].fee_nicks == 7 * NICKS_PER_NOCK + 8192
    assert records[1].expected_nicks == 90


def test_reconcile_real_run_numbers():
    records = parse_sweep_output(SWEEP_OUTPUT, Path("/tmp"))
    # 7999533056 + 90 migrated; fees 466944 + 466944 (7 nocks 8192 nicks each)
    total = 7999533056 + 90 + 2 * 466944
    assert reconcile(records, pre_v0_balance_nicks=total)
    assert not reconcile(records, pre_v0_balance_nicks=8000000000)


def test_parse_sweep_output_falls_back_to_txs_dir(tmp_path: Path):
    txs = tmp_path / "txs"
    txs.mkdir()
    (txs / "only.tx").write_text("x")
    records = parse_sweep_output("format drift, nothing parsed", txs)
    assert [r.tx_path.name for r in records] == ["only.tx"]
    assert records[0].fee_nicks == 0 and records[0].expected_nicks == 0


def test_reconcile_balance_minus_fees():
    a = MigrationTx(Path("a.tx"), fee_nicks=500, expected_nicks=1000)
    b = MigrationTx(Path("b.tx"), fee_nicks=250, expected_nicks=250)
    assert reconcile([a, b], pre_v0_balance_nicks=2000)
    assert not reconcile([a, b], pre_v0_balance_nicks=1900)


def test_summary_table_totals():
    r = MigrationTx(Path("a.tx"), fee_nicks=NICKS_PER_NOCK,
                    expected_nicks=10 * NICKS_PER_NOCK)
    table = summary_table([r])
    assert "TOTAL" in table
    assert str(10 * NICKS_PER_NOCK) in table


# ── wallet wrapper guardrails ────────────────────────────────────────────
def test_send_tx_refuses_missing_file(tmp_path):
    w = Wallet(workspace=tmp_path)
    with pytest.raises(WalletError, match="missing tx file"):
        w.send_tx(tmp_path / "nope.tx")


def test_export_keys_requires_nonempty(tmp_path, monkeypatch):
    w = Wallet(workspace=tmp_path)
    # export-keys "succeeds" but writes nothing -> must raise.
    monkeypatch.setattr(Wallet, "run", lambda self, *a, **k: "")
    with pytest.raises(WalletError, match="non-empty"):
        w.export_keys()


def test_run_reports_missing_binary(tmp_path):
    w = Wallet(workspace=tmp_path, binary="definitely-not-on-path-xyz")
    with pytest.raises(WalletError, match="not on PATH"):
        w.list_notes()


# ── wizard address extraction ────────────────────────────────────────────
def test_addresses_extractor_filters_base58():
    from migrate_wizard import addresses

    addr = "3uPqrs9wXyZ1abcdefghijKmnopQRStuv"
    zprv = "zprv" + "1" * 100
    tx_id = "9" * 64
    out = f"Master 1: {addr}\nzprv: {zprv}\ntx id: {tx_id}\nnote: 12nicks"
    got = addresses(out)
    assert got == [addr]
    assert zprv not in got
    assert tx_id not in got


# ── balance parsing (regression: nocks+nicks components must sum) ───────
def test_parse_balance_nocks_plus_nicks():
    from nockchain_migration.cli import parse_balance_nicks

    real = """Wallet Balance
Wallet balance from block DEMOBLOCK1 at height 142.733
- Wallet Version: %8
- Number of Notes: 2
- Balance: 122070 nocks 30880 nicks
- Balance (raw): 8000010400 nicks"""
    assert parse_balance_nicks(real) == 8000010400
    assert parse_balance_nicks("Balance: 1 nocks 100 nicks") == 65636
    assert parse_balance_nicks("Balance: 1.5 nocks 0 nicks") == 98304
    assert parse_balance_nicks("Balance: 0 nicks") == 0
    assert parse_balance_nicks("Balance (raw): 8000010400 nicks") == 8000010400


def test_parse_balance_singular_units_and_raw_precedence():
    from nockchain_migration.cli import parse_balance_nicks

    assert parse_balance_nicks("Balance: 1 nock 0 nicks") == 65536
    assert parse_balance_nicks("Balance: 1 nock") == 65536
    assert parse_balance_nicks("Balance: 1 nocks 1 nick") == 65537
    # The raw line is the exact total; never add it to the nock line.
    assert parse_balance_nicks(
        "Balance: 5 nocks\nBalance (raw): 327680 nicks") == 327680


def test_parse_balance_large_value_is_exact():
    from nockchain_migration.cli import parse_balance_nicks

    nocks = 137438953473
    assert parse_balance_nicks(f"Balance: {nocks} nocks 1 nicks") == (
        nocks * NICKS_PER_NOCK + 1)


# ── seed handling (no argv, no leak in errors) ───────────────────────────
def test_import_seed_passes_phrase_over_stdin_not_argv(tmp_path, monkeypatch):
    from nockchain_migration import cli

    calls = []

    def fake_run(self, *args, **kwargs):
        calls.append((args, kwargs))
        return ""

    monkeypatch.setattr(Wallet, "run", fake_run)
    monkeypatch.setattr(cli, "prompt_seed_phrase", lambda: "FAKE-SEED-PHRASE")
    cli.phase_2_import_seed(Wallet(workspace=tmp_path), version=0)

    args, kwargs = calls[0]
    assert "import-keys" in args and "--seedphrase" in args
    assert "FAKE-SEED-PHRASE" not in " ".join(args)
    assert kwargs["input_text"] == "FAKE-SEED-PHRASE\n"


def test_import_seed_error_redacts_phrase(tmp_path, monkeypatch):
    def fake_run(self, *args, **kwargs):
        raise WalletError("import-keys failed (1):\nFAKE-SEED-PHRASE leaked")

    monkeypatch.setattr(Wallet, "run", fake_run)
    wallet = Wallet(workspace=tmp_path)
    with pytest.raises(WalletError) as exc:
        wallet.import_seed("FAKE-SEED-PHRASE", 0)
    assert "FAKE-SEED-PHRASE" not in str(exc.value)
    assert "[REDACTED]" in str(exc.value)


def test_run_error_omits_argument_values(tmp_path, monkeypatch):
    import subprocess

    def fake_run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 1, "", "boom")

    monkeypatch.setattr(subprocess, "run", fake_run)
    wallet = Wallet(workspace=tmp_path)
    with pytest.raises(WalletError, match="import-keys failed") as exc:
        wallet.run("import-keys", "TOPSECRET-VALUE")
    assert "TOPSECRET-VALUE" not in str(exc.value)


# ── standalone broadcast sidecar and gates ───────────────────────────────
def _write_tx(txs: Path, name: str = "a.tx") -> Path:
    txs.mkdir(parents=True, exist_ok=True)
    path = txs / name
    path.write_text("tx")
    return path


def test_sweep_sidecar_roundtrip(tmp_path):
    txs = tmp_path / "txs"
    tx = _write_tx(txs)
    records = [MigrationTx(tx, fee_nicks=500, expected_nicks=1000)]
    manifest = tmp_path / "sweep-records.json"
    save_sweep_records(manifest, records, 1500, destination=ADDR)
    assert load_sweep_records(manifest, txs) == records


def test_sweep_sidecar_binds_destination(tmp_path):
    txs = tmp_path / "txs"
    tx = _write_tx(txs)
    manifest = tmp_path / "sweep-records.json"
    save_sweep_records(
        manifest, [MigrationTx(tx, 500, 1000)], 1500, destination=ADDR)
    payload = json.loads(manifest.read_text())
    assert payload["version"] == 2
    assert payload["destination"] == ADDR
    assert load_sweep_records(manifest, txs, expected_destination=ADDR)
    other = "3uPqrs9wXyZ1abcdefghijKmnopQRSxyz"
    with pytest.raises(SweepRecordError, match="re-run sweep"):
        load_sweep_records(manifest, txs, expected_destination=other)


def test_sweep_sidecar_missing_refuses(tmp_path):
    txs = tmp_path / "txs"
    txs.mkdir()
    with pytest.raises(SweepRecordError, match="run `migrate.py sweep` first"):
        load_sweep_records(tmp_path / "sweep-records.json", txs)


def test_sweep_sidecar_stale_after_tx_change(tmp_path):
    txs = tmp_path / "txs"
    tx = _write_tx(txs)
    manifest = tmp_path / "sweep-records.json"
    save_sweep_records(
        manifest, [MigrationTx(tx, 500, 1000)], 1500, destination=ADDR)
    tx.write_text("changed-and-longer")
    with pytest.raises(SweepRecordError, match="stale"):
        load_sweep_records(manifest, txs)


def test_migrate_broadcast_refuses_missing_sweep_record(tmp_path, capsys,
                                                        monkeypatch):
    import migrate

    def fail_run(self, *args, **kwargs):
        raise AssertionError("wallet must not be invoked")

    monkeypatch.setattr(Wallet, "run", fail_run)
    rc = migrate.main(
        ["broadcast", "--workspace", str(tmp_path), "--destination", ADDR])
    assert rc == 2
    assert "run `migrate.py sweep` first" in capsys.readouterr().err


def test_migrate_broadcast_refuses_mismatched_destination(tmp_path, capsys,
                                                          monkeypatch):
    import migrate
    from nockchain_migration.sweep import SIDECAR_NAME

    txs = tmp_path / "txs"
    tx = _write_tx(txs)
    save_sweep_records(
        tmp_path / SIDECAR_NAME, [MigrationTx(tx, 500, 1000)], 1500, ADDR)

    def fail_run(self, *args, **kwargs):
        raise AssertionError("wallet must not be invoked")

    monkeypatch.setattr(Wallet, "run", fail_run)
    other = "3uPqrs9wXyZ1abcdefghijKmnopQRSxyz"
    rc = migrate.main([
        "broadcast", "--workspace", str(tmp_path), "--destination", other])
    assert rc == 2
    err = capsys.readouterr().err
    assert "destination mismatch" in err and "re-run sweep" in err


def test_phase_5_prompt_shows_reconciled_amounts(tmp_path, monkeypatch):
    from nockchain_migration import cli

    class StubWallet:
        workspace = tmp_path

        def export_keys(self):
            return tmp_path / "keys.export"

        def send_tx(self, path):
            raise AssertionError("should not broadcast")

        def tx_accepted(self, tx_id):
            return True

    prompts = []
    monkeypatch.setattr(cli, "confirm_destination", lambda d: True)
    monkeypatch.setattr(cli, "confirm",
                        lambda p: (prompts.append(p), False)[1])
    tx = _write_tx(tmp_path / "txs")
    records = [MigrationTx(
        tx, fee_nicks=7 * NICKS_PER_NOCK + 8192, expected_nicks=123456)]
    cli.phase_5_broadcast(StubWallet(), records, ADDR)
    assert f"fee {format_amount(records[0].fee_nicks)}" in prompts[0]
    assert f"migrated {format_amount(records[0].expected_nicks)}" in prompts[0]


def test_phase_5_aborts_without_destination_confirmation(tmp_path,
                                                         monkeypatch):
    from nockchain_migration import cli

    class StubWallet:
        workspace = tmp_path

        def export_keys(self):
            raise AssertionError("backup must not run after failed gate")

        def send_tx(self, path):
            raise AssertionError("send_tx must not be called")

    monkeypatch.setattr(cli, "confirm_destination", lambda d: False)
    monkeypatch.setattr(cli, "confirm", lambda p: True)
    tx = _write_tx(tmp_path / "txs")
    with pytest.raises(SystemExit):
        cli.phase_5_broadcast(StubWallet(), [MigrationTx(tx, 1, 2)], ADDR)


def test_phase_5_continues_when_tx_accepted_fails(tmp_path, monkeypatch):
    from nockchain_migration import cli

    sent = []

    class StubWallet:
        workspace = tmp_path

        def export_keys(self):
            return tmp_path / "keys.export"

        def send_tx(self, path):
            sent.append(path.name)
            return f"ack {path.name}\nTX-{path.name}"

        def tx_accepted(self, tx_id):
            raise WalletError("node unreachable")

    monkeypatch.setattr(cli, "confirm_destination", lambda d: True)
    monkeypatch.setattr(cli, "confirm", lambda p: True)
    tx_a = _write_tx(tmp_path / "txs", "a.tx")
    tx_b = _write_tx(tmp_path / "txs", "b.tx")
    tx_ids = cli.phase_5_broadcast(
        StubWallet(),
        [MigrationTx(tx_a, 1, 2), MigrationTx(tx_b, 1, 2)],
        ADDR,
    )
    assert sent == ["a.tx", "b.tx"]
    assert tx_ids == ["TX-a.tx", "TX-b.tx"]


def test_tx_accepted_uses_one_client_flag_with_endpoint(tmp_path, monkeypatch):
    import subprocess

    commands = []

    def fake_run(cmd, **kwargs):
        commands.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "true\n", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    wallet = Wallet(workspace=tmp_path, public_endpoint="example:1234")
    assert wallet.tx_accepted("TXID")
    assert commands[0].count("--client") == 1
    assert commands[0].count("--public-grpc-server-addr") == 1
    assert "tx-accepted" in commands[0] and "TXID" in commands[0]

    commands.clear()
    assert Wallet(workspace=tmp_path).tx_accepted("TXID")
    assert commands[0].count("--client") == 1


# ── CLI validation and workspace diagnosis ───────────────────────────────
def test_verify_requires_destination(tmp_path, monkeypatch, capsys):
    import migrate

    def fail_wallet(*args, **kwargs):
        raise AssertionError("Wallet must not be constructed")

    monkeypatch.setattr(migrate, "Wallet", fail_wallet)
    with pytest.raises(SystemExit) as exc:
        migrate.main([
            "verify", "--workspace", str(tmp_path), "--master", "V0MASTER"])
    assert exc.value.code == 2
    assert "--destination" in capsys.readouterr().err


def test_missing_workspace_reports_workspace(tmp_path):
    wallet = Wallet(workspace=tmp_path / "does-not-exist")
    with pytest.raises(WalletError, match="workspace directory does not exist"):
        wallet.list_notes()


# ── wizard broadcast and verification gates ──────────────────────────────
class _WizardWallet:
    def __init__(self, tmp_path, v1_balance, v0_balance):
        self.workspace = tmp_path
        self.v1_balance = v1_balance
        self.v0_balance = v0_balance
        self.active = None
        self.sent = []

    def run(self, *args):
        if args and args[0] == "set-active-master-address":
            self.active = args[1]
        return ""

    def list_notes(self):
        return ""

    def show_balance(self):
        return self.v1_balance if self.active == ADDR else self.v0_balance

    def export_keys(self):
        return self.workspace / "keys.export"

    def send_tx(self, path):
        self.sent.append(path.name)
        return "ack\n" + "1" * 44

    def tx_accepted(self, tx_id):
        return True


def test_wizard_all_declined_broadcast_exits(tmp_path, monkeypatch):
    import migrate_wizard as wizard

    tx = _write_tx(tmp_path / "txs")
    wallet = _WizardWallet(tmp_path, "Balance: 0 nicks", "Balance: 0 nicks")
    monkeypatch.setattr(wizard, "confirm", lambda p: False)
    state = {
        "destination": ADDR,
        "records": [MigrationTx(tx, 1, 2)],
    }
    with pytest.raises(SystemExit) as exc:
        wizard.stage_broadcast(wallet, state)
    assert exc.value.code != 0
    assert wallet.sent == []


def test_wizard_partial_broadcast_is_recorded(tmp_path, monkeypatch):
    import migrate_wizard as wizard

    tx_a = _write_tx(tmp_path / "txs", "a.tx")
    tx_b = _write_tx(tmp_path / "txs", "b.tx")
    wallet = _WizardWallet(tmp_path, "Balance: 0 nicks", "Balance: 0 nicks")
    answers = iter([True, False])
    monkeypatch.setattr(wizard, "confirm", lambda p: next(answers))
    state = {
        "destination": ADDR,
        "records": [MigrationTx(tx_a, 1, 2), MigrationTx(tx_b, 1, 2)],
    }
    wizard.stage_broadcast(wallet, state)
    assert wallet.sent == ["a.tx"]
    assert [name for name, _ in state["tx_ids"]] == ["a.tx"]


def test_wizard_verify_rejects_unfunded_v1(tmp_path, monkeypatch):
    import migrate_wizard as wizard

    wallet = _WizardWallet(tmp_path, "Balance: 0 nicks", "Balance: 0 nicks")
    monkeypatch.setattr(wizard, "confirm", lambda p: False)
    state = {
        "destination": ADDR,
        "v0_master": "MASTER",
        "records": [MigrationTx(Path("a.tx"), 1, 100)],
        "tx_ids": [("a.tx", "TX")],
    }
    with pytest.raises(SystemExit):
        wizard.stage_verify(wallet, state)


def test_wizard_verify_rejects_nonempty_v0(tmp_path, monkeypatch):
    import migrate_wizard as wizard

    wallet = _WizardWallet(
        tmp_path, "Balance: 100 nicks", "Balance: 50 nicks")
    monkeypatch.setattr(wizard, "confirm", lambda p: False)
    state = {
        "destination": ADDR,
        "v0_master": "MASTER",
        "records": [MigrationTx(Path("a.tx"), 1, 100)],
        "tx_ids": [("a.tx", "TX")],
    }
    with pytest.raises(SystemExit):
        wizard.stage_verify(wallet, state)


def test_wizard_verify_passes_when_settled(tmp_path, monkeypatch):
    import migrate_wizard as wizard

    wallet = _WizardWallet(tmp_path, "Balance: 100 nicks", "Balance: 0 nicks")
    prompts = []
    monkeypatch.setattr(
        wizard, "confirm", lambda p: (prompts.append(p), True)[1])
    state = {
        "destination": ADDR,
        "v0_master": "MASTER",
        "records": [MigrationTx(Path("a.tx"), 1, 100)],
        "tx_ids": [("a.tx", "TX")],
    }
    wizard.stage_verify(wallet, state)
    assert prompts == []


def _verification_records(workspace):
    records = [
        MigrationTx(_write_tx(workspace / "txs", "a.tx"), 1, 40),
        MigrationTx(_write_tx(workspace / "txs", "b.tx"), 2, 60),
    ]
    save_sweep_records(workspace / "sweep-records.json", records, 103, ADDR)
    return records


def _standalone_verify(wallet, monkeypatch):
    import migrate

    monkeypatch.setattr(migrate, "Wallet", lambda **kwargs: wallet)
    return migrate.main(["verify", "--workspace", str(wallet.workspace),
                         "--destination", ADDR, "--master", "legacy"])


@pytest.mark.parametrize(("v1", "v0", "status"), [
    ("Balance: 100 nicks", "Balance: 0 nicks", 0),
    ("- Balance: 1 nock 2 nicks\n- Balance (raw): 65538 nicks", "0", 0),
    ("Balance: 99 nicks", "Balance: 0 nicks", 6),
    ("Balance: 0 nicks", "Balance: 0 nicks", 6),
    ("Balance: 100 nicks", "Balance: 1 nick", 6),
    ("block height 100", "0", 6),
    ("100", "Balance: 0 nicks\nBalance (raw): unknown", 6),
    ("100", "Balance: 0 nicks\nBalance: 3 nicks", 6),
    ("100", "Balance: -1 nicks", 6),
])
def test_standalone_verify_checks_sweep_total_and_legacy_balance(
        tmp_path, monkeypatch, v1, v0, status):
    _verification_records(tmp_path)
    wallet = _WizardWallet(tmp_path, v1, v0)
    exports = []
    wallet.export_keys = lambda: exports.append(wallet.active)
    assert _standalone_verify(wallet, monkeypatch) == status
    assert wallet.active == ADDR
    assert exports == ([ADDR] if status == 0 else [])


@pytest.mark.parametrize("problem", [
    "missing", "stale", "destination", "unreconciled", "malformed", "zero",
])
def test_standalone_verify_refuses_invalid_sweep_before_queries(
        tmp_path, monkeypatch, problem):
    wallet = _WizardWallet(tmp_path, "100", "0")
    if problem != "missing":
        records = _verification_records(tmp_path)
        sidecar = tmp_path / "sweep-records.json"
        payload = json.loads(sidecar.read_text())
        if problem == "stale":
            records[0].tx_path.write_text("changed placeholder")
        elif problem == "destination":
            payload["destination"] = "a different destination"
        elif problem == "unreconciled":
            payload["pre_v0_balance_nicks"] += 2
        elif problem == "malformed":
            payload = []
        elif problem == "zero":
            payload["records"][0]["expected_nicks"] = 0
            payload["pre_v0_balance_nicks"] -= 40
        sidecar.write_text(json.dumps(payload))
    assert _standalone_verify(wallet, monkeypatch) == 6
    assert wallet.active is None


@pytest.mark.parametrize("entry", ["standalone", "wizard"])
@pytest.mark.parametrize("failure", ["switch", "notes", "balance", "parse", "restore"])
def test_verify_restores_v1_after_legacy_errors(tmp_path, entry, failure):
    import migrate_wizard as wizard
    from nockchain_migration import cli

    class Interrupted(_WizardWallet):
        def run(self, *args):
            if self.active == "legacy" and failure == "restore":
                raise WalletError("restore error")
            super().run(*args)
            if self.active == "legacy" and failure == "switch":
                raise WalletError("switch error")

        def list_notes(self):
            if self.active == "legacy" and failure == "notes":
                raise WalletError("notes error")
            return ""

        def show_balance(self):
            if self.active == "legacy" and failure == "balance":
                raise WalletError("balance error")
            return super().show_balance()

        def export_keys(self):
            pytest.fail("a failed query or restore must stop closeout")

    records = _verification_records(tmp_path)
    wallet = Interrupted(tmp_path, "100", "unknown" if failure == "parse" else "0")
    with pytest.raises(WalletError) as exc:
        if entry == "standalone":
            cli.phase_6_verify(wallet, ADDR, "legacy")
        else:
            wizard.stage_verify(wallet, {
                "destination": ADDR, "v0_master": "legacy", "records": records,
            })
    if failure == "restore":
        assert "Could not restore v1" in str(exc.value)
    else:
        assert wallet.active == ADDR
        expected = "malformed" if failure == "parse" else failure
        assert expected in str(exc.value)


@pytest.mark.parametrize("has_second_id", [False, True])
def test_wizard_submission_without_id_needs_manual_verification(
        tmp_path, monkeypatch, capsys, has_second_id):
    import migrate_wizard as wizard

    class Acknowledged(_WizardWallet):
        def send_tx(self, path):
            self.sent.append(path.name)
            return "acknowledged" if path.name == "a.tx" else "1" * 44

        def tx_accepted(self, tx_id):
            assert tx_id == "1" * 44
            return True

    wallet = Acknowledged(tmp_path, "100", "0")
    records = [MigrationTx(Path("a.tx"), 1, 40)]
    if has_second_id:
        records.append(MigrationTx(Path("b.tx"), 1, 60))
    prompts = []

    def decision(prompt):
        prompts.append(prompt)
        return prompt in {"Broadcast a.tx?", "Broadcast b.tx?"}

    monkeypatch.setattr(wizard, "confirm", decision)
    state = {"destination": ADDR, "v0_master": "legacy", "records": records}
    wizard.stage_broadcast(wallet, state)
    assert wallet.sent == [r.tx_path.name for r in records]
    assert prompts == [f"Broadcast {name}?" for name in wallet.sent]
    assert state["tx_ids"] == ([("b.tx", "1" * 44)] if has_second_id else [])
    assert state["missing_ids"] == ["a.tx"]
    output = capsys.readouterr().out
    assert "verify manually" in output
    assert "all declined" not in output
    assert "tx-accepted check unavailable" not in output
    assert ("tx-accepted: True" in output) == has_second_id
    wizard.stage_verify(wallet, state)
    reminders = capsys.readouterr().out
    assert "a.tx was submitted without a tx id" in reminders
    assert "broadcast receipt: a.tx" not in reminders
