"""Core wallet balance checker — EVM, Solana, and Bitcoin."""

from __future__ import annotations

import concurrent.futures
import threading
import time
from dataclasses import dataclass, field
from typing import Optional

import requests
from web3 import Web3

from multichain_wallet.chains import CHAINS, Chain, normalize_chain_name
from multichain_wallet.validation import is_evm_address, validate_address

# Transient failures worth retrying: transport-level problems (dropped
# connections, proxy flakes, timeouts, 5xx/429 from the RPC). Anything
# else (bad address, RPC-level "error" payload, other 4xx) fails
# immediately without a retry.
RETRYABLE_EXCEPTIONS = (requests.exceptions.RequestException, ConnectionError, TimeoutError)


def _retryable_http_status(exc: requests.exceptions.HTTPError) -> bool:
    """True if an HTTPError is a transient server-side failure (5xx/429)."""
    resp = exc.response
    if resp is None:
        return True
    return resp.status_code == 429 or resp.status_code >= 500


# Minimal ERC-20 ABI: only the read-only calls a balance check needs.
# decimals()/symbol() are best-effort (some tokens omit them); the
# balanceOf call is the one that must succeed.
ERC20_ABI = [
    {
        "constant": True, "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf", "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True, "inputs": [],
        "name": "decimals", "outputs": [{"name": "", "type": "uint8"}],
        "type": "function",
    },
    {
        "constant": True, "inputs": [],
        "name": "symbol", "outputs": [{"name": "", "type": "string"}],
        "type": "function",
    },
]


@dataclass
class BalanceResult:
    chain: str
    symbol: str
    balance: float
    explorer_url: str
    error: Optional[str] = None
    # Native-token decimals for this chain (8 for Bitcoin, 9 for
    # Solana, 18 for EVM chains). Display formatting must use this,
    # not a hardcoded precision: a 1-satoshi balance (0.00000001 BTC)
    # would otherwise round to 0.000000 in the table.
    decimals: int = 18
    # EVM chain id from CHAINS (1 for Ethereum, 56 for BSC, ...).
    # Non-EVM chains have no chain id and use the 0 sentinel.
    chain_id: int = 0

    @property
    def formatted_balance(self) -> str:
        """Balance rendered with this chain's native precision."""
        return f"{self.balance:.{self.decimals}f}"


@dataclass
class WalletSummary:
    address: str
    results: list[BalanceResult] = field(default_factory=list)
    total_chains_checked: int = 0
    errors: int = 0

    @property
    def non_zero(self) -> list[BalanceResult]:
        return [r for r in self.results if r.balance > 0]


