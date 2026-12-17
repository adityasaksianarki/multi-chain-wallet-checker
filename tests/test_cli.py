"""CLI tests — no network access.

Covers the Day 7 backlog item:
- argument parsing: -c/--chains, --json, --workers defaults and pass-through
- --json output shape (keys, per-balance fields)
- table output shows balances and the errors section
- bad address exits 1, unknown chain exits 1, missing address exits 2
- --version exits 0

The real WalletChecker is used for the exit-code tests (validation fails
before any RPC call); a fake checker stands in for the output-shape tests.

Day 8: --timeout flag (default 15s) passes through to WalletChecker;
non-positive values exit 1.

Day 10: multiple addresses in one invocation; a bad address in the
batch is reported and the rest are still checked, exit code 1 at the
end if any address failed.
"""

import json

import pytest

from multichain_wallet import __version__
from multichain_wallet import cli as cli_mod
from multichain_wallet.checker import BalanceResult, WalletChecker, WalletSummary
from multichain_wallet.cli import main

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"


# ── Fake checker ─────────────────────────────────────────────────────────

class FakeChecker:
    """Stand-in for WalletChecker; records constructor/arg values."""

    instances = []

    def __init__(self, chains=None, timeout=15, token=None):
        self.chains_arg = chains
        self.timeout = timeout
        self.token = token
        self.chains = chains or ["ethereum", "solana"]
        self.addresses = []
        FakeChecker.instances.append(self)

    def check_all(self, address, max_workers=8):
        self.address_arg = address
        self.addresses.append(address)
        self.workers_arg = max_workers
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
                    explorer_url="",
                    error="node down",
                    chain_id=0,
                ),
            ],
            total_chains_checked=2,
            errors=1,
        )


@pytest.fixture(autouse=True)
def _fake_checker(monkeypatch):
    FakeChecker.instances.clear()
    monkeypatch.setattr(cli_mod, "WalletChecker", FakeChecker)
    yield
    FakeChecker.instances.clear()


# ── Argument parsing ─────────────────────────────────────────────────────

def test_default_workers_is_8_and_chains_default_to_all():
    main([EVM_ADDRESS])
    checker = FakeChecker.instances[-1]
    assert checker.chains_arg is None  # None = all chains
    assert checker.workers_arg == 8


def test_chains_and_workers_flags_pass_through():
    main([EVM_ADDRESS, "-c", "ethereum", "solana", "--workers", "2"])
    checker = FakeChecker.instances[-1]
    assert checker.chains_arg == ["ethereum", "solana"]
    assert checker.workers_arg == 2


def test_default_timeout_is_15():
    main([EVM_ADDRESS])
    assert FakeChecker.instances[-1].timeout == 15


def test_timeout_flag_passes_through():
    main([EVM_ADDRESS, "--timeout", "30"])
    assert FakeChecker.instances[-1].timeout == 30


def test_non_positive_timeout_exits_1(capsys):
    for bad in ("0", "-5"):
        with pytest.raises(SystemExit) as exc:
            main([EVM_ADDRESS, "--timeout", bad])
        assert exc.value.code == 1
        assert "--timeout must be a positive" in capsys.readouterr().err


def test_non_positive_workers_exits_1_before_any_check(capsys):
    # Regression: --workers 0 used to reach ThreadPoolExecutor and surface
    # as a misleading per-wallet "max_workers must be greater than 0".
    for bad in ("0", "-1"):
        before = len(FakeChecker.instances)
        with pytest.raises(SystemExit) as exc:
            main([EVM_ADDRESS, "--workers", bad])
        assert exc.value.code == 1
        assert "--workers must be a positive" in capsys.readouterr().err
        assert len(FakeChecker.instances) == before  # no checker built


def test_positive_workers_passes_through():
    main([EVM_ADDRESS, "--workers", "1"])
    assert FakeChecker.instances[-1].workers_arg == 1


def test_default_token_is_none():
    main([EVM_ADDRESS])
    assert FakeChecker.instances[-1].token is None


def test_token_flag_passes_through():
    main([EVM_ADDRESS, "--token", "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"])
    assert FakeChecker.instances[-1].token == "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"


