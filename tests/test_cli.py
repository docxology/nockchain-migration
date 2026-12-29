"""Additional phase-driver tests using real files and lightweight stubs."""

from __future__ import annotations

import pytest

from nockchain_migration import cli
from nockchain_migration.sweep import SIDECAR_NAME, MigrationTx, save_sweep_records
from nockchain_migration.wallet import WalletError


class StubWallet:
    def __init__(self, tmp_path, keygen_out="created p2pkh 3uPqrs9wXyZ1abcdefgh\n"):
        self.workspace = tmp_path
        self.calls = []
        self.keygen_out = keygen_out

    def list_notes(self): return "notes"
    def list_master_addresses(self): return "master-address"
    def show_balance(self): return "Balance: 1 nocks 0 nicks"
    def run(self, *args): self.calls.append(args); return ""
    def keygen(self): return self.keygen_out
    def export_keys(self): return "keys.export"
    def send_tx(self, path): return "txid-123"


def test_phase_0_creates_workspace_and_logs(tmp_path, monkeypatch):
    class Phase0Wallet(StubWallet):
        def __init__(self, workspace, public_endpoint=None):
            super().__init__(workspace)
    monkeypatch.setattr(cli, "Wallet", Phase0Wallet)
    w = cli.phase_0(tmp_path / "ws", None)
    assert w.workspace == tmp_path / "ws"
    assert w.workspace.is_dir()


def test_phase_0_failure_exits(tmp_path, monkeypatch):
    class Broken(StubWallet):
        def __init__(self, workspace, public_endpoint=None):
            super().__init__(workspace)
        def list_notes(self):
            raise WalletError("unreachable")
    monkeypatch.setattr(cli, "Wallet", Broken)
    with pytest.raises(SystemExit):
        cli.phase_0(tmp_path / "ws", None)


def test_phase_2_import_seed_and_set_active(tmp_path, monkeypatch, capsys):
    w = StubWallet(tmp_path)
    monkeypatch.setattr(cli, "prompt_seed_phrase", lambda: "secret phrase")
    calls = []
    w.import_seed = lambda phrase, version: calls.append((phrase, version))
    cli.phase_2_import_seed(w, version=1)
    assert calls == [("secret phrase", 1)]
    cli.phase_2_set_active(w, "master")
    assert ("set-active-master-address", "master") in w.calls


def test_phase_3_keygen_requires_address_and_confirmation(tmp_path, monkeypatch):
    w = StubWallet(tmp_path, keygen_out="no useful output\n")
    with pytest.raises(WalletError):
        cli.phase_3_keygen_and_backup(w)
    w = StubWallet(tmp_path)
    monkeypatch.setattr(cli, "confirm", lambda prompt: True)
    assert cli.phase_3_keygen_and_backup(w) == "3uPqrs9wXyZ1abcdefgh"
    monkeypatch.setattr(cli, "confirm", lambda prompt: False)
    with pytest.raises(SystemExit):
        cli.phase_3_keygen_and_backup(StubWallet(tmp_path))


def test_phase_4_sweep_reconciles_real_output(tmp_path, monkeypatch):
    w = StubWallet(tmp_path)
    tx = tmp_path / "txs" / "0001.tx"
    tx.parent.mkdir()
    tx.write_text("x", encoding="utf-8")
    out = f"V0 Migration Sweep\n- fee: 10\n- migrated amount: 80\n- tx path: {tx}\n"
    w.run = lambda *args: out if args[0] == "migrate-v0-notes" else "ok"
    records = cli.phase_4_sweep(w, "addr", 90)
    assert len(records) == 1


def test_phase_6_verifies_and_restores_v1(tmp_path):
    w = StubWallet(tmp_path)
    tx = tmp_path / "txs" / "sample.tx"
    tx.parent.mkdir()
    tx.write_text("placeholder", encoding="utf-8")
    save_sweep_records(tmp_path / SIDECAR_NAME, [MigrationTx(tx, 1, 100)], 101, "v1")
    balances = iter(["Balance: 100 nicks", "Balance: 0 nicks"])
    w.show_balance = lambda: next(balances)
    cli.phase_6_verify(w, "v1", "v0")
    assert w.calls == [
        ("set-active-master-address", master) for master in ("v1", "v0", "v1")
    ]


def test_parse_balance_errors_on_garbage():
    with pytest.raises(WalletError):
        cli.parse_balance_nicks("no numbers here")


def test_phase_4_sweep_mismatch_exits(tmp_path):
    w = StubWallet(tmp_path)
    tx = tmp_path / "txs" / "0001.tx"
    tx.parent.mkdir()
    tx.write_text("x", encoding="utf-8")
    w.run = lambda *args: f"V0 Migration Sweep\n- fee: 10\n- migrated amount: 80\n- tx path: {tx}\n" if args[0] == "migrate-v0-notes" else "ok"
    with pytest.raises(SystemExit):
        cli.phase_4_sweep(w, "addr", 999)


def test_phase_5_empty_records_raises(tmp_path):
    w = StubWallet(tmp_path)
    with pytest.raises(WalletError):
        cli.phase_5_broadcast(w, [], "addr")


def test_phase_3_confirm_declined_exits(tmp_path, monkeypatch):
    w = StubWallet(tmp_path)
    monkeypatch.setattr(cli, "confirm", lambda prompt: False)
    with pytest.raises(SystemExit):
        cli.phase_3_keygen_and_backup(w)
