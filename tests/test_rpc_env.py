"""Custom-RPC env-var override tests — no network access.

Covers the Day 13 backlog item: the README documents ETH_RPC_URL /
SOL_RPC_URL overrides, but chains.py had no env-var handling at all.
Every chain now honours <CHAIN_KEY>_RPC_URL, with the two short
documented names (ETH_RPC_URL, SOL_RPC_URL) taking precedence.
"""

import pytest

from multichain_wallet import chains as chains_mod
from multichain_wallet import checker as checker_mod
from multichain_wallet.chains import (
    CHAINS,
    apply_rpc_overrides,
    reset_rpc_urls,
    resolve_rpc_url,
    rpc_env_var,
)
from multichain_wallet.checker import WalletChecker

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"

ALL_RPC_VARS = [rpc_env_var(key) for key in CHAINS] + ["ETH_RPC_URL", "SOL_RPC_URL"]


@pytest.fixture(autouse=True)
def _clean_rpc_env(monkeypatch):
    """Start each test with no RPC env vars and the default URLs; restore
    the defaults afterwards so other test files see the built-in table."""
    for var in ALL_RPC_VARS:
        monkeypatch.delenv(var, raising=False)
    reset_rpc_urls()
    yield
    reset_rpc_urls()


def test_rpc_env_var_names():
    assert rpc_env_var("ethereum") == "ETH_RPC_URL"
    assert rpc_env_var("solana") == "SOL_RPC_URL"
    assert rpc_env_var("bsc") == "BSC_RPC_URL"
    assert rpc_env_var("polygon") == "POLYGON_RPC_URL"
    assert rpc_env_var("bitcoin") == "BITCOIN_RPC_URL"


def test_defaults_unchanged_when_no_env_set():
    apply_rpc_overrides()
    assert CHAINS["ethereum"].rpc_url == "https://ethereum-rpc.publicnode.com"
    assert CHAINS["solana"].rpc_url == "https://api.mainnet-beta.solana.com"
    assert CHAINS["bitcoin"].rpc_url == "https://blockstream.info/api"


def test_eth_rpc_url_overrides_ethereum(monkeypatch):
    monkeypatch.setenv("ETH_RPC_URL", "https://eth-mainnet.g.alchemy.com/v2/KEY")
    apply_rpc_overrides()
    assert CHAINS["ethereum"].rpc_url == "https://eth-mainnet.g.alchemy.com/v2/KEY"


def test_sol_rpc_url_overrides_solana(monkeypatch):
    monkeypatch.setenv("SOL_RPC_URL", "https://my-solana-rpc.example")
    apply_rpc_overrides()
    assert CHAINS["solana"].rpc_url == "https://my-solana-rpc.example"


def test_generic_chain_key_var_overrides_any_chain(monkeypatch):
    monkeypatch.setenv("BSC_RPC_URL", "https://my-bsc-rpc.example")
    monkeypatch.setenv("POLYGON_RPC_URL", "https://my-polygon-rpc.example")
    monkeypatch.setenv("BITCOIN_RPC_URL", "https://my-btc-rpc.example/api")
    apply_rpc_overrides()
    assert CHAINS["bsc"].rpc_url == "https://my-bsc-rpc.example"
    assert CHAINS["polygon"].rpc_url == "https://my-polygon-rpc.example"
    assert CHAINS["bitcoin"].rpc_url == "https://my-btc-rpc.example/api"


def test_empty_env_value_is_ignored(monkeypatch):
    monkeypatch.setenv("ETH_RPC_URL", "")
    apply_rpc_overrides()
    assert CHAINS["ethereum"].rpc_url == "https://ethereum-rpc.publicnode.com"


def test_documented_alias_beats_generic_form(monkeypatch):
    monkeypatch.setenv("ETH_RPC_URL", "https://alias.example")
    monkeypatch.setenv("ETHEREUM_RPC_URL", "https://generic.example")
    assert resolve_rpc_url("ethereum") == "https://alias.example"


def test_resolve_rpc_url_unknown_chain_raises():
    with pytest.raises(KeyError):
        resolve_rpc_url("not-a-chain")


def test_reset_rpc_urls_restores_defaults(monkeypatch):
    monkeypatch.setenv("ETH_RPC_URL", "https://custom.example")
    apply_rpc_overrides()
    assert CHAINS["ethereum"].rpc_url == "https://custom.example"
    reset_rpc_urls()
    assert CHAINS["ethereum"].rpc_url == "https://ethereum-rpc.publicnode.com"


class _CapturingWeb3:
    """Fake Web3 that records the URL its HTTPProvider was built with."""

    last_url = None
    wei = 1_500_000_000_000_000_000  # 1.5 ETH

    def __init__(self, _provider):
        self.eth = self

    @staticmethod
    def HTTPProvider(url, request_kwargs=None):
        _CapturingWeb3.last_url = url
        return ("provider", url, request_kwargs)

    def is_connected(self):
        return True

    def get_balance(self, _address):
        return _CapturingWeb3.wei

    @staticmethod
    def to_checksum_address(address):
        return address

    @staticmethod
    def from_wei(value, _unit):
        return value / 10**18


def test_checker_uses_overridden_rpc_url(monkeypatch):
    monkeypatch.setenv("ETH_RPC_URL", "https://override.example/rpc")
    apply_rpc_overrides()
    monkeypatch.setattr(checker_mod, "Web3", _CapturingWeb3)
    result = WalletChecker(chains=["ethereum"]).check(EVM_ADDRESS, "ethereum")
    assert result.error is None
    assert result.balance == 1.5
    assert _CapturingWeb3.last_url == "https://override.example/rpc"
