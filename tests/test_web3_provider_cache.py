"""Web3 provider cache tests — no network access.

Covers the Day 21 backlog item:
- _evm_balance used to build a new Web3(HTTPProvider(...)) on every
  call, so repeated checks (e.g. Day 10 multi-address) rebuilt the
  connection per chain per address.
- WalletChecker now caches one provider per chain on the instance;
  the provider constructor must run once per chain, no matter how
  many balances are queried through it.
"""

import pytest

from multichain_wallet import checker as checker_mod
from multichain_wallet.checker import WalletChecker

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"
OTHER_ADDRESS = "0x0000000000000000000000000000000000000000"


class _FakeEth:
    def __init__(self, wei):
        self._wei = wei

    def get_balance(self, _address):
        return self._wei


class CountingWeb3:
    """Stand-in for web3.Web3 that counts provider constructions."""

    instances_created = 0
    wei = 1_500_000_000_000_000_000  # 1.5 ETH

    def __init__(self, _provider):
        type(self).instances_created += 1
        self.eth = _FakeEth(CountingWeb3.wei)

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
def _patch_web3(monkeypatch):
    monkeypatch.setattr(checker_mod, "Web3", CountingWeb3)
    monkeypatch.setattr(checker_mod.time, "sleep", lambda _s: None)
    CountingWeb3.instances_created = 0
    CountingWeb3.wei = 1_500_000_000_000_000_000


def test_same_chain_checked_twice_builds_one_provider():
    checker = WalletChecker(chains=["ethereum"])
    first = checker.check(EVM_ADDRESS, "ethereum")
    second = checker.check(OTHER_ADDRESS, "ethereum")
    assert first.balance == pytest.approx(1.5)
    assert second.balance == pytest.approx(1.5)
    assert CountingWeb3.instances_created == 1


def test_each_chain_gets_its_own_provider_once():
    checker = WalletChecker(chains=["ethereum", "bsc"])
    checker.check(EVM_ADDRESS, "ethereum")
    checker.check(EVM_ADDRESS, "bsc")
    checker.check(EVM_ADDRESS, "ethereum")
    checker.check(EVM_ADDRESS, "bsc")
    assert CountingWeb3.instances_created == 2


def test_check_all_builds_one_provider_per_chain():
    checker = WalletChecker(chains=["ethereum", "bsc", "polygon"])
    summary = checker.check_all(EVM_ADDRESS)
    assert summary.errors == 0
    assert summary.total_chains_checked == 3
    assert CountingWeb3.instances_created == 3


def test_repeated_check_all_reuses_providers():
    # The multi-address case: the same checker instance serves a second
    # wallet without rebuilding any provider.
    checker = WalletChecker(chains=["ethereum", "bsc"])
    checker.check_all(EVM_ADDRESS)
    checker.check_all(OTHER_ADDRESS)
    assert CountingWeb3.instances_created == 2


def test_cache_is_per_instance_not_global():
    first = WalletChecker(chains=["ethereum"])
    first.check(EVM_ADDRESS, "ethereum")
    second = WalletChecker(chains=["ethereum"])
    second.check(EVM_ADDRESS, "ethereum")
    assert CountingWeb3.instances_created == 2


def test_failed_connection_still_caches_provider(monkeypatch):
    # A provider that reports "not connected" is still the cached one:
    # rebuilding it on every retry would not help, the endpoint is down.
    monkeypatch.setattr(CountingWeb3, "is_connected", lambda self: False)
    checker = WalletChecker(chains=["ethereum"], max_attempts=1)
    result = checker.check(EVM_ADDRESS, "ethereum")
    assert result.error is not None
    assert "Cannot connect" in result.error
    result2 = checker.check(EVM_ADDRESS, "ethereum")
    assert result2.error is not None
    assert CountingWeb3.instances_created == 1
