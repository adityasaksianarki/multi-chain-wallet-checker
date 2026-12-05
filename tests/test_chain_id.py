"""chain_id tests — no network access.

Covers the Day 19 backlog item: `BalanceResult` carries the chain id
from `Chain.chain_id` (populated in `_check_single`, success and error
paths alike) and the CLI `--json` balances array includes it.
Non-EVM chains (solana, bitcoin) use the 0 sentinel, matching the
`chain_id=0` already in CHAINS for them.
"""

import requests
import pytest

from multichain_wallet import checker as checker_mod
from multichain_wallet.checker import BalanceResult, WalletChecker, WalletSummary
from multichain_wallet.cli import _summary_to_json

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"
SOL_ADDRESS = "FoWN9yPBEM69ouGyEuBVJ9xRfwppcoip7ZaoGtuPBHgK"
BTC_ADDRESS = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"


# ── Fakes (same shape as tests/test_checker.py) ───────────────────────────

class _FakeEth:
    def __init__(self, wei, exc=None):
        self._wei = wei
        self._exc = exc

    def get_balance(self, _address):
        if self._exc is not None:
            raise self._exc
        return self._wei


class FakeWeb3:
    connected = True
    wei = 1_500_000_000_000_000_000  # 1.5 ETH
    exc = None

    def __init__(self, _provider):
        self.eth = _FakeEth(FakeWeb3.wei, FakeWeb3.exc)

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


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


@pytest.fixture(autouse=True)
def _patch_web3(monkeypatch):
    monkeypatch.setattr(checker_mod, "Web3", FakeWeb3)
    monkeypatch.setattr(checker_mod.time, "sleep", lambda _s: None)
    FakeWeb3.connected = True
    FakeWeb3.wei = 1_500_000_000_000_000_000
    FakeWeb3.exc = None


# ── BalanceResult carries the chain id ────────────────────────────────────

def test_evm_result_carries_chain_id():
    result = WalletChecker(chains=["ethereum"]).check(EVM_ADDRESS, "ethereum")
    assert result.error is None
    assert result.chain_id == 1


def test_bsc_result_carries_chain_id():
    result = WalletChecker(chains=["bsc"]).check(EVM_ADDRESS, "bsc")
    assert result.error is None
    assert result.chain_id == 56


def test_non_evm_results_use_zero_sentinel(monkeypatch):
    def fake_post(_url, json=None, timeout=None):
        return FakeResponse({"result": {"value": 2_500_000_000}})

    def fake_get(_url, timeout=None):
        return FakeResponse({
            "chain_stats": {"funded_txo_sum": 100_000_000, "spent_txo_sum": 50_000_000},
        })

    monkeypatch.setattr(checker_mod.requests, "post", fake_post)
    monkeypatch.setattr(checker_mod.requests, "get", fake_get)
    sol = WalletChecker(chains=["solana"]).check(SOL_ADDRESS, "solana")
    btc = WalletChecker(chains=["bitcoin"]).check(BTC_ADDRESS, "bitcoin")
    assert sol.error is None and sol.chain_id == 0
    assert btc.error is None and btc.chain_id == 0


def test_error_result_still_carries_chain_id():
    # An unreachable RPC must not lose the chain id: the error result
    # goes through the same `_check_single` path.
    FakeWeb3.connected = False
    result = WalletChecker(chains=["ethereum"]).check(EVM_ADDRESS, "ethereum")
    assert result.balance == 0
    assert result.error is not None
    assert result.chain_id == 1


def test_unknown_chain_result_keeps_default_chain_id():
    result = WalletChecker(chains=["ethereum"]).check(EVM_ADDRESS, "notachain")
    assert result.error == "Unknown chain: notachain"
    assert result.chain_id == 0


# ── JSON output includes chain_id ─────────────────────────────────────────

def test_json_balances_include_chain_id():
    summary = WalletSummary(
        address=EVM_ADDRESS,
        results=[
            BalanceResult(
                chain="Ethereum", symbol="ETH", balance=1.5,
                explorer_url=f"https://etherscan.io/address/{EVM_ADDRESS}",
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
    out = _summary_to_json(summary)
    assert out["balances"][0]["chain_id"] == 1
    assert out["balances"][1]["chain_id"] == 0
    # No other JSON field changed shape.
    assert out["balances"][0]["chain"] == "Ethereum"
    assert out["balances"][0]["balance"] == 1.5
