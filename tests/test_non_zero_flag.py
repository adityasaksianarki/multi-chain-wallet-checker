"""--non-zero CLI flag tests — no network access.

With 23 chains the JSON output is mostly zeros for a typical wallet.
--non-zero hides zero-balance chains while keeping error results, so a
failed chain is never silently dropped. The table already shows only
non-zero balances plus errors; these tests pin that too.
"""

import json

import pytest

from multichain_wallet import cli as cli_mod
from multichain_wallet.checker import BalanceResult, WalletSummary
from multichain_wallet.cli import main

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"


class FakeChecker:
    """Mixed results: one non-zero, one zero, one error."""

    def __init__(self, chains=None, timeout=15, token=None):
        self.chains = chains or ["ethereum", "bsc", "solana"]

    def check_all(self, address, max_workers=8):
        return WalletSummary(
            address=address,
            results=[
                BalanceResult(
                    chain="Ethereum", symbol="ETH", balance=1.5,
                    explorer_url=f"https://etherscan.io/address/{address}",
                    chain_id=1,
                ),
                BalanceResult(
                    chain="BSC", symbol="BNB", balance=0.0,
                    explorer_url=f"https://bscscan.com/address/{address}",
                    chain_id=56,
                ),
                BalanceResult(
                    chain="Solana", symbol="SOL", balance=0.0,
                    explorer_url="", error="node down", chain_id=0,
                ),
            ],
            total_chains_checked=3,
            errors=1,
        )


@pytest.fixture(autouse=True)
def _fake_checker(monkeypatch):
    monkeypatch.setattr(cli_mod, "WalletChecker", FakeChecker)


def test_json_non_zero_hides_zero_balance_but_keeps_errors(capsys):
    main([EVM_ADDRESS, "--json", "--non-zero"])
    payload = json.loads(capsys.readouterr().out)
    chains = [b["chain"] for b in payload["balances"]]
    assert chains == ["Ethereum", "Solana"]
    # Counts still describe the full check, not the filtered view.
    assert payload["total_checked"] == 3
    assert payload["errors"] == 1


def test_json_without_flag_includes_zero_balances(capsys):
    main([EVM_ADDRESS, "--json"])
    payload = json.loads(capsys.readouterr().out)
    chains = [b["chain"] for b in payload["balances"]]
    assert chains == ["Ethereum", "BSC", "Solana"]


def test_json_non_zero_applies_to_every_wallet(capsys):
    other = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"
    main([EVM_ADDRESS, other, "--json", "--non-zero"])
    payload = json.loads(capsys.readouterr().out)
    assert isinstance(payload, list) and len(payload) == 2
    for wallet in payload:
        assert [b["chain"] for b in wallet["balances"]] == ["Ethereum", "Solana"]


def test_table_non_zero_shows_balance_and_error_not_zero_chain(capsys):
    main([EVM_ADDRESS, "--non-zero"])
    out = capsys.readouterr().out
    assert "Ethereum" in out
    assert "node down" in out
    assert "BSC" not in out
