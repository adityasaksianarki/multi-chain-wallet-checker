"""Allow `python -m multichain_wallet` — delegates to the CLI entry point."""

from multichain_wallet.cli import main

if __name__ == "__main__":
    main()
