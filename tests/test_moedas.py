"""Coin list expansion 6 -> 20 (2026-12-11): ripple, dogecoin,
avalanche-2, polkadot, tron, litecoin, near, sui, uniswap, aptos,
arbitrum, stellar, hedera-hashgraph and cosmos join the monitored
coins. They are long-only (short list unchanged) and per-coin size
drops to 4% so 20 x 4% = 80% invested at most, keeping the 20%
USDC reserve. TON was excluded: stale Binance spot feed."""
from simulador.config import DEFAULT_CONFIG
from simulador.data import SIMBOLOS_BINANCE
from simulador.main import MOEDAS_PADRAO

NOVAS = [
    "ripple", "dogecoin", "avalanche-2", "polkadot",
    "tron", "litecoin", "near", "sui", "uniswap", "aptos",
    "arbitrum", "stellar", "hedera-hashgraph", "cosmos",
]


def test_vinte_moedas_padrao():
    moedas = MOEDAS_PADRAO.split(",")
    assert len(moedas) == 20
    assert len(set(moedas)) == 20
    for nova in NOVAS:
        assert nova in moedas


def test_todas_tem_simbolo_binance():
    for moeda in MOEDAS_PADRAO.split(","):
        assert moeda in SIMBOLOS_BINANCE
        assert SIMBOLOS_BINANCE[moeda].endswith("USDT")


def test_novas_nao_sao_shortaveis():
    for nova in NOVAS:
        assert nova not in DEFAULT_CONFIG.short_moedas
    assert DEFAULT_CONFIG.short_moedas == ("bitcoin", "ethereum", "binancecoin", "solana")


def test_tamanho_por_moeda_cabe_na_reserva():
    cfg = DEFAULT_CONFIG
    assert cfg.max_moedas == 20
    assert cfg.max_por_moeda_pct == 0.04
    # 20 coins at 4% = 80% invested, 20% reserve untouched
    assert cfg.max_moedas * cfg.max_por_moeda_pct + cfg.reserva_minima_stablecoin_pct == 1.0
