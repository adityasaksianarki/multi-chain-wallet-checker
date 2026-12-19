"""Library-level validation of timeout/max_workers (Day 34).

The CLI rejects non-positive --timeout/--workers (Days 8/31), but
WalletChecker used as a library let timeout=0 / check_all(max_workers=0)
reach requests/ThreadPoolExecutor and fail obscurely. Both now raise
ValueError up front.
"""

import pytest

from multichain_wallet.checker import BalanceResult, WalletChecker

EVM_ADDR = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"


@pytest.mark.parametrize("timeout", [0, -1])
def test_non_positive_timeout_rejected(timeout):
    with pytest.raises(ValueError, match="timeout must be a positive"):
        WalletChecker(timeout=timeout)


def test_positive_timeout_kept():
    assert WalletChecker(timeout=30).timeout == 30
    assert WalletChecker().timeout == 15


@pytest.mark.parametrize("max_workers", [0, -1])
def test_non_positive_max_workers_rejected(max_workers):
    checker = WalletChecker(chains=["ethereum"])
    with pytest.raises(ValueError, match="max_workers must be a positive"):
        checker.check_all(EVM_ADDR, max_workers=max_workers)


def test_positive_max_workers_runs(monkeypatch):
    checker = WalletChecker(chains=["ethereum", "bsc"])
    monkeypatch.setattr(
        checker, "_check_single",
        lambda address, name: BalanceResult(
            chain=name, symbol="ETH", balance=1.0, explorer_url="https://example.com",
        ),
    )
    summary = checker.check_all(EVM_ADDR, max_workers=1)
    assert summary.total_chains_checked == 2
    assert summary.errors == 0
