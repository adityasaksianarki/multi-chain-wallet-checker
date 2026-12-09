"""CLI entry point — `multichain` command."""

from __future__ import annotations

import argparse
import json
import sys

from multichain_wallet import __version__
from multichain_wallet.checker import WalletChecker
from multichain_wallet.chains import CHAIN_ALIASES, CHAINS


def _format_table(summary) -> str:
    lines = []
    lines.append(f"Wallet: {summary.address}")
    lines.append(f"Chains checked: {summary.total_chains_checked} | Errors: {summary.errors}")
    lines.append("─" * 65)

    has_balance = False
    for r in summary.non_zero:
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


def _summary_to_json(summary) -> dict:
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
            for r in summary.results
        ],
    }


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


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(
        prog="multichain",
        description="Check crypto wallet balances across 21 chains.",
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
    parser.add_argument("--workers", type=int, default=8, help="Max parallel workers (default: 8)")
    parser.add_argument("--timeout", type=int, default=15, help="Per-request timeout in seconds (default: 15)")
    parser.add_argument("--list-chains", action="store_true", help="List supported chains and exit")
    parser.add_argument("--token", default=None, metavar="CONTRACT",
                        help="ERC-20 contract address: check token balances instead of "
                             "native balances (EVM chains only)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    args = parser.parse_args(argv)

    if args.list_chains:
        # Listing needs no address, no timeout, and no RPC call.
        print(_format_chain_list())
        return

    if not args.addresses:
        parser.error("the following arguments are required: address")

    if args.timeout <= 0:
        print("Error: --timeout must be a positive number of seconds", file=sys.stderr)
        sys.exit(1)

    try:
        checker = WalletChecker(chains=args.chains, timeout=args.timeout, token=args.token)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    summaries = []
    failed = 0
    for address in args.addresses:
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
        outputs = [_summary_to_json(s) for s in summaries]
        # One address keeps the historic single-object shape; several
        # addresses produce a JSON list, one object per wallet.
        print(json.dumps(outputs[0] if len(outputs) == 1 else outputs, indent=2))
    else:
        print("\n\n".join(_format_table(s) for s in summaries))

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
