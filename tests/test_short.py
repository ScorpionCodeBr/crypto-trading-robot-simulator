"""Tests of the short (betting on a drop) — only bitcoin, ethereum, binancecoin and solana, no leverage."""
from unittest.mock import patch

from simulador.agente import rodar_ciclo
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.portfolio import Carteira


def _serie_queda(moeda):
    # Falling prices: 200, 198, ... — low score, negative momentum.
    return SeriePrecos(moeda=moeda, precos=[200.0 - i * 2.0 for i in range(40)])


def test_short_abre_so_para_bitcoin_e_ethereum():
    carteira = Carteira(Config())
    assert carteira.abrir_short("bitcoin", 100.0, 30.0) is True
    assert carteira.abrir_short("binancecoin", 100.0, 30.0) is True
    assert carteira.abrir_short("solana", 100.0, 30.0) is True
    assert carteira.abrir_short("cardano", 100.0, 30.0) is False
    assert carteira.abrir_short("ethereum", 100.0, 60.0) is False  # score too high


def test_short_ganha_quando_preco_cai():
    carteira = Carteira(Config())
    carteira.abrir_short("bitcoin", 100.0, 30.0)
    lucro = carteira.fechar_short("bitcoin", 90.0)  # fell 10%
    assert lucro > 0
    # Profit vs. initial capital (the cash already included the sale value)
    assert carteira.caixa_usd > 10_000.0


def test_short_perde_quando_preco_sobe_e_stop_dispara():
    carteira = Carteira(Config())
    carteira.abrir_short("bitcoin", 100.0, 30.0)
    carteira.verificar_stop({"bitcoin": 112.0})  # rose 12% > 10% stop
    assert "bitcoin" not in carteira.posicoes


def test_stop_dispara_e_registrado_no_historico_do_ciclo():
    # Regression: the stop close used to move only the cash — no "venda"
    # row reached historico.csv, so the trade count and the accumulated
    # fees missed it. Now rodar_ciclo records the stop as a decision.
    carteira = Carteira(Config())
    carteira.abrir_short("bitcoin", 100.0, 30.0)
    # Rising prices: +12% above the entry, past the +10% short stop.
    serie = SeriePrecos(moeda="bitcoin", precos=[100.0 + i * 0.3 for i in range(40)])
    decisoes = rodar_ciclo([serie], carteira, Config(), agora="2026-12-06T00:00:00Z")
    stops = [d for d in decisoes if d["acao"] == "venda" and "stop" in d["motivo"]]
    assert len(stops) == 1
    assert stops[0]["moeda"] == "bitcoin"
    assert stops[0]["taxas_usd"] > 0  # the buy-back fee is recorded
    assert "bitcoin" not in carteira.posicoes


def test_verificar_stop_devolve_evento_com_taxa_e_motivo():
    carteira = Carteira(Config())
    carteira.abrir_short("bitcoin", 100.0, 30.0)
    stops = carteira.verificar_stop({"bitcoin": 112.0})  # rose 12% > 10% stop
    assert len(stops) == 1
    assert stops[0]["moeda"] == "bitcoin"
    assert stops[0]["tipo"] == "short"
    assert stops[0]["taxa_usd"] > 0
    assert "stop" in stops[0]["motivo"]
    assert "bitcoin" not in carteira.posicoes


def test_agente_abre_short_com_score_baixo():
    # 09/12/2026: only the restricted short is left (score <= 35 AND 7d
    # momentum < -10%), so the score is mocked to a strong fall; controle
    # itself is long-only now and never opens a short.
    series = [_serie_queda("bitcoin"), _serie_queda("ethereum")]
    carteira = Carteira(Config())
    score_queda = {"score": 30.0, "momentum_7d_pct": -12.0, "tendencia": 0.0,
                   "volume": 0.0, "volatilidade": 0.0, "estabilidade": 0.0,
                   "liquidez": 0.0}
    with patch("simulador.agente.pontuar", return_value=score_queda):
        decisoes = rodar_ciclo(series, carteira,
                               Config(funding_verificado=True),
                               agora="2026-12-06T00:00:00Z", variante="take_profit",
                               funding_rates={"bitcoin": 0.0001, "ethereum": 0.0001})
    acoes = [d["acao"] for d in decisoes]
    assert "short" in acoes
    assert carteira.posicoes["bitcoin"]["qtd"] < 0


def test_motivo_do_short_mostra_o_limite_da_variante():
    # Regression (09/12/2026): the short-open note printed the config
    # default (score <= 50.0) even when the variant only shorts at
    # score <= 35.0 — the live history said "<= 50.0" for the
    # entrada_antecipada re-open on 09/12, while the real gate was 35.0.
    # The note must show the variant's own threshold (sc_max_short).
    series = [_serie_queda("bitcoin")]
    carteira = Carteira(Config())
    score_queda = {"score": 30.0, "momentum_7d_pct": -12.0, "tendencia": 0.0,
                   "volume": 0.0, "volatilidade": 0.0, "estabilidade": 0.0,
                   "liquidez": 0.0}
    with patch("simulador.agente.pontuar", return_value=score_queda):
        decisoes = rodar_ciclo(series, carteira,
                               Config(funding_verificado=True),
                               agora="2026-12-06T00:00:00Z", variante="take_profit",
                               funding_rates={"bitcoin": 0.0001})
    aberturas = [d for d in decisoes if d["acao"] == "short"]
    assert len(aberturas) == 1
    assert "score 30.0 <= 35.0" in aberturas[0]["motivo"]
    assert "50.0" not in aberturas[0]["motivo"]


