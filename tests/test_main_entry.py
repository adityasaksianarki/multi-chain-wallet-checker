"""Tests for the `python -m multichain_wallet` entry point (Day 17).

Before this fix there was no `__main__.py`, so `python -m
multichain_wallet` failed with "No module named
multichain_wallet.__main__" even though the `multichain` console script
worked. These tests exercise the real module entry point as a
subprocess — the only way to verify `-m` dispatch — so they run the
interpreter, not the in-process `main()` used by test_cli.py.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run_module(*args):
    return subprocess.run(
        [sys.executable, "-m", "multichain_wallet", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_module_entry_point_help_exits_0():
    result = _run_module("--help")
    assert result.returncode == 0
    assert "usage: multichain" in result.stdout
    assert "--timeout" in result.stdout


def test_module_entry_point_missing_address_exits_2():
    result = _run_module()
    assert result.returncode == 2  # argparse usage error
    assert "address" in result.stderr


def test_module_entry_point_version_exits_0():
    from multichain_wallet import __version__

    result = _run_module("--version")
    assert result.returncode == 0
    assert __version__ in result.stdout
