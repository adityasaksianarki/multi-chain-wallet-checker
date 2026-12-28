"""CLI entry point — `multichain` command."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys

from multichain_wallet import __version__
from multichain_wallet.checker import WalletChecker
from multichain_wallet.chains import CHAIN_ALIASES, CHAINS


def _sort_results(results, sort: str = "chain"):
    """Order results for display.

    "chain" (default) keeps the checker's chain-name order. "balance"
    puts the biggest holding first; error results always go last
    (their balance is meaningless), and ties break by chain name so
    the output stays deterministic.
    """
    if sort != "balance":
        return list(results)
    return sorted(results, key=lambda r: (r.error is not None, -r.balance, r.chain))


def _format_table(summary, sort: str = "chain") -> str:
    lines = []
    lines.append(f"Wallet: {summary.address}")
    lines.append(f"Chains checked: {summary.total_chains_checked} | Errors: {summary.errors}")
    lines.append("─" * 65)

    has_balance = False
    for r in _sort_results(summary.non_zero, sort):
        has_balance = True
        lines.append(f"  ✅ {r.chain:<20} {r.formatted_balance:>22} {r.symbol}")
        lines.append(f"     {r.explorer_url}")

    if not has_balance:
        lines.append("  (no balances found)")

    # Show errors
    errors = [r for r in summary.results if r.error]
    if errors:
        lines.append("─" * 65)
        lines.append("Errors:")
        for r in errors:
            lines.append(f"  ⚠️  {r.chain}: {r.error}")

    return "\n".join(lines)


def _visible_results(summary, non_zero_only: bool = False, sort: str = "chain"):
    # --non-zero hides zero-balance chains (with 25 chains the JSON/CSV
    # is mostly zeros for a typical wallet); error results are always
    # kept so a failed chain is never silently dropped. The table
    # output already shows only non-zero balances plus the errors
    # section.
    results = (
        [r for r in summary.results if r.balance > 0 or r.error]
        if non_zero_only
        else summary.results
    )
    return _sort_results(results, sort)


def _summary_to_json(summary, non_zero_only: bool = False, sort: str = "chain") -> dict:
    results = _visible_results(summary, non_zero_only, sort)
    return {
        "address": summary.address,
        "total_checked": summary.total_chains_checked,
        "errors": summary.errors,
        "balances": [
            {
                "chain": r.chain, "symbol": r.symbol,
                "chain_id": r.chain_id,
                "balance": r.balance, "explorer": r.explorer_url,
                "error": r.error,
            }
            for r in results
        ],
    }


def _summaries_to_csv(summaries, non_zero_only: bool = False, sort: str = "chain") -> str:
    """One row per balance across all wallets, header first.

    Written with the csv module so commas/quotes/newlines in error
    messages are escaped properly. The balance uses the chain's
    native precision (formatted_balance), so a 1-satoshi balance
    stays 0.00000001 instead of collapsing to 1e-08 or 0.0.
    """
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        ["address", "chain", "symbol", "chain_id", "balance", "explorer", "error"]
    )
    for summary in summaries:
        for r in _visible_results(summary, non_zero_only, sort):
            writer.writerow(
                [
                    summary.address, r.chain, r.symbol, r.chain_id,
                    r.formatted_balance, r.explorer_url, r.error or "",
                ]
            )
    return out.getvalue().rstrip("\n")


def _format_chain_list() -> str:
    """One row per supported chain: name, symbol, chain_id, type."""
    lines = [f"Supported chains ({len(CHAINS)}):"]
    lines.append(f"{'Chain':<20} {'Symbol':<8} {'Chain ID':<10} Type")
    lines.append("─" * 50)
    for chain in CHAINS.values():
        lines.append(
            f"{chain.name:<20} {chain.symbol:<8} {chain.chain_id:<10} "
            f"{'EVM' if chain.is_evm else 'non-EVM'}"
        )
    return "\n".join(lines)


def _read_addresses_from_file(path: str) -> list[str]:
    """One address per line; blank lines and `#` comments are skipped.

    Raises ValueError for an unreadable file or a file with no addresses.
    """
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
    except OSError as e:
        raise ValueError(f"Cannot read address file {path!r}: {e.strerror or e}")
    addresses = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        addresses.append(line)
    if not addresses:
        raise ValueError(f"No addresses found in {path!r}")
    return addresses


def _deduplicate_addresses(addresses: list[str]) -> list[str]:
    """Drop repeated addresses, preserving first-seen order/spelling.

    EVM (0x...) addresses are case-insensitive (checksum casing), so
    case variants of the same wallet collapse; Solana/Bitcoin base58
    addresses are case-sensitive and only exact repeats collapse.
    Checking a duplicate would just repeat every RPC call.
    """
    seen = set()
    unique = []
    for address in addresses:
        key = address.lower() if address.lower().startswith("0x") else address
        if key in seen:
            continue
        seen.add(key)
        unique.append(address)
    return unique


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(
        prog="multichain",
        description="Check crypto wallet balances across 29 chains.",
    )
    parser.add_argument(
        "addresses", nargs="*", metavar="address",
        help="One or more wallet addresses (EVM 0x... or Solana/BTC)",
    )
    parser.add_argument(
        "-c", "--chains", nargs="*", default=None,
        help=f"Chains to check (default: all). Options: {', '.join(CHAINS.keys())}. "
             f"Aliases: {', '.join(sorted(CHAIN_ALIASES))}",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output as JSON")
    parser.add_argument("--csv", action="store_true", dest="as_csv",
                        help="Output as CSV (one row per balance)")
    parser.add_argument("--non-zero", action="store_true",
                        help="Only show chains with a non-zero balance "
                             "(error results are still shown)")
    parser.add_argument("--sort", choices=["chain", "balance"], default="chain",
                        help="Result order: chain name (default) or biggest "
                             "balance first, errors last")
    parser.add_argument("--workers", type=int, default=8, help="Max parallel workers (default: 8)")
    parser.add_argument("--timeout", type=int, default=15, help="Per-request timeout in seconds (default: 15)")
    parser.add_argument("--list-chains", action="store_true", help="List supported chains and exit")
    parser.add_argument("--file", default=None, metavar="PATH",
                        help="File with one wallet address per line (blank lines "
                             "and # comments are skipped)")
    parser.add_argument("--token", default=None, metavar="CONTRACT",
                        help="ERC-20 contract address: check token balances instead of "
                             "native balances (EVM chains only)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    args = parser.parse_args(argv)

    if args.list_chains:
        # Listing needs no address, no timeout, and no RPC call.
        print(_format_chain_list())
        return

    if args.as_json and args.as_csv:
        print("Error: --json and --csv cannot be used together", file=sys.stderr)
        sys.exit(1)

    if not args.addresses and not args.file:
        parser.error("the following arguments are required: address")

    if args.file:
        try:
            file_addresses = _read_addresses_from_file(args.file)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
    else:
        file_addresses = []

    # Positional addresses come first, then the file's (a bad address in
    # either source is reported per-wallet, never aborts the batch).
    addresses = _deduplicate_addresses(list(args.addresses) + file_addresses)

    if args.timeout <= 0:
        print("Error: --timeout must be a positive number of seconds", file=sys.stderr)
        sys.exit(1)

    if args.workers <= 0:
        print("Error: --workers must be a positive number", file=sys.stderr)
        sys.exit(1)

    try:
        checker = WalletChecker(chains=args.chains, timeout=args.timeout, token=args.token)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    summaries = []
    failed = 0
    for address in addresses:
        print(f"Checking {address} across {len(checker.chains)} chains...", file=sys.stderr)
        try:
            summaries.append(checker.check_all(address, max_workers=args.workers))
        except ValueError as e:
            # A bad address must not abort the rest of the batch.
            print(f"Error: {address}: {e}", file=sys.stderr)
            failed += 1

    if not summaries:
        sys.exit(1)

    if args.as_json:
        outputs = [_summary_to_json(s, non_zero_only=args.non_zero, sort=args.sort) for s in summaries]
        # One address keeps the historic single-object shape; several
        # addresses produce a JSON list, one object per wallet.
        print(json.dumps(outputs[0] if len(outputs) == 1 else outputs, indent=2))
    elif args.as_csv:
        print(_summaries_to_csv(summaries, non_zero_only=args.non_zero, sort=args.sort))
    else:
        print("\n\n".join(_format_table(s, sort=args.sort) for s in summaries))

    if failed:
        sys.exit(1)

    # A total RPC failure used to exit 0 after printing the errors section,
    # so scripts could not tell it apart from a successful run. Exit 2
    # when every chain errored for every checked wallet (a partial
    # failure still exits 0 — at least one balance was retrieved).
    if all(
        s.total_chains_checked > 0 and s.errors == s.total_chains_checked
        for s in summaries
    ):
        print(
            "Error: all chains failed — no balances could be checked",
            file=sys.stderr,
        )
        sys.exit(2)


if __name__ == "__main__":
    main()
