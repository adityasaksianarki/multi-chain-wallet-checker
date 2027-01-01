# Multi-Chain Wallet Checker

Check cryptocurrency wallet balances across **32 blockchains** in one command.

Supports EVM chains (Ethereum, BSC, Polygon, Arbitrum, Optimism, Base, and 24 more), Solana, and Bitcoin — all with a single CLI tool or Python API.

## Install

```bash
pip install git+https://github.com/adityasaksianarki/multi-chain-wallet-checker.git
```

Or clone and install locally:

```bash
git clone https://github.com/adityasaksianarki/multi-chain-wallet-checker.git
cd multi-chain-wallet-checker
pip install -e .
```

## CLI Usage

```bash
# Check all chains
multichain 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045

# Same, without installing the console script
python -m multichain_wallet 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045

# Specific chains only (-c / --chains)
multichain 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 -c ethereum arbitrum base

# JSON output
multichain 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 --json

# Hide zero-balance chains (errors are still shown)
multichain 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 --json --non-zero

# CSV output (one row per balance, for spreadsheets/scripts)
multichain 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 --csv

# Sort by biggest balance first (default: chain name; errors last)
multichain 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 --sort balance

# Multiple wallets in one run (JSON prints one object per wallet)
multichain 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 0x742d35Cc6634C0532925a3b844Bc454e4438f44e -c ethereum

# Solana wallet
multichain 5FHwkrdxntdK24hgQU8qgBjn35Y1zwhz1GZwCNA9yoCr -c solana

# Bitcoin wallet
multichain bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh -c bitcoin

# List supported chains (name, symbol, chain ID, type) and exit
multichain --list-chains

# Check every address in a file (one per line; blank lines and
# # comments are skipped; positional addresses can be combined)
multichain --file wallets.txt -c ethereum

# ERC-20 token balance instead of the native balance (EVM chains only)
multichain 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 -c bsc --token <erc20-contract-address>

# Tune parallelism and the per-request timeout (defaults: 8 workers, 15s)
multichain 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 --workers 16 --timeout 30

# Version / full flag reference
multichain --version
multichain --help
```

Chain names also accept short aliases: `eth`, `bnb`, `matic`, `pol`, `op`,
`arb`, `avax`, `ftm`, `sol`, `btc`, `xdai`, `cro`, `mnt`, `hyperliquid`
(e.g. `multichain <address> -c eth bnb sol`).

## Python API

```python
from multichain_wallet import WalletChecker

checker = WalletChecker()  # all chains
summary = checker.check_all("0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045")

for r in summary.non_zero:
    print(f"{r.chain}: {r.balance:.6f} {r.symbol}")
```

## Supported Chains

| Chain | Symbol | Type |
|-------|--------|------|
| Ethereum | ETH | EVM |
| BNB Smart Chain | BNB | EVM |
| Polygon | POL | EVM |
| Arbitrum | ETH | EVM |
| Optimism | ETH | EVM |
| Base | ETH | EVM |
| Avalanche | AVAX | EVM |
| Fantom | FTM | EVM |
| Linea | ETH | EVM |
| Scroll | ETH | EVM |
| zkSync Era | ETH | EVM |
| Blast | ETH | EVM |
| Manta Pacific | ETH | EVM |
| Mantle | MNT | EVM |
| Celo | CELO | EVM |
| Gnosis | xDAI | EVM |
| Cronos | CRO | EVM |
| Elysium | HYPE | EVM |
| HyperEVM | HYPE | EVM |
| Sonic | S | EVM |
| Berachain | BERA | EVM |
| Unichain | ETH | EVM |
| World Chain | ETH | EVM |
| Sei | SEI | EVM |
| Ink | ETH | EVM |
| Soneium | ETH | EVM |
| Abstract | ETH | EVM |
| Taiko | ETH | EVM |
| Monad | MON | EVM |
| Plasma | XPL | EVM |
| Solana | SOL | Non-EVM |
| Bitcoin | BTC | Non-EVM |

## Custom RPC

Override RPC endpoints via environment variables. Every chain honours
`<CHAIN_KEY>_RPC_URL` (e.g. `BSC_RPC_URL`, `POLYGON_RPC_URL`,
`BITCOIN_RPC_URL`); Ethereum and Solana also accept the short forms
below. The short form wins when both are set.

```bash
export ETH_RPC_URL="https://eth-mainnet.g.alchemy.com/v2/YOUR_KEY"
export SOL_RPC_URL="https://api.mainnet-beta.solana.com"
```

## License

MIT
