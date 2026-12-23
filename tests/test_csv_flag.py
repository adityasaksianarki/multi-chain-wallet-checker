"""--csv CLI flag tests — no network access.

CSV is the spreadsheet/script-friendly output: one row per balance
across all checked wallets, header first, with --non-zero/--sort
honoured exactly as in JSON mode. --json and --csv together are a
usage error (exit 1 before any network call).
"""

import csv
import io

import pytest

from multichain_wallet import cli as cli_mod
from multichain_wallet.checker import BalanceResult, WalletSummary
from multichain_wallet.cli import main

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"
OTHER_ADDRESS = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"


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
                    explorer_url="", error='node "down", retry later',
                    chain_id=0,
                ),
            ],
            total_chains_checked=3,
            errors=1,
        )


@pytest.fixture(autouse=True)
def _fake_checker(monkeypatch):
    monkeypatch.setattr(cli_mod, "WalletChecker", FakeChecker)


def _rows(out):
    return list(csv.reader(io.StringIO(out)))


def test_csv_header_and_rows(capsys):
    main([EVM_ADDRESS, "--csv"])
    rows = _rows(capsys.readouterr().out)
    assert rows[0] == [
        "address", "chain", "symbol", "chain_id", "balance", "explorer", "error",
    ]
    assert rows[1] == [
        EVM_ADDRESS, "Ethereum", "ETH", "1",
        "1.500000000000000000",
        f"https://etherscan.io/address/{EVM_ADDRESS}", "",
    ]
    assert [r[1] for r in rows[1:]] == ["Ethereum", "BSC", "Solana"]


def test_csv_escapes_commas_and_quotes_in_errors(capsys):
    main([EVM_ADDRESS, "--csv"])
    out = capsys.readouterr().out
    # The raw line is quoted by the csv module...
    assert '"node ""down"", retry later"' in out
    # ...and round-trips back to the original error text.
    rows = _rows(out)
    assert rows[3][6] == 'node "down", retry later'


def test_csv_non_zero_hides_zero_balance_but_keeps_errors(capsys):
    main([EVM_ADDRESS, "--csv", "--non-zero"])
    rows = _rows(capsys.readouterr().out)
    assert [r[1] for r in rows[1:]] == ["Ethereum", "Solana"]


def test_csv_sort_balance_puts_biggest_first_errors_last(capsys):
    main([EVM_ADDRESS, "--csv", "--sort", "balance"])
    rows = _rows(capsys.readouterr().out)
    assert [r[1] for r in rows[1:]] == ["Ethereum", "BSC", "Solana"]


def test_csv_multiple_wallets_share_one_header(capsys):
    main([EVM_ADDRESS, OTHER_ADDRESS, "--csv"])
    rows = _rows(capsys.readouterr().out)
    assert rows[0][0] == "address"
    assert len(rows) == 1 + 3 + 3
    assert [r[0] for r in rows[1:4]] == [EVM_ADDRESS] * 3
    assert [r[0] for r in rows[4:]] == [OTHER_ADDRESS] * 3


def test_json_and_csv_together_exit_1(capsys, monkeypatch):
    built = []

    class RecordingChecker(FakeChecker):
        def __init__(self, *a, **kw):
            built.append(True)
            super().__init__(*a, **kw)

    monkeypatch.setattr(cli_mod, "WalletChecker", RecordingChecker)
    with pytest.raises(SystemExit) as exc:
        main([EVM_ADDRESS, "--json", "--csv"])
    assert exc.value.code == 1
    assert "--json and --csv cannot be used together" in capsys.readouterr().err
    assert built == []  # rejected before any checker/network work
