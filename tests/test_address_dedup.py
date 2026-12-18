"""Repeated-address deduplication tests (Day 33) — no network access.

The same address given twice (positionally, positional + ``--file``,
or twice in the file) used to be checked and printed twice, doubling
every RPC call. It is now checked once, first-seen order preserved.
EVM checksum-case variants collapse; case-sensitive base58
(Solana/Bitcoin) addresses only collapse on an exact repeat.
"""

import json

import pytest

from multichain_wallet import cli as cli_mod
from multichain_wallet.cli import main
from tests.test_cli import EVM_ADDRESS, FakeChecker
from tests.test_file_flag import SOLANA_ADDRESS

OTHER_EVM_ADDRESS = "0x0000000000000000000000000000000000000000"


@pytest.fixture(autouse=True)
def _fake_checker(monkeypatch):
    FakeChecker.instances.clear()
    monkeypatch.setattr(cli_mod, "WalletChecker", FakeChecker)
    yield
    FakeChecker.instances.clear()


def test_positional_duplicate_checked_once(capsys):
    main([EVM_ADDRESS, EVM_ADDRESS])
    assert FakeChecker.instances[-1].addresses == [EVM_ADDRESS]
    assert capsys.readouterr().out.count(f"Wallet: {EVM_ADDRESS}") == 1


def test_dedup_preserves_first_seen_order():
    main([OTHER_EVM_ADDRESS, EVM_ADDRESS, OTHER_EVM_ADDRESS, EVM_ADDRESS])
    assert FakeChecker.instances[-1].addresses == [
        OTHER_EVM_ADDRESS, EVM_ADDRESS,
    ]


def test_positional_and_file_duplicate_checked_once(tmp_path):
    path = tmp_path / "wallets.txt"
    path.write_text(f"{SOLANA_ADDRESS}\n{EVM_ADDRESS}\n", encoding="utf-8")
    main([EVM_ADDRESS, "--file", str(path)])
    assert FakeChecker.instances[-1].addresses == [EVM_ADDRESS, SOLANA_ADDRESS]


def test_duplicate_inside_file_checked_once(tmp_path):
    path = tmp_path / "wallets.txt"
    path.write_text(
        f"{EVM_ADDRESS}\n{EVM_ADDRESS}\n{SOLANA_ADDRESS}\n", encoding="utf-8"
    )
    main(["--file", str(path)])
    assert FakeChecker.instances[-1].addresses == [EVM_ADDRESS, SOLANA_ADDRESS]


def test_evm_checksum_case_variant_collapses_keeping_first_spelling():
    main([EVM_ADDRESS, EVM_ADDRESS.lower(), EVM_ADDRESS.upper().replace("0X", "0x")])
    assert FakeChecker.instances[-1].addresses == [EVM_ADDRESS]


def test_base58_case_variant_is_a_different_address():
    # Solana/Bitcoin addresses are case-sensitive: a case variant is a
    # different wallet and must not be dropped.
    variant = SOLANA_ADDRESS.swapcase()
    main([SOLANA_ADDRESS, variant])
    assert FakeChecker.instances[-1].addresses == [SOLANA_ADDRESS, variant]


def test_dedup_to_one_address_json_stays_single_object(capsys):
    main([EVM_ADDRESS, EVM_ADDRESS, "--json"])
    out = json.loads(capsys.readouterr().out)
    assert isinstance(out, dict)
    assert out["address"] == EVM_ADDRESS


def test_distinct_addresses_unchanged():
    main([EVM_ADDRESS, OTHER_EVM_ADDRESS, SOLANA_ADDRESS])
    assert FakeChecker.instances[-1].addresses == [
        EVM_ADDRESS, OTHER_EVM_ADDRESS, SOLANA_ADDRESS,
    ]
