"""Tests of the 24/7 agent — with synthetic data, no internet."""
from simulador.agente import (
    VARIANTES, custo_total_trade, ganho_esperado_pct, rodar_ciclo,
)
from simulador.config import Config
from simulador.data import gerar_dados_sinteticos
from simulador.portfolio import Carteira


def test_custo_total_trade_taxas_binance():
    # Long (spot): US$ 1,000 x (0.1% + 0.05%) = US$ 1.50; no gas
    assert custo_total_trade(1000.0, "long") == 1.5
    # Short (futures): US$ 1,000 x (0.05% + 0.05%) = US$ 1.00; no gas
    assert custo_total_trade(1000.0, "short") == 1.0


def test_ciclo_nao_opera_sem_sinal_forte():
    series = gerar_dados_sinteticos(["bitcoin", "ethereum"], dias=40)
    carteira = Carteira(Config())
    decisoes = rodar_ciclo(series, carteira, Config(), agora="2026-12-06T00:00:00Z")
    assert len(decisoes) == 2
    assert all(d["acao"] in ("compra", "parado", "venda", "short") for d in decisoes)
    # No buy can ignore the fees: if it bought, the reason mentions the fees
    for d in decisoes:
        if d["acao"] == "compra":
            assert d["taxas_usd"] > 0
            assert d["score"] >= VARIANTES["controle"]["score_compra"]
            assert ganho_esperado_pct({"momentum_7d_pct": 3.0}) >= 0.0


def test_ciclo_com_score_alto_e_momentum_compra():
    # Strong uptrend series: high trend and momentum
    from simulador.data import SeriePrecos
    precos = [100.0 + i * 2.0 for i in range(40)]  # +2 per day, no drops
    series = [SeriePrecos(moeda="bitcoin", precos=precos)]
    carteira = Carteira(Config())
    decisoes = rodar_ciclo(series, carteira, Config(), agora="2026-12-06T00:00:00Z")
    assert decisoes[0]["acao"] == "compra"
    assert "bitcoin" in carteira.posicoes
    assert carteira.caixa_usd < 10_000.0


def test_ganho_minimo_e_maior_que_zero():
    assert Config().ganho_minimo_pct > 0


def test_reserva_stablecoin_nunca_abaixo_de_20_por_cento():
    # Even with all coins rising, the agent keeps 20% in USDC
    # — but it can invest up to 80%, so the cash does not sit idle.
    # 20 coins x 4% = 80% invested (list grew 6 -> 20 on 2026-12-11).
    from simulador.data import SeriePrecos
    from simulador.main import MOEDAS_PADRAO
    moedas = MOEDAS_PADRAO.split(",")
    precos = [100.0 + i * 2.0 for i in range(40)]
    series = [SeriePrecos(moeda=m, precos=precos) for m in moedas]
    carteira = Carteira(Config())
    rodar_ciclo(series, carteira, Config(), agora="2026-12-06T00:00:00Z")
    total = carteira.valor_total({m: precos[-1] for m in moedas})
    assert carteira.caixa_usd >= total * 0.20 - 1.0  # rounding margin
    assert carteira.caixa_usd < total * 0.50  # invested more than 50%: the cash rotates
    assert Config().stablecoin == "usdc"


def test_candidato_posicao_compra_fatia_de_8_por_cento():
    # Pre-registered candidate (PORTAO.md): same entry as controle-v2
    # but an 8% per-coin slice (US$ 800) instead of 4% (US$ 400);
    # controle itself still buys 4% — the override is per-variant.
    from simulador.data import SeriePrecos
    precos = [100.0 + i * 2.0 for i in range(40)]
    series = [SeriePrecos(moeda="bitcoin", precos=precos)]
    carteira = Carteira(Config())
    decisoes = rodar_ciclo(series, carteira, Config(),
                           agora="2026-12-15T00:00:00Z",
                           variante="controle_posicao_candidato")
    assert decisoes[0]["acao"] == "compra"
    assert decisoes[0]["valor_usd"] == 800.0
    carteira2 = Carteira(Config())
    decisoes2 = rodar_ciclo(series, carteira2, Config(),
                            agora="2026-12-15T00:00:00Z",
                            variante="controle")
    assert decisoes2[0]["valor_usd"] == 400.0


