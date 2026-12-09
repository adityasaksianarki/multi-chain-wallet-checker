"""ERC-20 --token tests with mocked Web3 — no network access.

Covers the Day 23 backlog item:
- a valid token returns the mocked balanceOf, scaled by the token's
  own decimals, with the token's on-chain symbol
- an invalid token contract address raises ValueError at construction
- a non-EVM chain selected with --token reports a clear error result
  instead of a native balance
- tokens that omit decimals()/symbol() fall back to 18 / "TOKEN"
- a reverting balanceOf surfaces as an error result on that chain
- the CLI passes --token through to WalletChecker and rejects a bad
  token address with exit 1
"""

import pytest

from multichain_wallet import checker as checker_mod
from multichain_wallet import cli as cli_mod
from multichain_wallet.checker import WalletChecker
from multichain_wallet.cli import main

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"
SOL_ADDRESS = "FoWN9yPBEM69ouGyEuBVJ9xRfwppcoip7ZaoGtuPBHgK"
# USDC on Ethereum (6 decimals) — used as the example token address.
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"


# ── Fakes ────────────────────────────────────────────────────────────────

class _FakeContractCall:
    def __init__(self, value, exc=None):
        self._value = value
        self._exc = exc

    def call(self):
        if self._exc is not None:
            raise self._exc
        return self._value


class _FakeContractFunctions:
    """balanceOf/decimals/symbol with class-level knobs per test."""

    balance_value = 2_500_000  # 2.5 USDC at 6 decimals
    decimals_value = 6
    symbol_value = "USDC"
    balance_exc = None
    decimals_exc = None
    symbol_exc = None

    def balanceOf(self, _address):
        return _FakeContractCall(_FakeContractFunctions.balance_value,
                                 _FakeContractFunctions.balance_exc)

    def decimals(self):
        return _FakeContractCall(_FakeContractFunctions.decimals_value,
                                 _FakeContractFunctions.decimals_exc)

    def symbol(self):
        return _FakeContractCall(_FakeContractFunctions.symbol_value,
                                 _FakeContractFunctions.symbol_exc)


class _FakeContract:
    def __init__(self):
        self.functions = _FakeContractFunctions()


class _FakeEth:
    def __init__(self):
        self.contract_address = None

    def contract(self, address, abi):
        self.contract_address = address
        return _FakeContract()


class FakeWeb3:
    """Stand-in for web3.Web3 with eth.contract support."""

    connected = True

    def __init__(self, _provider):
        self.eth = _FakeEth()

    @staticmethod
    def HTTPProvider(_url, request_kwargs=None):
        return ("provider", _url, request_kwargs)

    def is_connected(self):
        return FakeWeb3.connected

    @staticmethod
    def to_checksum_address(address):
        return address

    @staticmethod
    def from_wei(value, _unit):
        return value / 10**18


@pytest.fixture(autouse=True)
def _patch_web3(monkeypatch):
    monkeypatch.setattr(checker_mod, "Web3", FakeWeb3)
    monkeypatch.setattr(checker_mod.time, "sleep", lambda _s: None)
    FakeWeb3.connected = True
    _FakeContractFunctions.balance_value = 2_500_000
    _FakeContractFunctions.decimals_value = 6
    _FakeContractFunctions.symbol_value = "USDC"
    _FakeContractFunctions.balance_exc = None
    _FakeContractFunctions.decimals_exc = None
    _FakeContractFunctions.symbol_exc = None


# ── Checker ──────────────────────────────────────────────────────────────

def test_token_balance_uses_token_decimals_and_symbol():
    result = WalletChecker(chains=["ethereum"], token=USDC).check(EVM_ADDRESS, "ethereum")
    assert result.error is None
    assert result.balance == pytest.approx(2.5)
    assert result.symbol == "USDC"
    assert result.decimals == 6
    assert result.formatted_balance == "2.500000"
    assert result.chain_id == 1


def test_token_contract_address_is_passed_to_web3(monkeypatch):
    checker = WalletChecker(chains=["ethereum"], token=USDC)
    checker.check(EVM_ADDRESS, "ethereum")
    w3 = checker._web3_providers["ethereum"]
    assert w3.eth.contract_address == USDC


def test_invalid_token_address_raises_value_error():
    with pytest.raises(ValueError, match="Invalid token contract address"):
        WalletChecker(chains=["ethereum"], token="not-a-token")


def test_non_evm_chain_with_token_reports_clear_error():
    result = WalletChecker(chains=["solana"], token=USDC).check(SOL_ADDRESS, "solana")
    assert result.balance == 0
    assert result.error == "ERC-20 token balances are only supported on EVM chains"


def test_token_without_decimals_and_symbol_falls_back():
    _FakeContractFunctions.decimals_exc = RuntimeError("revert")
    _FakeContractFunctions.symbol_exc = RuntimeError("revert")
    result = WalletChecker(chains=["ethereum"], token=USDC).check(EVM_ADDRESS, "ethereum")
    assert result.error is None
    # 2,500,000 raw units at the fallback 18 decimals.
    assert result.balance == pytest.approx(2.5e-12)
    assert result.decimals == 18
    assert result.symbol == "TOKEN"


def test_token_balance_of_revert_returns_error_result():
    _FakeContractFunctions.balance_exc = RuntimeError("execution reverted")
    result = WalletChecker(chains=["ethereum"], token=USDC).check(EVM_ADDRESS, "ethereum")
    assert result.balance == 0
    assert result.error == "execution reverted"


def test_token_check_all_mixes_evm_success_and_non_evm_error():
    summary = WalletChecker(chains=["ethereum", "solana"], token=USDC).check_all(EVM_ADDRESS)
    assert summary.total_chains_checked == 2
    assert summary.errors == 1
    eth = next(r for r in summary.results if r.chain == "Ethereum")
    sol = next(r for r in summary.results if r.chain == "Solana")
    assert eth.balance == pytest.approx(2.5) and eth.error is None
    assert sol.error == "ERC-20 token balances are only supported on EVM chains"


# ── CLI ──────────────────────────────────────────────────────────────────

def test_cli_token_flag_passes_through(monkeypatch, capsys):
    class RecordingChecker(WalletChecker):
        instances = []

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            RecordingChecker.instances.append(self)

    monkeypatch.setattr(cli_mod, "WalletChecker", RecordingChecker)
    main([EVM_ADDRESS, "-c", "ethereum", "--token", USDC])
    assert RecordingChecker.instances[-1].token == USDC
    assert "USDC" in capsys.readouterr().out


def test_cli_invalid_token_exits_1(monkeypatch, capsys):
    monkeypatch.setattr(cli_mod, "WalletChecker", WalletChecker)
    with pytest.raises(SystemExit) as exc:
        main([EVM_ADDRESS, "--token", "not-a-token"])
    assert exc.value.code == 1
    assert "Invalid token contract address" in capsys.readouterr().err
