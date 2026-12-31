"""Tests of the parallel theses (sleeves): take-profit and mean reversion.

Each sleeve runs the same `rodar_ciclo` with a different variant
(VARIANTES in agente.py), in its own virtual wallet. The tests
fix the score by mocking `pontuar` to isolate each thesis's rule.
"""
from unittest.mock import patch

from simulador.agente import VARIANTES, rodar_ciclo
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.portfolio import Carteira


def _serie(precos):
    return [SeriePrecos("bitcoin", list(precos))]


def _score(valor, momentum=0.0):
    return {"score": valor, "momentum_7d_pct": momentum,
            "tendencia": 0.0, "volume": 0.0, "volatilidade": 0.0,
            "estabilidade": 0.0, "liquidez": 0.0}


def test_variantes_definidas():
    assert set(VARIANTES) == {"controle", "take_profit", "reversao",
                              "entrada_antecipada", "so_long",
                              "buy_and_hold", "dca", "tese_antiga",
                              "score_baixo", "momentum_forte",
                              "controle_v3_candidato",
                              "controle_posicao_candidato",
                              "controle_regime_candidato",
                              "controle_saida_regime_candidato",
                              # Tournament theses, 2026-12-17 (THESES.md)
                              "rompimento_donchian", "cruzamento_medias",
                              "rsi_reversao", "momentum_top5",
                              "volatilidade_alvo", "paridade_risco",
                              "caixa_inteligente", "dca_queda",
                              "tendencia_trailing", "dual_momentum_risco"}
    # Experimental sidecar only: registered for backtest/sidecar limits,
    # never included in the ordinary live sleeve roster.
    assert VARIANTES["dual_momentum_risco"]["experimento_externo"] is True
    # Candidate only (never a live sleeve): wider exit hysteresis and
    # no take-profit vs controle-v2, everything else identical.
    cand = VARIANTES["controle_v3_candidato"]
    assert cand["score_compra"] == 60.0
    assert cand["score_venda"] == 45.0
    assert cand["take_profit_pct"] == 0.0
    assert cand["permitir_short"] is False
    # Candidate only (never a live sleeve): identical to controle-v2
    # except the per-coin slice is 8% instead of 4% (position sizing).
    cand2 = VARIANTES["controle_posicao_candidato"]
    assert cand2["score_compra"] == 60.0
    assert cand2["score_venda"] == 55.0
    assert cand2["take_profit_pct"] == 0.10
    assert cand2["permitir_short"] is False
    assert cand2["max_por_moeda_pct"] == 0.08
    # Candidate only (never a live sleeve): identical to the sizing
    # candidate except new buys require a favourable market regime
    # (median 7-day momentum >= 0%).
    cand3 = VARIANTES["controle_regime_candidato"]
    assert cand3["score_compra"] == 60.0
    assert cand3["score_venda"] == 55.0
    assert cand3["take_profit_pct"] == 0.10
    assert cand3["permitir_short"] is False
    assert cand3["max_por_moeda_pct"] == 0.08
    assert cand3["regime_momentum_mediano_minimo_pct"] == 0.0
    # Live comparison sleeve since 2026-12-15 (owner-approved):
    # identical to the regime candidate except open longs are also
    # sold when the median 7-day momentum falls below 0% (regime exit).
    cand4 = VARIANTES["controle_saida_regime_candidato"]
    assert cand4["score_compra"] == 60.0
    assert cand4["score_venda"] == 55.0
    assert cand4["take_profit_pct"] == 0.10
    assert cand4["permitir_short"] is False
    assert cand4["max_por_moeda_pct"] == 0.08
    assert cand4["regime_momentum_mediano_minimo_pct"] == 0.0
    assert cand4["regime_saida_momentum_mediano_pct"] == 0.0
    # 09/12/2026: the three losing theses were replaced (see RELATORIO_TESE.md,
    # "Troca de teses — 09/12/2026"). Names kept, rules changed.
    assert VARIANTES["controle"]["take_profit_pct"] == 0.10
    assert VARIANTES["controle"]["score_compra"] == 60.0  # trend follower, long only
    assert VARIANTES["controle"]["score_venda"] == 55.0
    assert VARIANTES["controle"]["permitir_short"] is False
    assert VARIANTES["take_profit"]["take_profit_pct"] == 0.10
    assert VARIANTES["take_profit"]["score_compra"] == 60.0  # trend + restricted short
    assert VARIANTES["take_profit"]["score_maximo_short"] == 35.0
    assert VARIANTES["take_profit"]["momentum_minimo_short_pct"] == -10.0
    assert VARIANTES["reversao"]["inverter"] is True
    assert VARIANTES["reversao"]["permitir_short"] is False
    assert VARIANTES["entrada_antecipada"]["score_compra"] == 75.0  # restricted short
    assert VARIANTES["entrada_antecipada"]["score_venda"] == 50.0
    assert VARIANTES["entrada_antecipada"]["score_maximo_short"] == 35.0
    assert VARIANTES["entrada_antecipada"]["momentum_minimo_short_pct"] == -10.0
    assert VARIANTES["entrada_antecipada"]["take_profit_pct"] == 0.0
    assert VARIANTES["so_long"]["permitir_short"] is False
    assert VARIANTES["so_long"]["score_compra"] == 75.0


