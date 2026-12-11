"""Total-failure exit code tests — no network access.

Covers the Day 25 backlog item:
- exit 2 when every chain errors (a total RPC failure is no longer
  indistinguishable from a successful run, which used to exit 0)
- exit 0 on a partial failure (at least one chain returned a balance)
- with several wallets, exit 2 only when every wallet failed on every
  chain; one wallet with any success keeps the exit code at 0
- the --json path exits 2 too (the exit code is decided after printing)

A fake checker stands in for WalletChecker; the real checker is never
constructed, so no RPC call is made.
"""

import pytest

from multichain_wallet import cli as cli_mod
from multichain_wallet.checker import BalanceResult, WalletSummary
from multichain_wallet.cli import main

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"
SECOND_ADDRESS = "0x0000000000000000000000000000000000000000"


def _failing_summary(address):
    return WalletSummary(
        address=address,
        results=[
            BalanceResult(
                chain="Ethereum", symbol="ETH", balance=0.0,
                explorer_url="", error="node down", chain_id=1,
            ),
            BalanceResult(
                chain="Solana", symbol="SOL", balance=0.0,
                explorer_url="", error="node down", chain_id=0,
            ),
        ],
        total_chains_checked=2,
        errors=2,
    )


def _partial_summary(address):
    return WalletSummary(
        address=address,
        results=[
            BalanceResult(
                chain="Ethereum", symbol="ETH", balance=1.5,
                explorer_url=f"https://etherscan.io/address/{address}",
                chain_id=1,
            ),
            BalanceResult(
                chain="Solana", symbol="SOL", balance=0.0,
                explorer_url="", error="node down", chain_id=0,
            ),
        ],
        total_chains_checked=2,
        errors=1,
    )


class AllFailingChecker:
    """Every chain errors for every address."""

    def __init__(self, chains=None, timeout=15, token=None):
        self.chains = chains or ["ethereum", "solana"]

    def check_all(self, address, max_workers=8):
        return _failing_summary(address)


class PartialChecker:
    """One chain succeeds, one errors."""

    def __init__(self, chains=None, timeout=15, token=None):
        self.chains = chains or ["ethereum", "solana"]

    def check_all(self, address, max_workers=8):
        return _partial_summary(address)


class MixedChecker:
    """First wallet fails totally, second wallet succeeds partially."""

    def __init__(self, chains=None, timeout=15, token=None):
        self.chains = chains or ["ethereum", "solana"]

    def check_all(self, address, max_workers=8):
        if address == EVM_ADDRESS:
            return _failing_summary(address)
        return _partial_summary(address)


def test_total_failure_exits_2(monkeypatch, capsys):
    monkeypatch.setattr(cli_mod, "WalletChecker", AllFailingChecker)
    with pytest.raises(SystemExit) as exc:
        main([EVM_ADDRESS])
    assert exc.value.code == 2
    err = capsys.readouterr()
    # The errors section is still printed before exiting.
    assert "Errors:" in err.out
    assert "Ethereum: node down" in err.out
    assert "all chains failed" in err.err


def test_total_failure_exits_2_with_json(monkeypatch, capsys):
    monkeypatch.setattr(cli_mod, "WalletChecker", AllFailingChecker)
    with pytest.raises(SystemExit) as exc:
        main([EVM_ADDRESS, "--json"])
    assert exc.value.code == 2
    assert '"errors": 2' in capsys.readouterr().out


def test_partial_failure_still_exits_0(monkeypatch, capsys):
    # At least one balance was retrieved — a normal run, exit code 0.
    monkeypatch.setattr(cli_mod, "WalletChecker", PartialChecker)
    main([EVM_ADDRESS])
    assert "1.500000" in capsys.readouterr().out


def test_all_wallets_total_failure_exits_2(monkeypatch, capsys):
    monkeypatch.setattr(cli_mod, "WalletChecker", AllFailingChecker)
    with pytest.raises(SystemExit) as exc:
        main([EVM_ADDRESS, SECOND_ADDRESS])
    assert exc.value.code == 2


def test_one_wallet_succeeding_keeps_exit_0(monkeypatch, capsys):
    monkeypatch.setattr(cli_mod, "WalletChecker", MixedChecker)
    main([EVM_ADDRESS, SECOND_ADDRESS])
    out = capsys.readouterr().out
    assert f"Wallet: {SECOND_ADDRESS}" in out
    assert "1.500000" in out
