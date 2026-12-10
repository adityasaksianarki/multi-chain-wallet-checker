"""--file flag tests (Day 24) — no network access.

Covers:
- one address per line, blank lines and `#` comments skipped
- EVM + Solana addresses from a file are each checked once, one
  table/JSON block per wallet (mocked checker, no RPC calls)
- positional addresses combine with the file's, positional first
- missing file exits 1, file with no addresses exits 1
- --file short-circuits before any check (no checker built on failure)
"""

import json

import pytest

from multichain_wallet import cli as cli_mod
from multichain_wallet.cli import main
from tests.test_cli import EVM_ADDRESS, FakeChecker

# A valid-looking Solana address (base58, decodes to 32 bytes).
SOLANA_ADDRESS = "DYw8jCTfwHNRJhhmFcbXvVDTqWMEVFBX6ZKUmG5CNSKK"


@pytest.fixture(autouse=True)
def _fake_checker(monkeypatch):
    FakeChecker.instances.clear()
    monkeypatch.setattr(cli_mod, "WalletChecker", FakeChecker)
    yield
    FakeChecker.instances.clear()


def _write_file(tmp_path, content, name="wallets.txt"):
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return str(path)


# ── File parsing ─────────────────────────────────────────────────────────

def test_file_with_two_addresses_checks_each_once(tmp_path, capsys):
    path = _write_file(tmp_path, f"{EVM_ADDRESS}\n{SOLANA_ADDRESS}\n")
    main(["--file", path])
    checker = FakeChecker.instances[-1]
    assert checker.addresses == [EVM_ADDRESS, SOLANA_ADDRESS]
    out = capsys.readouterr().out
    assert f"Wallet: {EVM_ADDRESS}" in out
    assert f"Wallet: {SOLANA_ADDRESS}" in out


def test_file_skips_blank_lines_and_comments(tmp_path, capsys):
    path = _write_file(
        tmp_path,
        f"# my wallets\n\n  {EVM_ADDRESS}  \n\n# second one\n{SOLANA_ADDRESS}\n\n",
    )
    main(["--file", path])
    assert FakeChecker.instances[-1].addresses == [EVM_ADDRESS, SOLANA_ADDRESS]


def test_file_json_output_is_a_list(tmp_path, capsys):
    path = _write_file(tmp_path, f"{EVM_ADDRESS}\n{SOLANA_ADDRESS}\n")
    main(["--file", path, "--json"])
    out = json.loads(capsys.readouterr().out)
    assert isinstance(out, list)
    assert [o["address"] for o in out] == [EVM_ADDRESS, SOLANA_ADDRESS]


def test_file_single_address_json_stays_a_single_object(tmp_path, capsys):
    path = _write_file(tmp_path, f"{EVM_ADDRESS}\n")
    main(["--file", path, "--json"])
    out = json.loads(capsys.readouterr().out)
    assert isinstance(out, dict)
    assert out["address"] == EVM_ADDRESS


def test_positional_and_file_addresses_combine_positional_first(tmp_path, capsys):
    path = _write_file(tmp_path, f"{SOLANA_ADDRESS}\n")
    main([EVM_ADDRESS, "--file", path])
    assert FakeChecker.instances[-1].addresses == [EVM_ADDRESS, SOLANA_ADDRESS]


# ── Failure paths ────────────────────────────────────────────────────────

def test_missing_file_exits_1_and_builds_no_checker(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--file", str(tmp_path / "does-not-exist.txt")])
    assert exc.value.code == 1
    assert "Cannot read address file" in capsys.readouterr().err
    assert FakeChecker.instances == []


def test_empty_file_exits_1(tmp_path, capsys):
    path = _write_file(tmp_path, "")
    with pytest.raises(SystemExit) as exc:
        main(["--file", path])
    assert exc.value.code == 1
    assert "No addresses found" in capsys.readouterr().err


def test_comments_only_file_exits_1(tmp_path, capsys):
    path = _write_file(tmp_path, "# nothing here\n\n# still nothing\n")
    with pytest.raises(SystemExit) as exc:
        main(["--file", path])
    assert exc.value.code == 1
    assert "No addresses found" in capsys.readouterr().err