def test_take_profit_fecha_long_com_10_porcento():
    config = Config()
    carteira = Carteira(config)
    carteira.comprar("bitcoin", 100.0, 80.0)
    assert "bitcoin" in carteira.posicoes
    series = _serie([100.0] * 39 + [112.0])
    with patch("simulador.agente.pontuar", return_value=_score(60.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="take_profit")
    venda = [d for d in decisoes if d["acao"] == "venda"]
    assert venda and "take-profit" in venda[0]["motivo"]
    assert "bitcoin" not in carteira.posicoes


def test_take_profit_nao_fecha_antes_dos_10_porcento():
    config = Config()
    carteira = Carteira(config)
    carteira.comprar("bitcoin", 100.0, 80.0)
    series = _serie([100.0] * 39 + [105.0])
    with patch("simulador.agente.pontuar", return_value=_score(60.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="take_profit")
    assert not any(d["acao"] == "venda" for d in decisoes)
    assert "bitcoin" in carteira.posicoes


def test_take_profit_fecha_short_com_queda_de_10_porcento():
    config = Config()
    carteira = Carteira(config)
    carteira.abrir_short("bitcoin", 100.0, 30.0)
    assert carteira.posicoes["bitcoin"]["qtd"] < 0
    series = _serie([100.0] * 39 + [89.0])
    with patch("simulador.agente.pontuar", return_value=_score(30.0, -6.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="take_profit")
    venda = [d for d in decisoes if d["acao"] == "venda"]
    assert venda and "take-profit" in venda[0]["motivo"]
    assert "bitcoin" not in carteira.posicoes


def test_controle_tem_take_profit():
    # 12/07/2026: the control was switched to the take_profit thesis (+10%).
    config = Config()
    carteira = Carteira(config)
    carteira.comprar("bitcoin", 100.0, 80.0)
    series = _serie([100.0] * 39 + [112.0])
    with patch("simulador.agente.pontuar", return_value=_score(60.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="controle")
    assert any(d["acao"] == "venda" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_reversao_compra_sobrevendido():
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [80.0])
    with patch("simulador.agente.pontuar", return_value=_score(30.0, -12.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="reversao")
    compra = [d for d in decisoes if d["acao"] == "compra"]
    assert compra and "reversal" in compra[0]["motivo"]
    assert carteira.posicoes["bitcoin"]["qtd"] > 0


def test_reversao_nao_compra_score_alto():
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [120.0])
    with patch("simulador.agente.pontuar", return_value=_score(80.0, 8.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="reversao")
    assert not any(d["acao"] == "compra" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_reversao_vende_quando_score_sobe():
    config = Config()
    carteira = Carteira(config)
    carteira.comprar("bitcoin", 100.0, 80.0)
    series = _serie([100.0] * 39 + [110.0])
    with patch("simulador.agente.pontuar", return_value=_score(70.0, 5.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="reversao")
    venda = [d for d in decisoes if d["acao"] == "venda"]
    assert venda and "reversal" in venda[0]["motivo"]
    assert "bitcoin" not in carteira.posicoes


def test_reversao_nunca_abre_short():
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [70.0])
    with patch("simulador.agente.pontuar", return_value=_score(20.0, -15.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="reversao")
    assert not any(d["acao"] == "short" for d in decisoes)
    # With score 20 the reversal BUYS (long), never opens a short.
    assert carteira.posicoes["bitcoin"]["qtd"] > 0


def test_entrada_antecipada_compra_com_score_80():
    # 09/12/2026: entrada_antecipada went back to buying only with score >= 75.
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [120.0])
    with patch("simulador.agente.pontuar", return_value=_score(80.0, 8.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="entrada_antecipada")
    assert any(d["acao"] == "compra" for d in decisoes)
    assert "bitcoin" in carteira.posicoes


def test_entrada_antecipada_nao_compra_com_score_70():
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [120.0])
    with patch("simulador.agente.pontuar", return_value=_score(70.0, 8.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="entrada_antecipada")
    assert not any(d["acao"] == "compra" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_controle_compra_com_score_70():
    # 09/12/2026: controle is now a trend follower that buys with score >= 60.
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [120.0])
    with patch("simulador.agente.pontuar", return_value=_score(70.0, 8.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="controle")
    assert any(d["acao"] == "compra" for d in decisoes)
    assert "bitcoin" in carteira.posicoes


def test_controle_nao_compra_com_score_55():
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [120.0])
    with patch("simulador.agente.pontuar", return_value=_score(55.0, 8.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="controle")
    assert not any(d["acao"] == "compra" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_so_long_nunca_abre_short():
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [70.0])
    with patch("simulador.agente.pontuar", return_value=_score(20.0, -15.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="so_long")
    assert not any(d["acao"] == "short" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_so_long_compra_com_score_alto():
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [120.0])
    with patch("simulador.agente.pontuar", return_value=_score(80.0, 8.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="so_long")
    assert any(d["acao"] == "compra" for d in decisoes)
    assert carteira.posicoes["bitcoin"]["qtd"] > 0
