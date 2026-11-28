"""Chain-alias tests — Day 12 backlog item: short/common chain names
(`bnb` -> `bsc`, `eth` -> `ethereum`, ...) are accepted anywhere a chain
name is given (CLI -c, WalletChecker, check()), case-insensitively, and
resolve to the canonical chain. Unknown names still error.
"""

import pytest

from multichain_wallet import checker as checker_mod
from multichain_wallet.chains import CHAINS, CHAIN_ALIASES, normalize_chain_name
from multichain_wallet.checker import WalletChecker
from multichain_wallet.cli import main
from tests.test_checker import FakeWeb3

EVM_ADDRESS = "0x742d35Cc6634C0532925a3b844Bc454e4438f44e"


@pytest.fixture(autouse=True)
def _patch_web3(monkeypatch):
    monkeypatch.setattr(checker_mod, "Web3", FakeWeb3)
    FakeWeb3.connected = True
    FakeWeb3.exc = None
    FakeWeb3.wei = 1_500_000_000_000_000_000  # 1.5 ETH
    yield


# ── normalize_chain_name ─────────────────────────────────────────────────

def test_every_alias_resolves_to_a_canonical_chain():
    assert CHAIN_ALIASES  # the table must not be empty
    for alias, target in CHAIN_ALIASES.items():
        assert target in CHAINS, f"alias {alias!r} points at unknown chain {target!r}"
        assert normalize_chain_name(alias) == target


def test_aliases_do_not_collide_with_canonical_names():
    assert set(CHAIN_ALIASES) & set(CHAINS) == set()


def test_canonical_names_pass_through_unchanged():
    for name in CHAINS:
        assert normalize_chain_name(name) == name


def test_unknown_names_pass_through_unchanged():
    assert normalize_chain_name("notachain") == "notachain"


def test_aliases_are_case_insensitive():
    assert normalize_chain_name("ETH") == "ethereum"
    assert normalize_chain_name("BnB") == "bsc"
    assert normalize_chain_name("MATIC") == "polygon"
    assert normalize_chain_name("Sol") == "solana"


# ── WalletChecker ────────────────────────────────────────────────────────

def test_wallet_checker_accepts_aliases():
    checker = WalletChecker(chains=["eth", "BNB", "matic", "sol"])
    assert checker.chains == ["ethereum", "bsc", "polygon", "solana"]


def test_wallet_checker_unknown_name_still_errors():
    with pytest.raises(ValueError) as exc:
        WalletChecker(chains=["eth", "notachain"])
    assert "Unknown chains" in str(exc.value)
    assert "notachain" in str(exc.value)


def test_check_single_chain_by_alias():
    checker = WalletChecker(chains=["eth"])
    result = checker.check(EVM_ADDRESS, "eth")
    assert result.chain == "Ethereum"
    assert result.balance == 1.5
    assert result.error is None


# ── CLI (real checker: validation fails before any RPC call) ─────────────

def test_cli_accepts_alias_for_bad_address(capsys):
    # A bad address with -c eth must fail on the address, not on the
    # chain name — proving the alias resolved before validation.
    with pytest.raises(SystemExit) as exc:
        main(["not-an-address", "-c", "eth", "bnb"])
    assert exc.value.code == 1
    assert "Invalid wallet address" in capsys.readouterr().err


def test_cli_unknown_chain_still_exits_1(capsys):
    with pytest.raises(SystemExit) as exc:
        main([EVM_ADDRESS, "-c", "notachain"])
    assert exc.value.code == 1
    assert "Unknown chains" in capsys.readouterr().err
