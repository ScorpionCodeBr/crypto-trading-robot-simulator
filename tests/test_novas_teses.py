"""Tests of the new theses adopted on 09/12/2026 (see RELATORIO_TESE.md,
"Troca de teses — 09/12/2026").

The three losing theses were replaced, names kept:
- controle: trend follower, long only (buy >= 60, sell < 55, take-profit 10%).
- take_profit: trend follower + restricted short (score <= 35 AND 7d
  momentum < -10%), take-profit 10%.
- entrada_antecipada: classic long rules (buy >= 75, sell < 50) +
  restricted short, no take-profit.

The score is mocked (like test_sleeves.py) to isolate each rule.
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


# --- controle: trend follower, long only ---

def test_controle_compra_com_score_60_e_momentum_positivo():
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [120.0])
    with patch("simulador.agente.pontuar", return_value=_score(60.0, 5.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="controle")
    assert any(d["acao"] == "compra" for d in decisoes)
    assert carteira.posicoes["bitcoin"]["qtd"] > 0


def test_controle_nao_compra_com_momentum_negativo():
    # Score 70 but 7d momentum -1%: the expected gain (2% minimum) is not met.
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [120.0])
    with patch("simulador.agente.pontuar", return_value=_score(70.0, -1.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="controle")
    assert not any(d["acao"] == "compra" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_controle_vende_long_abaixo_de_55():
    config = Config()
    carteira = Carteira(config)
    carteira.comprar("bitcoin", 100.0, 80.0)
    series = _serie([100.0] * 39 + [105.0])
    with patch("simulador.agente.pontuar", return_value=_score(54.0, 1.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="controle")
    assert any(d["acao"] == "venda" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_controle_nao_vende_long_com_score_55():
    config = Config()
    carteira = Carteira(config)
    carteira.comprar("bitcoin", 100.0, 80.0)
    series = _serie([100.0] * 39 + [105.0])
    with patch("simulador.agente.pontuar", return_value=_score(55.0, 1.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="controle")
    assert not any(d["acao"] == "venda" for d in decisoes)
    assert "bitcoin" in carteira.posicoes


def test_controle_nunca_abre_short():
    # Even with a very low score and a strong fall, the new controle is long only.
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [70.0])
    with patch("simulador.agente.pontuar", return_value=_score(20.0, -15.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="controle")
    assert not any(d["acao"] == "short" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_controle_fecha_short_herdado_quando_score_recupera():
    # Positions opened under the old thesis are still managed: an inherited
    # short closes when the score rises to the new sell threshold (55).
    config = Config()
    carteira = Carteira(config)
    carteira.abrir_short("bitcoin", 100.0, 30.0)
    series = _serie([100.0] * 39 + [105.0])
    with patch("simulador.agente.pontuar", return_value=_score(60.0, 1.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="controle")
    assert any(d["acao"] == "venda" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_controle_mantem_short_herdado_com_score_baixo():
    config = Config()
    carteira = Carteira(config)
    carteira.abrir_short("bitcoin", 100.0, 30.0)
    series = _serie([100.0] * 39 + [95.0])
    with patch("simulador.agente.pontuar", return_value=_score(40.0, -6.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="controle")
    assert not any(d["acao"] == "venda" for d in decisoes)
    assert carteira.posicoes["bitcoin"]["qtd"] < 0


# --- take_profit: trend follower + restricted short ---

def test_take_profit_abre_short_so_em_queda_forte():
    # Gate P0.3: opening a short requires verified funding + a rate.
    config = Config(funding_verificado=True)
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [80.0])
    with patch("simulador.agente.pontuar", return_value=_score(30.0, -12.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="take_profit",
                               funding_rates={"bitcoin": 0.0001})
    assert any(d["acao"] == "short" for d in decisoes)
    assert carteira.posicoes["bitcoin"]["qtd"] < 0


def test_take_profit_nao_abre_short_com_score_40():
    # Score 40 is a fall, but not a strong fall (needs <= 35).
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [80.0])
    with patch("simulador.agente.pontuar", return_value=_score(40.0, -12.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="take_profit")
    assert not any(d["acao"] == "short" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_take_profit_nao_abre_short_com_momentum_fraco():
    # Score 30 but 7d momentum only -6%: the fall is not strong enough (needs < -10%).
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [90.0])
    with patch("simulador.agente.pontuar", return_value=_score(30.0, -6.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="take_profit")
    assert not any(d["acao"] == "short" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_take_profit_compra_tendencia_como_controle():
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [120.0])
    with patch("simulador.agente.pontuar", return_value=_score(65.0, 5.0)):
        decisoes = rodar_ciclo(series, carteira, config, variante="take_profit")
    assert any(d["acao"] == "compra" for d in decisoes)
    assert carteira.posicoes["bitcoin"]["qtd"] > 0


# --- entrada_antecipada: classic long rules + restricted short, no take-profit ---

def test_entrada_antecipada_abre_short_so_em_queda_forte():
    config = Config(funding_verificado=True)
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [80.0])
    with patch("simulador.agente.pontuar", return_value=_score(35.0, -11.0)):
        decisoes = rodar_ciclo(series, carteira, config,
                               variante="entrada_antecipada",
                               funding_rates={"bitcoin": 0.0001})
    assert any(d["acao"] == "short" for d in decisoes)
    assert carteira.posicoes["bitcoin"]["qtd"] < 0


def test_entrada_antecipada_nao_abre_short_com_momentum_menos_9():
    config = Config()
    carteira = Carteira(config)
    series = _serie([100.0] * 39 + [85.0])
    with patch("simulador.agente.pontuar", return_value=_score(30.0, -9.0)):
        decisoes = rodar_ciclo(series, carteira, config,
                               variante="entrada_antecipada")
    assert not any(d["acao"] == "short" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


def test_entrada_antecipada_sem_take_profit():
    # A long up 12% stays open: no take-profit in this thesis, and score 60
    # is above the sell threshold (50), so nothing sells it.
    config = Config()
    carteira = Carteira(config)
    carteira.comprar("bitcoin", 100.0, 80.0)
    series = _serie([100.0] * 39 + [112.0])
    with patch("simulador.agente.pontuar", return_value=_score(60.0, 5.0)):
        decisoes = rodar_ciclo(series, carteira, config,
                               variante="entrada_antecipada")
    assert not any(d["acao"] == "venda" for d in decisoes)
    assert "bitcoin" in carteira.posicoes


def test_entrada_antecipada_vende_long_abaixo_de_50():
    config = Config()
    carteira = Carteira(config)
    carteira.comprar("bitcoin", 100.0, 80.0)
    series = _serie([100.0] * 39 + [105.0])
    with patch("simulador.agente.pontuar", return_value=_score(49.0, 1.0)):
        decisoes = rodar_ciclo(series, carteira, config,
                               variante="entrada_antecipada")
    assert any(d["acao"] == "venda" for d in decisoes)
    assert "bitcoin" not in carteira.posicoes


# --- momentum floor for buys (plumbing used by the dip-buy idea) ---

def test_filtro_momentum_compra_bloqueia_queda_forte():
    # A variant with momentum_minimo_compra_pct=-2.0 does not buy the dip
    # while the 7d momentum is -5%, even with an oversold score (<= 40).
    VARIANTES["dip_teste"] = {"score_compra": 40.0, "score_venda": 65.0,
                              "inverter": True, "take_profit_pct": 0.10,
                              "permitir_short": False,
                              "momentum_minimo_compra_pct": -2.0}
    try:
        config = Config()
        carteira = Carteira(config)
        series = _serie([100.0] * 39 + [80.0])
        with patch("simulador.agente.pontuar", return_value=_score(30.0, -5.0)):
            decisoes = rodar_ciclo(series, carteira, config, variante="dip_teste")
        assert not any(d["acao"] == "compra" for d in decisoes)
        assert any(d["acao"] == "parado" and "momentum" in d["motivo"]
                   for d in decisoes)
        assert "bitcoin" not in carteira.posicoes
    finally:
        del VARIANTES["dip_teste"]


def test_filtro_momentum_compra_libera_queda_perdendo_forca():
    VARIANTES["dip_teste"] = {"score_compra": 40.0, "score_venda": 65.0,
                              "inverter": True, "take_profit_pct": 0.10,
                              "permitir_short": False,
                              "momentum_minimo_compra_pct": -2.0}
    try:
        config = Config()
        carteira = Carteira(config)
        series = _serie([100.0] * 39 + [80.0])
        with patch("simulador.agente.pontuar", return_value=_score(30.0, -1.0)):
            decisoes = rodar_ciclo(series, carteira, config, variante="dip_teste")
        assert any(d["acao"] == "compra" for d in decisoes)
        assert carteira.posicoes["bitcoin"]["qtd"] > 0
    finally:
        del VARIANTES["dip_teste"]
