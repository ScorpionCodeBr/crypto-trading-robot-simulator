"""Tests of the pre-registered gate (portao.py, approved 2026-12-15).

The old day-10 checkpoint could authorise real money on ~10 days of
paper trading, a DCA benchmark that did not exist and numbers nobody
could re-run. These tests pin the replacement: P0 (reliable
measurement) -> P1 (thesis evidence, >= 30 days and >= 30 closed
trades) -> P2 (mandatory >= 14-day testnet), thesis swaps only under
the pre-registered rule, and no new shorts while funding is
unverified. Passing every gate still authorises nothing without the
owner's express decision.
"""
from unittest.mock import patch

from simulador.agente import VARIANTES, rodar_ciclo
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.portao import (
    CRITERIOS, ITENS_P0, avaliar_p0, avaliar_p1, avaliar_p2,
    avaliar_portao, proxima_versao, shorts_novos_permitidos,
    troca_de_tese_permitida,
)
from simulador.portfolio import Carteira

P0_OK = {chave: True for chave in ITENS_P0}

PERIODO_OK = {"retorno_pct": 5.0, "buy_and_hold_pct": 2.0, "dca_pct": 3.0,
              "drawdown_max_pct": 10.0, "sharpe": 0.8,
              "walk_forward_diferenca_pp": -4.0}

P1_OK = {"dias_ao_vivo": 30, "trades_fechados": 30,
         "periodos_backtest": [dict(PERIODO_OK), dict(PERIODO_OK)],
         "ao_vivo": {"retorno_pct": 4.0, "buy_and_hold_pct": 1.0,
                     "dca_pct": 2.0, "drawdown_max_pct": 8.0,
                     "pior_dia_pct": -3.0, "governador_atuou": False}}

P2_OK = {"dias_testnet": 14, "falhas_execucao_nao_explicadas": 0,
         "replica_simulador": True, "perda_diaria_excedida": False,
         "kill_switch_testado": True}


def test_criterios_pre_registrados():
    assert CRITERIOS.versao == "portao-v1"
    assert CRITERIOS.registrado_em == "2026-12-15"
    assert CRITERIOS.min_dias_ao_vivo == 30
    assert CRITERIOS.min_trades_fechados == 30
    assert CRITERIOS.min_dias_comparacao_troca == 14
    assert CRITERIOS.diferenca_minima_troca_pp == 2.0
    assert CRITERIOS.min_dias_testnet == 14
    assert CRITERIOS.min_dias_funding_verificado == 7


def test_p0_exige_todos_os_itens_e_evidencia_ausente_falha():
    assert avaliar_p0(P0_OK).aprovado is True
    assert avaliar_p0({}).aprovado is False
    assert len(avaliar_p0({}).bloqueios) == len(ITENS_P0)
    quase = dict(P0_OK, motor_unico_reproduzivel=False)
    resultado = avaliar_p0(quase)
    assert resultado.aprovado is False
    assert any("P0.1" in b for b in resultado.bloqueios)


def test_p1_nao_abre_antes_do_p0_nem_com_amostra_curta():
    assert avaliar_p1(P1_OK, p0_aprovado=False).aprovado is False
    assert avaliar_p1(P1_OK, p0_aprovado=True).aprovado is True
    # The old checkpoint's sample — 10 days — can never pass P1.
    dez_dias = dict(P1_OK, dias_ao_vivo=10, trades_fechados=10)
    resultado = avaliar_p1(dez_dias, p0_aprovado=True)
    assert resultado.aprovado is False
    assert any("30" in b for b in resultado.bloqueios)


def test_p1_exige_dois_periodos_vencendo_benchmarks():
    um_periodo = dict(P1_OK, periodos_backtest=[dict(PERIODO_OK)])
    assert avaliar_p1(um_periodo, p0_aprovado=True).aprovado is False
    perde_dca = dict(PERIODO_OK, dca_pct=9.0)
    resultado = avaliar_p1(
        dict(P1_OK, periodos_backtest=[dict(PERIODO_OK), perde_dca]),
        p0_aprovado=True)
    assert resultado.aprovado is False
    assert any("DCA" in b for b in resultado.bloqueios)
    drawdown_alto = dict(PERIODO_OK, drawdown_max_pct=25.0)
    assert avaliar_p1(
        dict(P1_OK, periodos_backtest=[drawdown_alto, dict(PERIODO_OK)]),
        p0_aprovado=True).aprovado is False


