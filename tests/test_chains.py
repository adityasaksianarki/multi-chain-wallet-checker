"""Chain-table tests: the Elysium entry (chain id 99901) must carry the
official Kinetiq parameters, verified live against the public RPC on
2026-11-20: eth_chainId returned 0x1863d (99901), eth_getBalance on a
known address returned a valid result.

The HyperEVM entry (chain id 999) carries the official Hyperliquid
parameters, verified live against the public RPC on 2026-11-27:
eth_chainId returned 0x3e7 (999), eth_getBalance on the zero address
returned 0x442230cd04a29693baf0.

The Sonic entry (chain id 146) carries the official Sonic Labs
parameters, verified live against the public RPC on 2026-12-13:
eth_chainId returned 0x92 (146), eth_getBalance on the zero address
returned 0x15f1741c75c16742ff04e14.

The Berachain entry (chain id 80094) carries the official Berachain
parameters, verified live against the public RPC on 2026-12-14:
eth_chainId returned 0x138de (80094), eth_getBalance on the zero address
returned 0x1b7df2f72b62f2b61f9f6f1.

The Unichain entry (chain id 130) carries the official Unichain
parameters, verified live against the public RPC on 2026-12-22:
eth_chainId returned 0x82 (130), eth_getBalance on the zero address
returned 0x3039da5a1efc003.

The World Chain entry (chain id 480) was verified live against the
public dRPC endpoint on 2026-12-24: eth_chainId returned 0x1e0 (480),
eth_getBalance on the zero address returned 0x68de3dda079a0.
"""

from multichain_wallet.chains import CHAINS


def test_elysium_chain_entry():
    elysium = CHAINS["elysium"]
    assert elysium.chain_id == 99901
    assert elysium.name == "Elysium"
    assert elysium.symbol == "HYPE"
    assert elysium.rpc_url == "https://rpc.elysium.kinetiq.xyz"
    assert elysium.explorer == "https://elysium.kinetiq.xyz/explorer"
    assert elysium.decimals == 18
    assert elysium.is_evm is True


def test_elysium_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(99901) == 1


def test_hyperevm_chain_entry():
    hyperevm = CHAINS["hyperevm"]
    assert hyperevm.chain_id == 999
    assert hyperevm.name == "HyperEVM"
    assert hyperevm.symbol == "HYPE"
    assert hyperevm.rpc_url == "https://rpc.hyperliquid.xyz/evm"
    assert hyperevm.explorer == "https://hyperscan.com"
    assert hyperevm.decimals == 18
    assert hyperevm.is_evm is True


def test_hyperevm_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(999) == 1


def test_sonic_chain_entry():
    sonic = CHAINS["sonic"]
    assert sonic.chain_id == 146
    assert sonic.name == "Sonic"
    assert sonic.symbol == "S"
    assert sonic.rpc_url == "https://rpc.soniclabs.com"
    assert sonic.explorer == "https://sonicscan.org"
    assert sonic.decimals == 18
    assert sonic.is_evm is True


def test_sonic_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(146) == 1


def test_berachain_chain_entry():
    bera = CHAINS["berachain"]
    assert bera.chain_id == 80094
    assert bera.name == "Berachain"
    assert bera.symbol == "BERA"
    assert bera.rpc_url == "https://rpc.berachain.com"
    assert bera.explorer == "https://berascan.com"
    assert bera.decimals == 18
    assert bera.is_evm is True


def test_berachain_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(80094) == 1



def test_unichain_chain_entry():
    uni = CHAINS["unichain"]
    assert uni.chain_id == 130
    assert uni.name == "Unichain"
    assert uni.symbol == "ETH"
    assert uni.rpc_url == "https://mainnet.unichain.org"
    assert uni.explorer == "https://uniscan.xyz"
    assert uni.decimals == 18
    assert uni.is_evm is True


def test_unichain_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(130) == 1


def test_worldchain_chain_entry():
    wc = CHAINS["worldchain"]
    assert wc.chain_id == 480
    assert wc.name == "World Chain"
    assert wc.symbol == "ETH"
    assert wc.rpc_url == "https://worldchain.drpc.org"
    assert wc.explorer == "https://worldscan.org"
    assert wc.decimals == 18
    assert wc.is_evm is True


