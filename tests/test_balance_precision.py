"""Balance display precision tests — no network access.

Covers the Day 14 backlog item:
- `_format_table` used to hardcode `:.6f`, so a 1-satoshi balance
  (0.00000001 BTC, decimals=8) printed as 0.000000 while still
  counting as non-zero. Each balance is now rendered with its own
  chain's decimals.
- `BalanceResult.formatted_balance` uses the per-chain decimals;
  `WalletChecker._check_single` populates them from CHAINS.
"""

import pytest

from multichain_wallet import checker as checker_mod
from multichain_wallet.checker import BalanceResult, WalletChecker, WalletSummary
from multichain_wallet.cli import _format_table

BTC_ADDRESS = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"
SOL_ADDRESS = "FoWN9yPBEM69ouGyEuBVJ9xRfwppcoip7ZaoGtuPBHgK"
EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"


def _summary_with(result: BalanceResult) -> WalletSummary:
    return WalletSummary(
        address="addr", results=[result], total_chains_checked=1, errors=0,
    )


# ── Table formatting ─────────────────────────────────────────────────────

def test_one_satoshi_renders_as_0_00000001_not_0_000000():
    table = _format_table(_summary_with(BalanceResult(
        chain="Bitcoin", symbol="BTC", balance=1e-8,
        explorer_url=f"https://blockstream.info/address/{BTC_ADDRESS}",
        decimals=8,
    )))
    assert "0.00000001" in table
    assert "0.000000 " not in table  # the old truncated rendering


def test_ethereum_uses_18_decimals():
    table = _format_table(_summary_with(BalanceResult(
        chain="Ethereum", symbol="ETH", balance=1.5,
        explorer_url="https://etherscan.io/address/x", decimals=18,
    )))
    assert "1.500000000000000000" in table


def test_solana_uses_9_decimals():
    table = _format_table(_summary_with(BalanceResult(
        chain="Solana", symbol="SOL", balance=2.5,
        explorer_url="https://solscan.io/address/x", decimals=9,
    )))
    assert "2.500000000" in table


def test_formatted_balance_defaults_to_18_decimals():
    # BalanceResult built without decimals (e.g. by older call sites)
    # keeps the historic EVM precision.
    assert BalanceResult(
        chain="Ethereum", symbol="ETH", balance=1.5, explorer_url="",
    ).formatted_balance == "1.500000000000000000"


# ── Checker populates decimals from CHAINS ───────────────────────────────

class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


def test_bitcoin_check_carries_8_decimals_and_formats_1_sat(monkeypatch):
    def fake_get(url, timeout=None):
        return FakeResponse({
            "chain_stats": {"funded_txo_sum": 1, "spent_txo_sum": 0},
            "mempool_stats": {"funded_txo_sum": 0, "spent_txo_sum": 0},
        })

    monkeypatch.setattr(checker_mod.requests, "get", fake_get)
    result = WalletChecker(chains=["bitcoin"]).check(BTC_ADDRESS, "bitcoin")
    assert result.error is None
    assert result.balance == pytest.approx(1e-8)
    assert result.decimals == 8
    assert result.formatted_balance == "0.00000001"


def test_solana_check_carries_9_decimals(monkeypatch):
    def fake_post(_url, json=None, timeout=None):
        return FakeResponse({"result": {"value": 2_500_000_000}})

    monkeypatch.setattr(checker_mod.requests, "post", fake_post)
    result = WalletChecker(chains=["solana"]).check(SOL_ADDRESS, "solana")
    assert result.error is None
    assert result.balance == pytest.approx(2.5)
    assert result.decimals == 9
    assert result.formatted_balance == "2.500000000"


def test_evm_check_carries_18_decimals(monkeypatch):
    class _FakeEth:
        def get_balance(self, _address):
            return 1_500_000_000_000_000_000

    class FakeWeb3:
        def __init__(self, _provider):
            self.eth = _FakeEth()

        @staticmethod
        def HTTPProvider(_url, request_kwargs=None):
            return ("provider", _url, request_kwargs)

        def is_connected(self):
            return True

        @staticmethod
        def to_checksum_address(address):
            return address

        @staticmethod
        def from_wei(value, _unit):
            return value / 10**18

    monkeypatch.setattr(checker_mod, "Web3", FakeWeb3)
    result = WalletChecker(chains=["ethereum"]).check(EVM_ADDRESS, "ethereum")
    assert result.error is None
    assert result.balance == pytest.approx(1.5)
    assert result.decimals == 18
    assert result.formatted_balance == "1.500000000000000000"
