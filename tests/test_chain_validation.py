"""Chain dataclass validates its fields on construction."""

import pytest

from multichain_wallet.chains import CHAINS, Chain


def _chain(**overrides):
    fields = dict(
        chain_id=1,
        name="Test Chain",
        symbol="TST",
        rpc_url="https://rpc.example.com",
        explorer="https://explorer.example.com",
    )
    fields.update(overrides)
    return Chain(**fields)


def test_valid_chain_constructs():
    chain = _chain()
    assert chain.chain_id == 1
    assert chain.decimals == 18
    assert chain.is_evm is True


def test_http_rpc_url_accepted():
    assert _chain(rpc_url="http://localhost:8545").rpc_url.startswith("http://")


def test_zero_chain_id_accepted_for_non_evm():
    assert _chain(chain_id=0, is_evm=False).chain_id == 0


@pytest.mark.parametrize("rpc_url", ["", "rpc.example.com", "ws://rpc.example.com", "ftp://x"])
def test_non_http_rpc_url_rejected(rpc_url):
    with pytest.raises(ValueError, match="rpc_url must be an http"):
        _chain(rpc_url=rpc_url)


@pytest.mark.parametrize("explorer", ["", "   "])
def test_empty_explorer_rejected(explorer):
    with pytest.raises(ValueError, match="explorer must be non-empty"):
        _chain(explorer=explorer)


def test_negative_chain_id_rejected():
    with pytest.raises(ValueError, match="chain_id must be >= 0"):
        _chain(chain_id=-1)


def test_all_builtin_chains_pass_validation():
    # Re-constructing every entry proves the shipped table satisfies the rules.
    for chain in CHAINS.values():
        _chain(
            chain_id=chain.chain_id,
            name=chain.name,
            symbol=chain.symbol,
            rpc_url=chain.rpc_url,
            explorer=chain.explorer,
            decimals=chain.decimals,
            is_evm=chain.is_evm,
        )