def test_candidato_regime_compra_com_mercado_subindo_e_pausa_com_mercado_caindo():
    # Pre-registered candidate (PORTAO.md): the 8% slice of the sizing
    # candidate, but new buys only while the median 7-day momentum
    # across the scored coins is >= 0%. One strong coin among two
    # falling ones: median momentum is negative, so even the strong
    # coin is NOT bought; the same strong coin alone (median =
    # its own positive momentum) buys the 8% slice.
    from simulador.data import SeriePrecos
    forte = [100.0 + i * 2.0 for i in range(40)]
    fraca = [200.0 - i * 2.0 for i in range(40)]
    series = [SeriePrecos(moeda="bitcoin", precos=forte),
              SeriePrecos(moeda="ethereum", precos=fraca),
              SeriePrecos(moeda="solana", precos=fraca)]
    carteira = Carteira(Config())
    decisoes = rodar_ciclo(series, carteira, Config(),
                           agora="2026-12-15T00:00:00Z",
                           variante="controle_regime_candidato")
    btc = [d for d in decisoes if d["moeda"] == "bitcoin"][0]
    assert btc["acao"] == "parado"
    assert "market-regime gate" in btc["motivo"]
    assert carteira.posicoes == {}
    carteira2 = Carteira(Config())
    decisoes2 = rodar_ciclo([SeriePrecos(moeda="bitcoin", precos=forte)],
                            carteira2, Config(),
                            agora="2026-12-15T00:00:00Z",
                            variante="controle_regime_candidato")
    assert decisoes2[0]["acao"] == "compra"
    assert decisoes2[0]["valor_usd"] == 800.0


def test_candidato_saida_regime_vende_long_quando_mercado_vira():
    # Pre-registered candidate (PORTAO.md): identical to the regime
    # candidate, except open longs are sold when the median 7-day
    # momentum falls below 0%, whatever the coin's own score. The
    # held coin is still rising on its own; two falling coins pull
    # the median negative, so the long is cut. Alone (median = its
    # own positive momentum) the same long is held.
    from simulador.data import SeriePrecos
    forte = [100.0 + i * 2.0 for i in range(40)]
    fraca = [200.0 - i * 2.0 for i in range(40)]
    carteira = Carteira(Config())
    carteira.posicoes["bitcoin"] = {"qtd": 4.0, "preco_medio": 170.0}
    carteira.caixa_usd = 9_200.0
    series = [SeriePrecos(moeda="bitcoin", precos=forte),
              SeriePrecos(moeda="ethereum", precos=fraca),
              SeriePrecos(moeda="solana", precos=fraca)]
    decisoes = rodar_ciclo(series, carteira, Config(),
                           agora="2026-12-15T00:00:00Z",
                           variante="controle_saida_regime_candidato")
    btc = [d for d in decisoes if d["moeda"] == "bitcoin"][0]
    assert btc["acao"] == "venda"
    assert "regime exit" in btc["motivo"]
    assert "bitcoin" not in carteira.posicoes
    carteira2 = Carteira(Config())
    carteira2.posicoes["bitcoin"] = {"qtd": 4.0, "preco_medio": 170.0}
    carteira2.caixa_usd = 9_200.0
    decisoes2 = rodar_ciclo([SeriePrecos(moeda="bitcoin", precos=forte)],
                            carteira2, Config(),
                            agora="2026-12-15T00:00:00Z",
                            variante="controle_saida_regime_candidato")
    assert decisoes2[0]["acao"] != "venda"
    assert "bitcoin" in carteira2.posicoes
