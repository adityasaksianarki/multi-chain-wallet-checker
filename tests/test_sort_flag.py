"""--sort CLI flag tests — no network access.

Results are sorted by chain name by default, so the biggest holding
is buried among 23 chains. --sort balance puts it first (errors
last, ties by chain name); the default order must not change.
"""

import json

import pytest

from multichain_wallet import cli as cli_mod
from multichain_wallet.checker import BalanceResult, WalletSummary
from multichain_wallet.cli import main

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"


def _result(chain, symbol, balance, error=None):
    return BalanceResult(
        chain=chain, symbol=symbol, balance=balance,
        explorer_url="" if error else f"https://example.com/{chain}",
        error=error,
    )


class FakeChecker:
    """Chain-name-ordered results, as check_all returns them."""

    def __init__(self, chains=None, timeout=15, token=None):
        self.chains = chains or ["arbitrum", "bsc", "ethereum", "polygon", "solana"]

    def check_all(self, address, max_workers=8):
        return WalletSummary(
            address=address,
            results=[
                _result("Arbitrum", "ETH", 10.0),
                _result("BSC", "BNB", 0.5),
                _result("Ethereum", "ETH", 2.0),
                _result("Polygon", "POL", 2.0),
                _result("Solana", "SOL", 0.0, error="node down"),
            ],
            total_chains_checked=5,
            errors=1,
        )


@pytest.fixture(autouse=True)
def _fake_checker(monkeypatch):
    monkeypatch.setattr(cli_mod, "WalletChecker", FakeChecker)


def test_json_sort_balance_biggest_first_errors_last(capsys):
    main([EVM_ADDRESS, "--json", "--sort", "balance"])
    payload = json.loads(capsys.readouterr().out)
    # 10 > 2 = 2 (tie broken by chain name) > 0.5; error last.
    assert [b["chain"] for b in payload["balances"]] == [
        "Arbitrum", "Ethereum", "Polygon", "BSC", "Solana",
    ]


def test_json_default_order_unchanged(capsys):
    main([EVM_ADDRESS, "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert [b["chain"] for b in payload["balances"]] == [
        "Arbitrum", "BSC", "Ethereum", "Polygon", "Solana",
    ]


def test_json_sort_chain_matches_default(capsys):
    main([EVM_ADDRESS, "--json", "--sort", "chain"])
    payload = json.loads(capsys.readouterr().out)
    assert [b["chain"] for b in payload["balances"]][1] == "BSC"


def test_table_sort_balance_orders_rows(capsys):
    main([EVM_ADDRESS, "--sort", "balance"])
    out = capsys.readouterr().out
    positions = [out.index(name) for name in
                 ("Arbitrum", "Ethereum", "Polygon", "BSC")]
    assert positions == sorted(positions)
    assert "node down" in out


def test_sort_balance_combines_with_non_zero(capsys):
    main([EVM_ADDRESS, "--json", "--non-zero", "--sort", "balance"])
    payload = json.loads(capsys.readouterr().out)
    assert [b["chain"] for b in payload["balances"]] == [
        "Arbitrum", "Ethereum", "Polygon", "BSC", "Solana",
    ]
    assert payload["total_checked"] == 5


def test_invalid_sort_choice_exits_2(capsys):
    with pytest.raises(SystemExit) as exc:
        main([EVM_ADDRESS, "--sort", "usd"])
    assert exc.value.code == 2
