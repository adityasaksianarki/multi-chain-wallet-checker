"""Chain configuration — RPC endpoints and native token metadata."""

import os
from dataclasses import dataclass


@dataclass
class Chain:
    chain_id: int
    name: str
    symbol: str
    rpc_url: str
    explorer: str
    decimals: int = 18
    is_evm: bool = True

    def __post_init__(self) -> None:
        # Fail fast on a typo'd entry instead of at first RPC call.
        # chain_id == 0 is the sentinel for non-EVM chains (solana, bitcoin).
        if self.chain_id < 0:
            raise ValueError(f"chain_id must be >= 0, got {self.chain_id}")
        if not self.rpc_url.startswith(("http://", "https://")):
            raise ValueError(
                f"rpc_url must be an http(s) URL, got {self.rpc_url!r}"
            )
        if not self.explorer.strip():
            raise ValueError("explorer must be non-empty")


# ── Chain-name aliases ────────────────────────────────────────────────────
# Short/common names accepted anywhere a chain name is given (CLI -c or
# WalletChecker), case-insensitive. Keys must not collide with canonical
# CHAINS keys; values must be canonical CHAINS keys.
CHAIN_ALIASES: dict[str, str] = {
    "eth": "ethereum",
    "bnb": "bsc",
    "matic": "polygon",
    "pol": "polygon",
    "op": "optimism",
    "arb": "arbitrum",
    "avax": "avalanche",
    "ftm": "fantom",
    "sol": "solana",
    "btc": "bitcoin",
    "xdai": "gnosis",
    "cro": "cronos",
    "mnt": "mantle",
    "hyperliquid": "hyperevm",
}


def normalize_chain_name(name: str) -> str:
    """Return the canonical chain key for a name or alias (case-insensitive).

    Unknown names pass through unchanged so the caller can report them
    as unknown.
    """
    key = name.lower()
    return CHAIN_ALIASES.get(key, key)


# ── Public RPC endpoints (no key required) ──────────────────────────────
# These are rate-limited public endpoints. For production use, get a free
# key from Alchemy, Infura, or QuickNode and override via env vars.

CHAINS: dict[str, Chain] = {
    # EVM chains
    "ethereum": Chain(
        chain_id=1, name="Ethereum", symbol="ETH",
        rpc_url="https://ethereum-rpc.publicnode.com",
        explorer="https://etherscan.io",
    ),
    "bsc": Chain(
        chain_id=56, name="BNB Smart Chain", symbol="BNB",
        rpc_url="https://bsc-dataseed1.binance.org",
        explorer="https://bscscan.com",
    ),
    "polygon": Chain(
        chain_id=137, name="Polygon", symbol="POL",
        rpc_url="https://polygon-bor-rpc.publicnode.com",
        explorer="https://polygonscan.com",
    ),
    "arbitrum": Chain(
        chain_id=42161, name="Arbitrum One", symbol="ETH",
        rpc_url="https://arb1.arbitrum.io/rpc",
        explorer="https://arbiscan.io",
    ),
    "optimism": Chain(
        chain_id=10, name="Optimism", symbol="ETH",
        rpc_url="https://mainnet.optimism.io",
        explorer="https://optimistic.etherscan.io",
    ),
    "base": Chain(
        chain_id=8453, name="Base", symbol="ETH",
        rpc_url="https://mainnet.base.org",
        explorer="https://basescan.org",
    ),
    "avalanche": Chain(
        chain_id=43114, name="Avalanche C-Chain", symbol="AVAX",
        rpc_url="https://api.avax.network/ext/bc/C/rpc",
        explorer="https://snowtrace.io",
        decimals=18,
    ),
    "fantom": Chain(
        chain_id=250, name="Fantom", symbol="FTM",
        rpc_url="https://rpcapi.fantom.network",
        explorer="https://ftmscan.com",
    ),
    "linea": Chain(
        chain_id=59144, name="Linea", symbol="ETH",
        rpc_url="https://rpc.linea.build",
        explorer="https://lineascan.build",
    ),
    "scroll": Chain(
        chain_id=534352, name="Scroll", symbol="ETH",
        rpc_url="https://rpc.scroll.io",
        explorer="https://scrollscan.com",
    ),
    "zksync": Chain(
        chain_id=324, name="zkSync Era", symbol="ETH",
        rpc_url="https://mainnet.era.zksync.io",
        explorer="https://explorer.zksync.io",
    ),
    "blast": Chain(
        chain_id=81457, name="Blast", symbol="ETH",
        rpc_url="https://rpc.blast.io",
        explorer="https://blastscan.io",
    ),
    "manta": Chain(
        chain_id=169, name="Manta Pacific", symbol="ETH",
        rpc_url="https://pacific-rpc.manta.network/http",
        explorer="https://pacific-explorer.manta.network",
    ),
    "mantle": Chain(
        chain_id=5000, name="Mantle", symbol="MNT",
        rpc_url="https://rpc.mantle.xyz",
        explorer="https://mantlescan.xyz",
    ),
    "celo": Chain(
        chain_id=42220, name="Celo", symbol="CELO",
        rpc_url="https://forno.celo.org",
        explorer="https://celoscan.io",
    ),
    "gnosis": Chain(
        chain_id=100, name="Gnosis", symbol="xDAI",
        rpc_url="https://rpc.gnosis.gateway.fm",
        explorer="https://gnosisscan.io",
    ),
    "cronos": Chain(
        chain_id=25, name="Cronos", symbol="CRO",
        rpc_url="https://evm.cronos.org",
        explorer="https://cronoscan.com",
    ),
    "elysium": Chain(
        chain_id=99901, name="Elysium", symbol="HYPE",
        rpc_url="https://rpc.elysium.kinetiq.xyz",
        explorer="https://elysium.kinetiq.xyz/explorer",
    ),
    "hyperevm": Chain(
        chain_id=999, name="HyperEVM", symbol="HYPE",
        rpc_url="https://rpc.hyperliquid.xyz/evm",
        explorer="https://hyperscan.com",
    ),
    "sonic": Chain(
        chain_id=146, name="Sonic", symbol="S",
        rpc_url="https://rpc.soniclabs.com",
        explorer="https://sonicscan.org",
    ),
    "berachain": Chain(
        chain_id=80094, name="Berachain", symbol="BERA",
        rpc_url="https://rpc.berachain.com",
        explorer="https://berascan.com",
    ),
    "unichain": Chain(
        chain_id=130, name="Unichain", symbol="ETH",
        rpc_url="https://mainnet.unichain.org",
        explorer="https://uniscan.xyz",
    ),
    "worldchain": Chain(
        chain_id=480, name="World Chain", symbol="ETH",
        rpc_url="https://worldchain.drpc.org",
        explorer="https://worldscan.org",
    ),
    "sei": Chain(
        chain_id=1329, name="Sei", symbol="SEI",
        rpc_url="https://evm-rpc.sei-apis.com",
        explorer="https://seiscan.io",
    ),
    "ink": Chain(
        chain_id=57073, name="Ink", symbol="ETH",
        rpc_url="https://rpc-gel.inkonchain.com",
        explorer="https://explorer.inkonchain.com",
    ),
    "soneium": Chain(
        chain_id=1868, name="Soneium", symbol="ETH",
        rpc_url="https://rpc.soneium.org",
        explorer="https://soneium.blockscout.com",
    ),
    "abstract": Chain(
        chain_id=2741, name="Abstract", symbol="ETH",
        rpc_url="https://api.mainnet.abs.xyz",
        explorer="https://abscan.org",
    ),
    "taiko": Chain(
        chain_id=167000, name="Taiko", symbol="ETH",
        rpc_url="https://taiko-rpc.publicnode.com",
        explorer="https://taikoscan.io",
    ),
    "monad": Chain(
        chain_id=143, name="Monad", symbol="MON",
        rpc_url="https://rpc.monad.xyz",
        explorer="https://monadscan.com",
    ),
    "plasma": Chain(
        chain_id=9745, name="Plasma", symbol="XPL",
        rpc_url="https://rpc.plasma.to",
        explorer="https://plasmascan.to",
    ),
    # Non-EVM
    "solana": Chain(
        chain_id=0, name="Solana", symbol="SOL",
        rpc_url="https://api.mainnet-beta.solana.com",
        explorer="https://solscan.io",
        decimals=9,
        is_evm=False,
    ),
    "bitcoin": Chain(
        chain_id=0, name="Bitcoin", symbol="BTC",
        rpc_url="https://blockstream.info/api",
        explorer="https://blockstream.info",
        decimals=8,
        is_evm=False,
    ),
}