def test_stop_inicia_cooldown_de_3_ciclos():
    # Regression (09/12/2026): the BTC short stopped out at +10% and the
    # agent reopened it in the SAME cycle, 10.7% worse. A stop now
    # rests the coin for 3 cycles (the stop cycle + 2), long or short.
    carteira = Carteira(Config())
    carteira.abrir_short("bitcoin", 100.0, 30.0)
    carteira.verificar_stop({"bitcoin": 112.0}, ciclo=10)
    assert carteira.cooldowns == {"bitcoin": 10}
    assert carteira.em_cooldown("bitcoin", 10) is True
    assert carteira.em_cooldown("bitcoin", 11) is True
    assert carteira.em_cooldown("bitcoin", 12) is True
    assert carteira.em_cooldown("bitcoin", 13) is False
    assert carteira.em_cooldown("ethereum", 10) is False
    assert carteira.cooldown_restante("bitcoin", 10) == 3
    assert carteira.cooldown_restante("bitcoin", 12) == 1


def test_cooldown_bloqueia_reabertura_de_short():
    carteira = Carteira(Config())
    carteira.cooldowns = {"bitcoin": 5}
    series = [_serie_queda("bitcoin")]  # would open a short without the cooldown
    # Mocked strong fall (score 30, momentum -12%): under the restricted
    # short rule this opens a short — unless the cooldown blocks it.
    score_queda = {"score": 30.0, "momentum_7d_pct": -12.0, "tendencia": 0.0,
                   "volume": 0.0, "volatilidade": 0.0, "estabilidade": 0.0,
                   "liquidez": 0.0}
    with patch("simulador.agente.pontuar", return_value=score_queda):
        decisoes = rodar_ciclo(series, carteira, Config(),
                               agora="2026-12-09T00:00:00Z", ciclo=5,
                               variante="take_profit")
    assert not [d for d in decisoes if d["acao"] == "short"]
    assert [d for d in decisoes if d["acao"] == "parado"
            and "cooldown" in d["motivo"]]
    assert "bitcoin" not in carteira.posicoes
    # Cooldown expired (cycle 8): the same signal opens the short again.
    with patch("simulador.agente.pontuar", return_value=score_queda):
        decisoes = rodar_ciclo(series, carteira,
                               Config(funding_verificado=True),
                               agora="2026-12-09T03:00:00Z", ciclo=8,
                               variante="take_profit",
                               funding_rates={"bitcoin": 0.0001})
    assert [d for d in decisoes if d["acao"] == "short"]
    assert carteira.posicoes["bitcoin"]["qtd"] < 0


def test_cooldown_tambem_bloqueia_compra():
    carteira = Carteira(Config())
    carteira.cooldowns = {"bitcoin": 5}
    # Strong rise: score high, expected gain > 2% — would buy without the cooldown.
    serie = SeriePrecos(moeda="bitcoin", precos=[100.0 + i * 1.0 for i in range(40)])
    decisoes = rodar_ciclo([serie], carteira, Config(),
                           agora="2026-12-09T00:00:00Z", ciclo=5)
    assert not [d for d in decisoes if d["acao"] == "compra"]
    assert [d for d in decisoes if d["acao"] == "parado"
            and "cooldown" in d["motivo"]]


def test_take_profit_nao_inicia_cooldown():
    # Only stops rest the coin; a take-profit close leaves it free to trade.
    carteira = Carteira(Config())
    carteira.abrir_short("bitcoin", 100.0, 30.0)
    serie = SeriePrecos(moeda="bitcoin", precos=[100.0 - i * 0.3 for i in range(40)])
    decisoes = rodar_ciclo([serie], carteira, Config(),
                           agora="2026-12-09T00:00:00Z", variante="controle")
    assert [d for d in decisoes if d["acao"] == "venda"
            and "take-profit" in d["motivo"]]
    assert carteira.cooldowns == {}


def test_cooldown_sobrevive_ao_estado(tmp_path):
    # Full path: cycle 1 opens the short, cycle 2 stops it out, and the
    # cooldown is written to estado.json for the next cycles to respect.
    # 09/12/2026: uses take_profit (restricted short) with a mocked strong
    # fall — controle is long-only now and never opens a short.
    import json

    from simulador.main import _rodar_uma_tese

    estado = tmp_path / "estado.json"
    historico = tmp_path / "historico.csv"
    evolucao = tmp_path / "evolucao.csv"
    score_queda = {"score": 30.0, "momentum_7d_pct": -12.0, "tendencia": 0.0,
                   "volume": 0.0, "volatilidade": 0.0, "estabilidade": 0.0,
                   "liquidez": 0.0}
    with patch("simulador.agente.pontuar", return_value=score_queda):
        _rodar_uma_tese([_serie_queda("bitcoin")],
                        Config(funding_verificado=True), estado, historico,
                        evolucao, "take_profit", {"bitcoin": 0.0001},
                        "2026-12-09T00:00:00Z")
    assert json.loads(estado.read_text())["posicoes"]["bitcoin"]["qtd"] < 0
    serie_subida = SeriePrecos(moeda="bitcoin",
                               precos=[100.0 + i * 1.0 for i in range(40)])
    score_alta = {"score": 80.0, "momentum_7d_pct": 5.0, "tendencia": 0.0,
                  "volume": 0.0, "volatilidade": 0.0, "estabilidade": 0.0,
                  "liquidez": 0.0}
    with patch("simulador.agente.pontuar", return_value=score_alta):
        _rodar_uma_tese([serie_subida], Config(), estado, historico,
                        evolucao, "take_profit", {}, "2026-12-09T01:00:00Z")
    salvo = json.loads(estado.read_text())
    assert salvo["cooldowns"] == {"bitcoin": 2}
    assert "bitcoin" not in salvo["posicoes"]
