"""Parallel models added 2026-12-11: two rulers (buy_and_hold, dca)
and three extra variants (tese_antiga, score_baixo, momentum_forte).
Total: controle + 10 sleeves = 11 models running in parallel, each in
its own virtual US$ 10,000 wallet."""
from simulador.agente import SLEEVES, VARIANTES, rodar_ciclo
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.portfolio import Carteira


def _serie(moeda, precos):
    return SeriePrecos(moeda=moeda, precos=precos)


def test_dez_modelos_em_paralelo():
    # 11 live models (controle + 10 sleeves) plus three discarded
    # backtest-only candidates that must never run live (PORTAO.md).
    # controle_saida_regime_candidato qualified in backtest and was
    # added as a live paper comparison sleeve 2026-12-15 by the
    # owner's delegated decision; the current thesis is unchanged.
    # 2026-12-17: nine tournament theses appended (teses_torneio.py,
    # THESES.md) — 20 live models, the eleven above untouched.
    assert len(VARIANTES) == 24  # includes one separately registered experiment
    assert len(SLEEVES) == 19
    assert set(SLEEVES) == set(VARIANTES) - {"controle",
                                              "controle_v3_candidato",
                                              "controle_posicao_candidato",
                                              "controle_regime_candidato",
                                              "dual_momentum_risco"}
    assert "controle_v3_candidato" not in SLEEVES
    assert "controle_posicao_candidato" not in SLEEVES
    assert "controle_regime_candidato" not in SLEEVES
    assert "controle_saida_regime_candidato" in SLEEVES
    # Existing sleeves keep their order/rules; the candidate is only
    # appended, so no existing wallet or thesis changes.
    assert SLEEVES[:9] == ["take_profit", "reversao", "entrada_antecipada",
                           "so_long", "buy_and_hold", "dca", "tese_antiga",
                           "score_baixo", "momentum_forte"]
    assert SLEEVES[9] == "controle_saida_regime_candidato"
    assert SLEEVES[10:] == ["rompimento_donchian", "cruzamento_medias",
                            "rsi_reversao", "momentum_top5",
                            "volatilidade_alvo", "paridade_risco",
                            "caixa_inteligente", "dca_queda",
                            "tendencia_trailing"]


def test_candidata_comeca_com_carteira_nova_de_10k():
    # Fresh virtual wallet: US$ 10,000 in stablecoin, no positions,
    # long-only (no shorts while funding is unverified, gate P0.3).
    carteira = Carteira(Config())
    assert carteira.caixa_usd == 10_000.0
    assert carteira.posicoes == {}
    cand = VARIANTES["controle_saida_regime_candidato"]
    assert cand["permitir_short"] is False
    assert cand["max_por_moeda_pct"] == 0.08


def test_buy_and_hold_compra_tudo_e_nunca_vende():
    config = Config()
    carteira = Carteira(config)
    moedas = ["bitcoin", "ethereum", "solana"]
    series = [_serie(m, [100.0] * 40) for m in moedas]
    decisoes = rodar_ciclo(series, carteira, config, variante="buy_and_hold", ciclo=1)
    assert [d["acao"] for d in decisoes] == ["compra"] * 3
    # 3 coins x 4% of US$ 10,000 = US$ 1,200 invested
    assert carteira.caixa_usd == 10_000.0 - 3 * 400.0
    # Price crashes 50%: no stop, no sell — the ruler just holds.
    series_crash = [_serie(m, [100.0] * 39 + [50.0]) for m in moedas]
    decisoes = rodar_ciclo(series_crash, carteira, config,
                           variante="buy_and_hold", ciclo=2)
    assert all(d["acao"] == "parado" for d in decisoes)
    assert len(carteira.posicoes) == 3


def test_buy_and_hold_respeita_reserva():
    config = Config()
    carteira = Carteira(config)
    from simulador.main import MOEDAS_PADRAO
    moedas = MOEDAS_PADRAO.split(",")
    series = [_serie(m, [100.0] * 40) for m in moedas]
    rodar_ciclo(series, carteira, config, variante="buy_and_hold", ciclo=1)
    # 20 coins x 4% = 80% invested, 20% reserve intact
    assert len(carteira.posicoes) == 20
    assert carteira.caixa_usd == 2_000.0


def test_dca_compra_semanal_e_faz_preco_medio():
    config = Config()
    carteira = Carteira(config)
    series = [_serie("bitcoin", [100.0] * 40)]
    d1 = rodar_ciclo(series, carteira, config, variante="dca", ciclo=1)
    assert d1[0]["acao"] == "compra"
    qtd1 = carteira.posicoes["bitcoin"]["qtd"]
    # Next cycle: no buy (weekly only)
    d2 = rodar_ciclo(series, carteira, config, variante="dca", ciclo=2)
    assert d2[0]["acao"] == "parado"
    assert carteira.posicoes["bitcoin"]["qtd"] == qtd1
    # One week later (cycle 169), price doubled: buys again, averages.
    series2 = [_serie("bitcoin", [100.0] * 39 + [200.0])]
    d3 = rodar_ciclo(series2, carteira, config, variante="dca", ciclo=169)
    assert d3[0]["acao"] == "compra"
    pos = carteira.posicoes["bitcoin"]
    assert pos["qtd"] > qtd1
    assert 100.0 < pos["preco_medio"] < 200.0


def test_tese_antiga_abre_short_na_regra_classica():
    # Falling series: weak score + 7d momentum below -5% opens a short
    # under the pre-swap rules (score <= 50), which the restricted
    # sleeves (score <= 35, momentum < -10%) would refuse more often.
    config = Config(funding_verificado=True)  # gate P0.3
    carteira = Carteira(config)
    precos = [200.0 - i * 2.0 for i in range(40)]
    series = [_serie("bitcoin", precos)]
    decisoes = rodar_ciclo(series, carteira, config, variante="tese_antiga",
                           ciclo=1, funding_rates={"bitcoin": 0.0001})
    assert decisoes[0]["acao"] == "short"
    assert carteira.posicoes["bitcoin"]["qtd"] < 0


def test_variantes_novas_parametros():
    assert VARIANTES["score_baixo"]["score_compra"] == 50.0
    assert VARIANTES["score_baixo"]["permitir_short"] is False
    assert VARIANTES["momentum_forte"]["momentum_minimo_compra_pct"] == 5.0
    assert VARIANTES["tese_antiga"]["score_compra"] == 75.0
    assert VARIANTES["tese_antiga"]["permitir_short"] is True
    assert VARIANTES["buy_and_hold"]["modo"] == "buy_and_hold"
    assert VARIANTES["dca"]["modo"] == "dca"