# ── Custom RPC overrides via environment ────────────────────────────────
# The README documents ETH_RPC_URL / SOL_RPC_URL; the generic scheme is
# <CHAIN_KEY>_RPC_URL for every chain (e.g. BSC_RPC_URL, POLYGON_RPC_URL,
# BITCOIN_RPC_URL). The short documented names take precedence over the
# generic form when both are set. An empty value is treated as unset.
# Overrides are applied at import time so every consumer of CHAINS (the
# checker, the CLI) picks them up without extra plumbing; call
# apply_rpc_overrides() again after changing the environment at runtime.
CHAIN_RPC_ENV_ALIASES: dict[str, str] = {
    "ethereum": "ETH_RPC_URL",
    "solana": "SOL_RPC_URL",
}

_DEFAULT_RPC_URLS: dict[str, str] = {key: c.rpc_url for key, c in CHAINS.items()}


def rpc_env_var(chain_key: str) -> str:
    """Env-var name that overrides the RPC URL for a canonical chain key."""
    return CHAIN_RPC_ENV_ALIASES.get(chain_key, f"{chain_key.upper()}_RPC_URL")


def resolve_rpc_url(chain_key: str, default: str | None = None) -> str:
    """Effective RPC URL for a chain key: env override if set, else default.

    Checks the short alias first (e.g. ETH_RPC_URL), then the generic
    <CHAIN_KEY>_RPC_URL form. Raises KeyError for an unknown chain key
    unless an explicit default is given.
    """
    if default is None:
        default = _DEFAULT_RPC_URLS[chain_key]
    for var in (CHAIN_RPC_ENV_ALIASES.get(chain_key), f"{chain_key.upper()}_RPC_URL"):
        if var is None:
            continue
        value = os.environ.get(var)
        if value:
            return value
    return default


def apply_rpc_overrides(chains: dict[str, Chain] = CHAINS) -> dict[str, Chain]:
    """Apply env-var RPC overrides to the chain table in place."""
    for key, chain in chains.items():
        chain.rpc_url = resolve_rpc_url(key, chain.rpc_url)
    return chains


def reset_rpc_urls(chains: dict[str, Chain] = CHAINS) -> dict[str, Chain]:
    """Restore the built-in default RPC URLs (undo apply_rpc_overrides)."""
    for key, chain in chains.items():
        chain.rpc_url = _DEFAULT_RPC_URLS[key]
    return chains


apply_rpc_overrides()