def test_worldchain_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(480) == 1


def test_sei_chain_entry():
    sei = CHAINS["sei"]
    assert sei.chain_id == 1329
    assert sei.name == "Sei"
    assert sei.symbol == "SEI"
    assert sei.rpc_url == "https://evm-rpc.sei-apis.com"
    assert sei.explorer == "https://seiscan.io"
    assert sei.decimals == 18
    assert sei.is_evm is True


def test_sei_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(1329) == 1


def test_ink_chain_entry():
    ink = CHAINS["ink"]
    assert ink.chain_id == 57073
    assert ink.name == "Ink"
    assert ink.symbol == "ETH"
    assert ink.rpc_url == "https://rpc-gel.inkonchain.com"
    assert ink.explorer == "https://explorer.inkonchain.com"
    assert ink.decimals == 18
    assert ink.is_evm is True


def test_ink_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(57073) == 1


def test_soneium_chain_entry():
    soneium = CHAINS["soneium"]
    assert soneium.chain_id == 1868
    assert soneium.name == "Soneium"
    assert soneium.symbol == "ETH"
    assert soneium.rpc_url == "https://rpc.soneium.org"
    assert soneium.explorer == "https://soneium.blockscout.com"
    assert soneium.decimals == 18
    assert soneium.is_evm is True


def test_soneium_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(1868) == 1


def test_replaced_dead_rpc_endpoints():
    # Liveness sweep 2026-12-15 (all 23 chains probed with eth_chainId +
    # eth_getBalance): eth.llamarpc.com returned HTTP 525,
    # polygon-rpc.com 401 "API key disabled, tenant disabled", and
    # rpc.ftm.tools 401 "API key not found". The replacements below were
    # verified live the same way (matching chain id + a real balance).
    # Pin them so the dead endpoints are not reintroduced by accident.
    assert CHAINS["ethereum"].rpc_url == "https://ethereum-rpc.publicnode.com"
    assert CHAINS["polygon"].rpc_url == "https://polygon-bor-rpc.publicnode.com"
    assert CHAINS["fantom"].rpc_url == "https://rpcapi.fantom.network"


def test_abstract_chain_entry():
    abstract = CHAINS["abstract"]
    assert abstract.chain_id == 2741
    assert abstract.name == "Abstract"
    assert abstract.symbol == "ETH"
    assert abstract.rpc_url == "https://api.mainnet.abs.xyz"
    assert abstract.explorer == "https://abscan.org"
    assert abstract.decimals == 18
    assert abstract.is_evm is True


def test_abstract_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(2741) == 1


def test_taiko_chain_entry():
    taiko = CHAINS["taiko"]
    assert taiko.chain_id == 167000
    assert taiko.name == "Taiko"
    assert taiko.symbol == "ETH"
    assert taiko.rpc_url == "https://taiko-rpc.publicnode.com"
    assert taiko.explorer == "https://taikoscan.io"
    assert taiko.decimals == 18
    assert taiko.is_evm is True


def test_taiko_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(167000) == 1


def test_monad_chain_entry():
    monad = CHAINS["monad"]
    assert monad.chain_id == 143
    assert monad.name == "Monad"
    assert monad.symbol == "MON"
    assert monad.rpc_url == "https://rpc.monad.xyz"
    assert monad.explorer == "https://monadscan.com"
    assert monad.decimals == 18
    assert monad.is_evm is True


def test_monad_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(143) == 1



def test_plasma_chain_entry():
    plasma = CHAINS["plasma"]
    assert plasma.chain_id == 9745
    assert plasma.name == "Plasma"
    assert plasma.symbol == "XPL"
    assert plasma.rpc_url == "https://rpc.plasma.to"
    assert plasma.explorer == "https://plasmascan.to"
    assert plasma.decimals == 18
    assert plasma.is_evm is True


def test_plasma_chain_id_is_unique():
    ids = [c.chain_id for c in CHAINS.values() if c.is_evm]
    assert ids.count(9745) == 1
