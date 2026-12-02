"""Chain dedup tests — no network access.

Covers the Day 16 backlog item:
- repeated chain names in WalletChecker collapse to one entry, in
  first-seen order
- aliases that resolve to the same canonical chain collapse too
  (e.g. `eth` + `ethereum`, `bnb` + `bsc`)
- check_all queries each chain exactly once even when duplicates
  were passed in (mocked _check_single records the calls)
- the CLI inherits the dedup through WalletChecker
"""

import pytest

from multichain_wallet import checker as checker_mod
from multichain_wallet.checker import BalanceResult, WalletChecker
from multichain_wallet.cli import main

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"


# ── Constructor dedup ────────────────────────────────────────────────────

def test_constructor_dedupes_repeated_chains_preserving_order():
    checker = WalletChecker(chains=["ethereum", "bsc", "ethereum", "polygon", "bsc"])
    assert checker.chains == ["ethereum", "bsc", "polygon"]


def test_constructor_dedupes_aliases_to_same_canonical_chain():
    # `eth` and `bnb` resolve to ethereum/bsc, so both spellings of the
    # same chain must collapse to a single entry.
    checker = WalletChecker(chains=["eth", "ethereum", "bnb", "bsc", "ETH"])
    assert checker.chains == ["ethereum", "bsc"]


def test_constructor_keeps_single_chain_and_default_unchanged():
    assert WalletChecker(chains=["ethereum"]).chains == ["ethereum"]
    default = WalletChecker().chains
    assert len(default) == len(set(default))


# ── check_all queries each chain once ────────────────────────────────────

def test_check_all_queries_each_chain_once(monkeypatch):
    seen = []

    def fake_check_single(self, address, chain_name):
        seen.append(chain_name)
        return BalanceResult(
            chain=chain_name, symbol="?", balance=0, explorer_url="",
        )

    monkeypatch.setattr(WalletChecker, "_check_single", fake_check_single)
    summary = WalletChecker(
        chains=["ethereum", "ethereum", "bsc", "bsc", "ethereum"]
    ).check_all(EVM_ADDRESS)
    assert seen == ["ethereum", "bsc"]
    assert summary.total_chains_checked == 2


# ── CLI ──────────────────────────────────────────────────────────────────

def test_cli_duplicate_chains_checked_once(monkeypatch, capsys):
    # The CLI passes -c straight to WalletChecker, so the dedup there
    # is what the user sees: "across 2 chains", not 4.
    monkeypatch.setattr(
        checker_mod.WalletChecker, "_check_single",
        lambda self, address, chain_name: BalanceResult(
            chain=chain_name, symbol="?", balance=0, explorer_url="",
        ),
    )
    main([EVM_ADDRESS, "-c", "ethereum", "ethereum", "bsc", "bsc"])
    captured = capsys.readouterr()
    assert "across 2 chains" in captured.err
