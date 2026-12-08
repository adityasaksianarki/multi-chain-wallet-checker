"""Bitcoin mempool balance tests — mocked Blockstream, no network.

Covers the Day 22 backlog item: `_bitcoin_balance` used to read only
`chain_stats`, so unconfirmed (mempool) funds were invisible. The
balance is now confirmed + mempool (funded - spent in each section).
"""

import pytest

from multichain_wallet import checker as checker_mod
from multichain_wallet.checker import WalletChecker

BTC_ADDRESS = "bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq"


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise checker_mod.requests.exceptions.HTTPError(
                f"{self.status_code} Error", response=self)

    def json(self):
        return self._payload


def _fake_get(payload):
    def fake_get(url, timeout=None):
        assert url.endswith(f"/address/{BTC_ADDRESS}")
        return FakeResponse(payload)
    return fake_get


def _check(payload, monkeypatch):
    monkeypatch.setattr(checker_mod.requests, "get", _fake_get(payload))
    result = WalletChecker(chains=["bitcoin"]).check(BTC_ADDRESS, "bitcoin")
    assert result.error is None
    return result.balance


def test_mempool_funded_adds_to_balance(monkeypatch):
    # 0.5 BTC confirmed + 0.1 BTC unconfirmed incoming = 0.6 BTC.
    payload = {
        "chain_stats": {"funded_txo_sum": 100_000_000, "spent_txo_sum": 50_000_000},
        "mempool_stats": {"funded_txo_sum": 10_000_000, "spent_txo_sum": 0},
    }
    assert _check(payload, monkeypatch) == pytest.approx(0.6)


def test_mempool_spent_subtracts_from_balance(monkeypatch):
    # 0.5 BTC confirmed + 0.1 BTC incoming - 0.05 BTC unconfirmed spend.
    payload = {
        "chain_stats": {"funded_txo_sum": 100_000_000, "spent_txo_sum": 50_000_000},
        "mempool_stats": {"funded_txo_sum": 10_000_000, "spent_txo_sum": 5_000_000},
    }
    assert _check(payload, monkeypatch) == pytest.approx(0.55)


def test_mempool_only_balance(monkeypatch):
    # Nothing confirmed yet, only an unconfirmed 0.25 BTC receipt.
    payload = {
        "chain_stats": {"funded_txo_sum": 0, "spent_txo_sum": 0},
        "mempool_stats": {"funded_txo_sum": 25_000_000, "spent_txo_sum": 0},
    }
    assert _check(payload, monkeypatch) == pytest.approx(0.25)


def test_missing_mempool_stats_falls_back_to_chain_only(monkeypatch):
    # Older-style payload without mempool_stats still works.
    payload = {
        "chain_stats": {"funded_txo_sum": 100_000_000, "spent_txo_sum": 50_000_000},
    }
    assert _check(payload, monkeypatch) == pytest.approx(0.5)


def test_unconfirmed_spend_can_make_net_negative(monkeypatch):
    # 0.1 BTC confirmed, unconfirmed spend of 0.15 BTC: the wallet
    # shows -0.05 BTC until the spend confirms or is dropped.
    payload = {
        "chain_stats": {"funded_txo_sum": 10_000_000, "spent_txo_sum": 0},
        "mempool_stats": {"funded_txo_sum": 0, "spent_txo_sum": 15_000_000},
    }
    assert _check(payload, monkeypatch) == pytest.approx(-0.05)
