"""CHAINS data-integrity tests: the chain table is the single source of
truth for every chain the tool supports, so a typo or a half-filled entry
fails fast here instead of at runtime against a live RPC.

Conventions enforced here:
- every chain has a non-empty name, symbol, rpc_url and explorer;
- rpc_url and explorer are http(s) URLs;
- decimals is one of {8, 9, 18} (Bitcoin 8, Solana 9, EVM 18);
- EVM chain_ids are unique and positive;
- non-EVM chains are explicitly flagged with is_evm=False and use the
  chain_id=0 sentinel (they have no EVM chain id); solana and bitcoin
  are the only non-EVM chains today.
"""

from multichain_wallet.chains import CHAINS


def test_every_chain_has_required_fields():
    for key, chain in CHAINS.items():
        assert chain.name.strip(), f"{key}: empty name"
        assert chain.symbol.strip(), f"{key}: empty symbol"
        assert chain.rpc_url.strip(), f"{key}: empty rpc_url"
        assert chain.explorer.strip(), f"{key}: empty explorer"


def test_rpc_url_and_explorer_are_http_urls():
    for key, chain in CHAINS.items():
        assert chain.rpc_url.startswith(("http://", "https://")), (
            f"{key}: rpc_url {chain.rpc_url!r} is not an http(s) URL"
        )
        assert chain.explorer.startswith(("http://", "https://")), (
            f"{key}: explorer {chain.explorer!r} is not an http(s) URL"
        )


def test_decimals_are_supported():
    for key, chain in CHAINS.items():
        assert chain.decimals in {8, 9, 18}, (
            f"{key}: decimals {chain.decimals} not in {{8, 9, 18}}"
        )


def test_evm_chain_ids_are_unique_and_positive():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert len(ids) == len(set(ids)), "duplicate EVM chain_id in CHAINS"
    assert all(chain_id > 0 for chain_id in ids), (
        "EVM chain_id must be positive"
    )


def test_non_evm_chains_use_chain_id_zero_sentinel():
    non_evm = {k: c for k, c in CHAINS.items() if not c.is_evm}
    assert non_evm, "expected at least one non-EVM chain"
    for key, chain in non_evm.items():
        assert chain.chain_id == 0, (
            f"{key}: non-EVM chain must use the chain_id=0 sentinel, "
            f"got {chain.chain_id}"
        )


def test_non_evm_chains_are_solana_and_bitcoin():
    non_evm = {k for k, c in CHAINS.items() if not c.is_evm}
    assert non_evm == {"solana", "bitcoin"}, (
        f"non-EVM chains changed: {sorted(non_evm)}"
    )


def test_chain_keys_are_lowercase():
    for key in CHAINS:
        assert key == key.lower(), f"chain key {key!r} is not lowercase"
