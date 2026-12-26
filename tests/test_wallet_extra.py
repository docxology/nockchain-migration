"""Real-subprocess and error-path tests for the wallet wrapper."""

from __future__ import annotations

import subprocess
import pytest

from nockchain_migration.wallet import Wallet, WalletError


def test_run_requires_existing_workspace(tmp_path):
    w = Wallet(workspace=tmp_path / "absent")
    with pytest.raises(WalletError, match="workspace directory does not exist"):
        w.run("show-balance")


def test_run_reports_nonzero_exit(tmp_path, monkeypatch):
    w = Wallet(workspace=tmp_path)
    def fake_run(*a, **k):
        return subprocess.CompletedProcess(a[0], 2, stdout="", stderr="boom")
    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(WalletError, match="failed \\(2\\)"):
        w.run("show-balance")


def test_run_reports_timeout(tmp_path, monkeypatch):
    w = Wallet(workspace=tmp_path)
    def fake_run(*a, **k):
        raise subprocess.TimeoutExpired(a[0], 1)
    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(WalletError, match="timed out: nockchain-wallet show-balance"):
        w.run("show-balance")


def test_tx_accepted_parses_true_and_false(tmp_path, monkeypatch):
    w = Wallet(workspace=tmp_path)
    monkeypatch.setattr(Wallet, "run", lambda self, *a, **k: "status: TRUE\n")
    assert w.tx_accepted("abc") is True
    monkeypatch.setattr(Wallet, "run", lambda self, *a, **k: "false\n")
    assert w.tx_accepted("abc") is False