def test_p2_testnet_obrigatoria_14_dias():
    assert avaliar_p2(P2_OK, p1_aprovado=False).aprovado is False
    assert avaliar_p2(P2_OK, p1_aprovado=True).aprovado is True
    assert avaliar_p2(dict(P2_OK, dias_testnet=13),
                      p1_aprovado=True).aprovado is False
    assert avaliar_p2(dict(P2_OK, falhas_execucao_nao_explicadas=1),
                      p1_aprovado=True).aprovado is False
    assert avaliar_p2(dict(P2_OK, kill_switch_testado=False),
                      p1_aprovado=True).aprovado is False


def test_portao_completo_nao_autoriza_real_sem_decisao_expressa():
    sem_decisao = avaliar_portao(P0_OK, P1_OK, P2_OK)
    assert all(f["aprovado"] for f in sem_decisao["fases"])
    assert sem_decisao["dinheiro_real_autorizado"] is False
    com_decisao = avaliar_portao(P0_OK, P1_OK, P2_OK,
                                 decisao_expressa_dono=True)
    assert com_decisao["dinheiro_real_autorizado"] is True
    # An express decision alone, with gates failing, authorises nothing.
    so_decisao = avaliar_portao({}, {}, {}, decisao_expressa_dono=True)
    assert so_decisao["dinheiro_real_autorizado"] is False


def _troca(**mudancas):
    base = {"p0_aprovado": True, "trades_fechados_tese_atual": 30,
            "dias_comparacao": 14, "retorno_atual_pct": -1.0,
            "retorno_candidata_pct": 2.0,
            "candidata_periodos_backtest_positivos": 2,
            "versao_atual": "controle-v2", "versao_candidata": "controle-v3"}
    base.update(mudancas)
    return troca_de_tese_permitida(**base)


def test_troca_de_tese_regra_pre_registrada():
    assert _troca().aprovado is True
    # The 09/12 swap would fail on every count: 3 days, tiny sample,
    # candidates that lost their backtest, in-place mutation.
    assert _troca(dias_comparacao=3).aprovado is False
    assert _troca(trades_fechados_tese_atual=5).aprovado is False
    assert _troca(candidata_periodos_backtest_positivos=0).aprovado is False
    assert _troca(versao_candidata="controle-v2").aprovado is False
    assert _troca(versao_candidata="controle-v5").aprovado is False
    assert _troca(p0_aprovado=False).aprovado is False
    # Difference must be strictly more than 2 p.p., current thesis negative.
    assert _troca(retorno_candidata_pct=1.0).aprovado is False
    assert _troca(retorno_atual_pct=0.5,
                  retorno_candidata_pct=4.0).aprovado is False


def test_proxima_versao_e_teses_congeladas_versionadas():
    assert proxima_versao("controle") == "controle-v2"
    assert proxima_versao("controle-v2") == "controle-v3"
    for nome, params in VARIANTES.items():
        assert params["versao"].startswith(nome + "-v"), nome


def test_shorts_suspensos_sem_funding_verificado():
    assert shorts_novos_permitidos(False, {"bitcoin": 0.0001}, "bitcoin") is False
    assert shorts_novos_permitidos(True, {}, "bitcoin") is False
    assert shorts_novos_permitidos(True, None, "bitcoin") is False
    assert shorts_novos_permitidos(True, {"bitcoin": 0.0001}, "bitcoin") is True
    # Default config: suspended (funding has never been measured).
    assert Config().funding_verificado is False


def test_agente_nao_abre_short_com_funding_nao_verificado():
    # Strong-fall signal that opens a short under verified funding
    # (see test_short.py) must stay flat under the default config,
    # with the suspension recorded in the decision history.
    serie = SeriePrecos(moeda="bitcoin",
                        precos=[200.0 - i * 2.0 for i in range(40)])
    carteira = Carteira(Config())
    score_queda = {"score": 30.0, "momentum_7d_pct": -12.0, "tendencia": 0.0,
                   "volume": 0.0, "volatilidade": 0.0, "estabilidade": 0.0,
                   "liquidez": 0.0}
    with patch("simulador.agente.pontuar", return_value=score_queda):
        decisoes = rodar_ciclo([serie], carteira, Config(),
                               agora="2026-12-15T00:00:00Z",
                               variante="take_profit")
    assert not [d for d in decisoes if d["acao"] == "short"]
    assert [d for d in decisoes if d["acao"] == "parado"
            and "P0.3" in d["motivo"]]
    assert "bitcoin" not in carteira.posicoes