class WalletChecker:
    """Query balances across multiple blockchains.

    Usage::

        checker = WalletChecker()
        summary = checker.check_all("0xabc...")
        for r in summary.non_zero:
            print(f"{r.chain}: {r.formatted_balance} {r.symbol}")
    """

    def __init__(self, chains: Optional[list[str]] = None, timeout: int = 15,
                 max_attempts: int = 3, retry_delay: float = 0.5,
                 token: Optional[str] = None):
        # Reject non-positive timeouts up front (the CLI already does
        # for --timeout): as a library, timeout=0 would otherwise reach
        # requests/Web3 and fail obscurely per chain.
        if timeout <= 0:
            raise ValueError("timeout must be a positive number of seconds")
        self.timeout = timeout
        # ERC-20 contract address for token balances (EVM chains only).
        # When set, check_all/check report the token balance instead of
        # the native balance; non-EVM chains report a clear error.
        if token is not None:
            if not is_evm_address(token):
                raise ValueError(
                    f"Invalid token contract address: {token!r} "
                    "(expected a 0x-prefixed 40-hex-char address)"
                )
            self.token = Web3.to_checksum_address(token)
        else:
            self.token = None
        # Total attempts per RPC call (1 = no retry); backoff between
        # attempts is retry_delay, 2*retry_delay, 4*retry_delay, ...
        self.max_attempts = max(1, max_attempts)
        self.retry_delay = retry_delay
        # One cached Web3 provider per chain, built lazily on first use
        # and reused across checks: _evm_balance used to rebuild the
        # HTTPProvider on every call, so multi-address runs reconnected
        # per chain per address. The lock guards the lazy build because
        # check_all runs chains in parallel threads.
        self._web3_providers: dict[str, Web3] = {}
        self._web3_lock = threading.Lock()
        if chains is None:
            self.chains = list(CHAINS.keys())
        else:
            # Deduplicate while preserving order: `-c ethereum ethereum`
            # (or `eth ethereum`, aliases included) must check each chain
            # once, not once per mention. dict.fromkeys keeps first order.
            self.chains = list(dict.fromkeys(normalize_chain_name(c) for c in chains))
            if not self.chains:
                raise ValueError(
                    "No chains selected: pass at least one chain with -c, "
                    "or omit -c to check all chains"
                )
            unknown = set(self.chains) - set(CHAINS)
            if unknown:
                raise ValueError(f"Unknown chains: {unknown}. Available: {list(CHAINS.keys())}")

    # ── Public API ──────────────────────────────────────────────────────

    def check_all(self, address: str, max_workers: int = 8) -> WalletSummary:
        """Check balances on all configured chains in parallel.

        Raises ValueError up front if the address is not valid for any of
        the selected chain types, instead of collecting one RPC error
        per chain.
        """
        # Same upfront validation as the CLI's --workers: max_workers=0
        # would otherwise surface as ThreadPoolExecutor's own error.
        if max_workers <= 0:
            raise ValueError("max_workers must be a positive number")
        validate_address(address, self.chains)
        summary = WalletSummary(address=address)

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {
                pool.submit(self._check_single, address, name): name
                for name in self.chains
            }
            for future in concurrent.futures.as_completed(futures):
                result = future.result()
                summary.results.append(result)
                summary.total_chains_checked += 1
                if result.error:
                    summary.errors += 1

        # Sort by chain name for consistent output
        summary.results.sort(key=lambda r: r.chain)
        return summary

    def check(self, address: str, chain: str) -> BalanceResult:
        """Check balance on a single chain.

        Raises ValueError if the address is not valid for that chain's
        type.
        """
        chain = normalize_chain_name(chain)
        if chain not in CHAINS:
            return BalanceResult(
                chain=chain, symbol="?", balance=0,
                explorer_url="", error=f"Unknown chain: {chain}",
            )
        validate_address(address, [chain])
        return self._check_single(address, chain)

    # ── Internal ────────────────────────────────────────────────────────

    def _check_single(self, address: str, chain_name: str) -> BalanceResult:
        c = CHAINS[chain_name]
        try:
            balance, symbol, decimals = self._with_retry(
                lambda: self._fetch_balance(address, chain_name, c)
            )
            explorer = f"{c.explorer}/address/{address}"
            return BalanceResult(
                chain=c.name, symbol=symbol,
                balance=balance, explorer_url=explorer,
                decimals=decimals, chain_id=c.chain_id,
            )
        except Exception as exc:
            return BalanceResult(
                chain=c.name, symbol=c.symbol, balance=0,
                explorer_url="", error=str(exc),
                decimals=c.decimals, chain_id=c.chain_id,
            )

    def _fetch_balance(self, address: str, chain_name: str, chain: Chain
                         ) -> tuple[float, str, int]:
        """Return (balance, display symbol, decimals) for one chain.

        Native balances use the chain's symbol/decimals from CHAINS;
        with --token, EVM chains return the token's balanceOf scaled by
        the token's own decimals, with the token's on-chain symbol.
        """
        if self.token is not None and not chain.is_evm:
            raise RuntimeError(
                "ERC-20 token balances are only supported on EVM chains"
            )
        if chain.is_evm:
            if self.token is not None:
                return self._erc20_balance(address, chain_name, chain)
            return self._evm_balance(address, chain_name, chain), chain.symbol, chain.decimals
        if chain_name == "solana":
            return self._solana_balance(address, chain), chain.symbol, chain.decimals
        if chain_name == "bitcoin":
            return self._bitcoin_balance(address, chain), chain.symbol, chain.decimals
        raise RuntimeError("Unsupported chain type")

    def _with_retry(self, fn):
        """Run fn, retrying transient RPC failures with exponential backoff.

        Up to self.max_attempts total attempts. Non-transient errors
        (bad input, RPC-level error payloads, non-5xx/429 HTTP) raise
        immediately without a retry.
        """
        last_exc = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                return fn()
            except RETRYABLE_EXCEPTIONS as exc:
                if isinstance(exc, requests.exceptions.HTTPError) \
                        and not _retryable_http_status(exc):
                    raise
                last_exc = exc
                if attempt == self.max_attempts:
                    raise
                time.sleep(self.retry_delay * 2 ** (attempt - 1))
        raise last_exc  # pragma: no cover - loop always returns or raises

    def _get_web3(self, chain_name: str, chain: Chain) -> Web3:
        """Return the cached Web3 provider for a chain, building it once.

        Keyed by chain name, so two chains sharing an RPC URL still get
        their own provider. Double-checked locking keeps the parallel
        check_all threads from building the same provider twice.
        """
        provider = self._web3_providers.get(chain_name)
        if provider is None:
            with self._web3_lock:
                provider = self._web3_providers.get(chain_name)
                if provider is None:
                    provider = Web3(Web3.HTTPProvider(
                        chain.rpc_url,
                        request_kwargs={"timeout": self.timeout},
                    ))
                    self._web3_providers[chain_name] = provider
        return provider

    def _evm_balance(self, address: str, chain_name: str, chain: Chain) -> float:
        w3 = self._get_web3(chain_name, chain)
        if not w3.is_connected():
            raise ConnectionError(f"Cannot connect to {chain.name} RPC")
        checksum = Web3.to_checksum_address(address)
        wei = w3.eth.get_balance(checksum)
        return float(Web3.from_wei(wei, "ether"))

    def _erc20_balance(self, address: str, chain_name: str, chain: Chain
                       ) -> tuple[float, str, int]:
        """ERC-20 balanceOf for the configured token on one EVM chain.

        Returns (balance, token symbol, token decimals). decimals() and
        symbol() are best-effort — tokens that omit them fall back to 18
        decimals and the "TOKEN" symbol — but a transient failure there
        still propagates so the retry wrapper can re-attempt the call.
        """
        w3 = self._get_web3(chain_name, chain)
        if not w3.is_connected():
            raise ConnectionError(f"Cannot connect to {chain.name} RPC")
        contract = w3.eth.contract(address=self.token, abi=ERC20_ABI)
        checksum = Web3.to_checksum_address(address)
        raw = contract.functions.balanceOf(checksum).call()
        try:
            decimals = contract.functions.decimals().call()
        except RETRYABLE_EXCEPTIONS:
            raise
        except Exception:
            decimals = 18
        try:
            symbol = contract.functions.symbol().call()
        except RETRYABLE_EXCEPTIONS:
            raise
        except Exception:
            symbol = "TOKEN"
        return raw / 10 ** decimals, symbol, decimals

    def _solana_balance(self, address: str, chain: Chain) -> float:
        payload = {
            "jsonrpc": "2.0", "id": 1, "method": "getBalance",
            "params": [address],
        }
        resp = requests.post(chain.rpc_url, json=payload, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            raise RuntimeError(data["error"].get("message", "RPC error"))
        lamports = data["result"]["value"]
        return lamports / 10 ** chain.decimals

    def _bitcoin_balance(self, address: str, chain: Chain) -> float:
        url = f"{chain.rpc_url}/address/{address}"
        resp = requests.get(url, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        # Blockstream returns funded - spent in satoshis, split into
        # confirmed (chain_stats) and unconfirmed (mempool_stats). The
        # old code read only chain_stats, so an incoming payment that
        # hadn't been mined yet was invisible, and an unconfirmed spend
        # didn't subtract. Include both: the reported balance is the
        # wallet's total (confirmed + unconfirmed) balance.
        stats = data.get("chain_stats", {})
        funded = stats.get("funded_txo_sum", 0)
        spent = stats.get("spent_txo_sum", 0)
        mempool = data.get("mempool_stats", {})
        funded += mempool.get("funded_txo_sum", 0)
        spent += mempool.get("spent_txo_sum", 0)
        satoshis = funded - spent
        return satoshis / 10 ** chain.decimals