def test_version_exits_0(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_missing_address_exits_2(capsys):
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2  # argparse usage error
    assert "address" in capsys.readouterr().err


# ── Output shape ─────────────────────────────────────────────────────────

def test_json_output_shape(capsys):
    main([EVM_ADDRESS, "--json"])
    out = json.loads(capsys.readouterr().out)
    assert out["address"] == EVM_ADDRESS
    assert out["total_checked"] == 2
    assert out["errors"] == 1
    assert len(out["balances"]) == 2
    eth = out["balances"][0]
    assert eth == {
        "chain": "Ethereum",
        "symbol": "ETH",
        "chain_id": 1,
        "balance": 1.5,
        "explorer": f"https://etherscan.io/address/{EVM_ADDRESS}",
        "error": None,
    }
    sol = out["balances"][1]
    assert sol["chain"] == "Solana"
    assert sol["chain_id"] == 0
    assert sol["balance"] == 0.0
    assert sol["error"] == "node down"


def test_table_output_shows_balance_and_errors(capsys):
    main([EVM_ADDRESS])
    out = capsys.readouterr().out
    assert f"Wallet: {EVM_ADDRESS}" in out
    assert "Chains checked: 2 | Errors: 1" in out
    assert "Ethereum" in out and "1.500000" in out and "ETH" in out
    assert "Errors:" in out
    assert "Solana: node down" in out


# ── Multiple addresses (Day 10) ──────────────────────────────────────────

SECOND_ADDRESS = "0x0000000000000000000000000000000000000000"


def test_multiple_addresses_check_each_once(capsys):
    main([EVM_ADDRESS, SECOND_ADDRESS])
    checker = FakeChecker.instances[-1]
    assert checker.addresses == [EVM_ADDRESS, SECOND_ADDRESS]
    out = capsys.readouterr().out
    assert f"Wallet: {EVM_ADDRESS}" in out
    assert f"Wallet: {SECOND_ADDRESS}" in out


def test_multiple_addresses_json_is_a_list(capsys):
    main([EVM_ADDRESS, SECOND_ADDRESS, "--json"])
    out = json.loads(capsys.readouterr().out)
    assert isinstance(out, list)
    assert len(out) == 2
    assert [o["address"] for o in out] == [EVM_ADDRESS, SECOND_ADDRESS]
    assert out[0]["balances"][0]["balance"] == 1.5


def test_single_address_json_stays_a_single_object(capsys):
    main([EVM_ADDRESS, "--json"])
    out = json.loads(capsys.readouterr().out)
    assert isinstance(out, dict)
    assert out["address"] == EVM_ADDRESS


def test_bad_address_in_batch_reports_error_but_checks_the_rest(monkeypatch, capsys):
    class PartialFakeChecker(FakeChecker):
        def check_all(self, address, max_workers=8):
            if address == "not-an-address":
                raise ValueError("Invalid wallet address: 'not-an-address'")
            return super().check_all(address, max_workers=max_workers)

    monkeypatch.setattr(cli_mod, "WalletChecker", PartialFakeChecker)
    with pytest.raises(SystemExit) as exc:
        main([EVM_ADDRESS, "not-an-address"])
    assert exc.value.code == 1
    err = capsys.readouterr()
    assert f"Wallet: {EVM_ADDRESS}" in err.out
    assert "Error: not-an-address: Invalid wallet address" in err.err


# ── --list-chains (Day 18) ──────────────────────────────────────────────

def test_list_chains_lists_every_chain_and_exits_0(capsys):
    main(["--list-chains"])
    out = capsys.readouterr().out
    # No checker is built: listing needs no address and no RPC call.
    assert FakeChecker.instances == []
    from multichain_wallet.chains import CHAINS
    assert f"Supported chains ({len(CHAINS)}):" in out
    for key, chain in CHAINS.items():
        assert chain.name in out
        assert chain.symbol in out
        assert str(chain.chain_id) in out
        assert ("EVM" if chain.is_evm else "non-EVM") in out


def test_list_chains_needs_no_address_and_ignores_bad_timeout(capsys):
    # --list-chains short-circuits before address/timeout validation.
    main(["--list-chains", "--timeout", "0"])
    assert "Supported chains" in capsys.readouterr().out


def test_list_chains_row_fields_are_present(capsys):
    main(["--list-chains"])
    out = capsys.readouterr().out
    assert "Ethereum" in out and "ETH" in out
    assert "Solana" in out and "SOL" in out and "non-EVM" in out
    assert "Bitcoin" in out and "BTC" in out
    assert "HyperEVM" in out and "999" in out


# ── Exit codes (real checker: validation fails before any RPC call) ──────

def test_bad_address_exits_1(monkeypatch, capsys):
    monkeypatch.setattr(cli_mod, "WalletChecker", WalletChecker)
    with pytest.raises(SystemExit) as exc:
        main(["not-an-address"])
    assert exc.value.code == 1
    assert "Invalid wallet address" in capsys.readouterr().err


def test_unknown_chain_exits_1(monkeypatch, capsys):
    monkeypatch.setattr(cli_mod, "WalletChecker", WalletChecker)
    with pytest.raises(SystemExit) as exc:
        main([EVM_ADDRESS, "-c", "notachain"])
    assert exc.value.code == 1
    assert "Unknown chains" in capsys.readouterr().err


def test_empty_chain_selection_exits_1(monkeypatch, capsys):
    # `-c` with no values parses to [] — must fail fast, not print
    # "across 0 chains" and then blame the (valid) address.
    monkeypatch.setattr(cli_mod, "WalletChecker", WalletChecker)
    with pytest.raises(SystemExit) as exc:
        main([EVM_ADDRESS, "-c"])
    assert exc.value.code == 1
    assert "No chains selected" in capsys.readouterr().err
