"""Retry-with-backoff tests — mocked Web3/requests, no network access.

Covers the Day 9 backlog item:
- transient failures (dropped connection, 5xx) are retried up to 3
  attempts and succeed if the RPC recovers
- after 3 failed attempts the chain reports an error result
- non-transient failures (RPC-level "error" payload, 4xx HTTP) are
  NOT retried — exactly one attempt
- backoff sleeps grow exponentially: retry_delay, 2*retry_delay
"""

import requests
import pytest

from multichain_wallet import checker as checker_mod
from multichain_wallet.checker import WalletChecker

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"
SOL_ADDRESS = "FoWN9yPBEM69ouGyEuBVJ9xRfwppcoip7ZaoGtuPBHgK"
BTC_ADDRESS = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(
                f"HTTP {self.status_code}", response=self)

    def json(self):
        return self._payload


class _FlakyEth:
    """get_balance fails `fail_times` times, then returns the balance."""

    calls = 0
    fail_times = 0
    wei = 1_500_000_000_000_000_000  # 1.5 ETH

    def get_balance(self, _address):
        _FlakyEth.calls += 1
        if _FlakyEth.calls <= _FlakyEth.fail_times:
            raise requests.exceptions.ConnectionError("connection reset")
        return _FlakyEth.wei


class FlakyWeb3:
    def __init__(self, _provider):
        self.eth = _FlakyEth()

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


@pytest.fixture(autouse=True)
def _patch_web3_and_sleep(monkeypatch):
    monkeypatch.setattr(checker_mod, "Web3", FlakyWeb3)
    monkeypatch.setattr(checker_mod.time, "sleep", lambda _s: None)
    _FlakyEth.calls = 0
    _FlakyEth.fail_times = 0


def _checker(chains, **kwargs):
    # retry_delay=0 keeps the suite fast; backoff timing is covered
    # separately in test_backoff_sleeps_grow_exponentially.
    kwargs.setdefault("retry_delay", 0)
    return WalletChecker(chains=chains, **kwargs)


# ── Transient failure then recovery ──────────────────────────────────────

def test_evm_retries_transient_failure_then_succeeds():
    _FlakyEth.fail_times = 2
    result = _checker(["ethereum"]).check(EVM_ADDRESS, "ethereum")
    assert result.error is None
    assert result.balance == pytest.approx(1.5)
    assert _FlakyEth.calls == 3  # 2 failures + 1 success


def test_solana_retries_connection_error_then_succeeds(monkeypatch):
    calls = {"n": 0}

    def fake_post(_url, json=None, timeout=None):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise requests.exceptions.ConnectionError("reset by peer")
        return FakeResponse({"result": {"value": 2_500_000_000}})

    monkeypatch.setattr(checker_mod.requests, "post", fake_post)
    result = _checker(["solana"]).check(SOL_ADDRESS, "solana")
    assert result.error is None
    assert result.balance == pytest.approx(2.5)
    assert calls["n"] == 3


def test_bitcoin_retries_503_then_succeeds(monkeypatch):
    calls = {"n": 0}

    def fake_get(_url, timeout=None):
        calls["n"] += 1
        if calls["n"] <= 2:
            return FakeResponse({}, status=503)
        return FakeResponse({
            "chain_stats": {"funded_txo_sum": 100_000_000, "spent_txo_sum": 50_000_000},
        })

    monkeypatch.setattr(checker_mod.requests, "get", fake_get)
    result = _checker(["bitcoin"]).check(BTC_ADDRESS, "bitcoin")
    assert result.error is None
    assert result.balance == pytest.approx(0.5)
    assert calls["n"] == 3


# ── Retries exhausted ────────────────────────────────────────────────────

def test_evm_gives_up_after_three_attempts():
    _FlakyEth.fail_times = 99
    result = _checker(["ethereum"]).check(EVM_ADDRESS, "ethereum")
    assert result.balance == 0
    assert "connection reset" in result.error
    assert _FlakyEth.calls == 3  # max 3 attempts, no more


def test_max_attempts_one_means_no_retry():
    _FlakyEth.fail_times = 99
    result = _checker(["ethereum"], max_attempts=1).check(EVM_ADDRESS, "ethereum")
    assert result.balance == 0
    assert _FlakyEth.calls == 1


# ── Non-transient failures are NOT retried ───────────────────────────────

def test_solana_rpc_error_payload_is_not_retried(monkeypatch):
    calls = {"n": 0}

    def fake_post(_url, json=None, timeout=None):
        calls["n"] += 1
        return FakeResponse({"error": {"message": "Invalid param: address"}})

    monkeypatch.setattr(checker_mod.requests, "post", fake_post)
    result = _checker(["solana"]).check(SOL_ADDRESS, "solana")
    assert result.balance == 0
    assert result.error == "Invalid param: address"
    assert calls["n"] == 1


def test_bitcoin_404_is_not_retried(monkeypatch):
    calls = {"n": 0}

    def fake_get(_url, timeout=None):
        calls["n"] += 1
        return FakeResponse({}, status=404)

    monkeypatch.setattr(checker_mod.requests, "get", fake_get)
    result = _checker(["bitcoin"]).check(BTC_ADDRESS, "bitcoin")
    assert result.balance == 0
    assert "404" in result.error
    assert calls["n"] == 1


# ── Backoff timing ───────────────────────────────────────────────────────

def test_backoff_sleeps_grow_exponentially(monkeypatch):
    sleeps = []
    monkeypatch.setattr(checker_mod.time, "sleep", sleeps.append)
    _FlakyEth.fail_times = 99
    # Default retry_delay=0.5 → sleeps 0.5s then 1.0s before giving up.
    result = WalletChecker(chains=["ethereum"]).check(EVM_ADDRESS, "ethereum")
    assert result.error is not None
    assert sleeps == [0.5, 1.0]


def test_custom_retry_delay_is_respected(monkeypatch):
    sleeps = []
    monkeypatch.setattr(checker_mod.time, "sleep", sleeps.append)
    _FlakyEth.fail_times = 99
    result = WalletChecker(chains=["ethereum"], retry_delay=0.25).check(
        EVM_ADDRESS, "ethereum")
    assert result.error is not None
    assert sleeps == [0.25, 0.5]
