"""R02 intent-first engine: flag off untouched, equivalence measured.

Oracles, in order of independence: the live shadow tape rows recorded
2026-12-18 (copied below, so the test does not chase state/), the
recorded 20-coin snapshot replayed cycle by cycle against the live
engine, and labelled synthetic wallets for the branches the snapshot
window does not reach (short stop, funding, trailing meta, dust).
Divergences are asserted as named, bounded facts -- never tolerated
silently. Fictitious money, no network, shorts never reopened (the
short here is a pre-existing synthetic position being closed).
"""
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest

from simulador import agente
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.intencao import IntencaoOrdem
from simulador.intencao_primeiro import (
    INTENCAO_PRIMEIRO_ATIVO_NO_VIVO, PlanoCiclo, PlanoRecusado,
    comparar_ciclo, comparar_repeticao, emitir_plano, executar_plano_paper,
    resumir_comparacoes, rodar_ciclo_com_flag)
from simulador.portfolio import Carteira

AGORA = "2026-12-18T12:00:00+00:00"
GRAVADO = (Path(__file__).parent.parent / "data" / "recorded"
           / "binance-20coins-121d-2026-12-15.json")
ALTA = [100.0 + i * 2.0 for i in range(40)]


def _series_gravadas(dias=None):
    dados = json.loads(GRAVADO.read_text(encoding="utf-8"))
    return [SeriePrecos(s["moeda"], s["precos"][:dias], fonte=s["fonte"])
            for s in dados["series"]]


# --- The flag, off ------------------------------------------------------------

def test_flag_off_is_the_live_function_itself_and_default():
    assert INTENCAO_PRIMEIRO_ATIVO_NO_VIVO is False
    series = [SeriePrecos("bitcoin", ALTA, fonte="sintetico")]
    with patch.object(agente, "rodar_ciclo",
                      wraps=agente.rodar_ciclo) as vivo:
        decisoes = rodar_ciclo_com_flag(
            series, Carteira(config=Config()), Config(), agora=AGORA,
            variante="controle", ciclo=3)
    assert vivo.call_count == 1          # delegated, not reimplemented
    outra = Carteira(config=Config())
    assert decisoes == agente.rodar_ciclo(
        series, outra, Config(), agora=AGORA, variante="controle", ciclo=3)


def test_live_cycle_does_not_import_this_module():
    # Updated 2026-12-18, dated, when the simulated robot cohort
    # landed (ROBOT_COHORT.md, the owner's order of that day). The
    # original pin said the word intencao_primeiro never appears in
    # main.py at all. That sentence is no longer true and is not
    # worked around with an indirect name: _cmd_ciclo now imports the
    # COHORT lazily, in one block after the live sample has persisted,
    # and the cohort imports this module. What the pin protects is
    # unchanged and still asserted here: the P1 decision path
    # (agente, teses_torneio) never reaches the new path, main.py
    # never imports it directly or at module level, the cohort is
    # reached exactly once and only after persistence, and both P1
    # flags stay False. The behavioural half -- a cycle with and
    # without the cohort leaves identical trees outside
    # state/coorte_robo/ -- is tests/test_coorte_equivalencia.py.
    from simulador.execucao_simulada import ATIVO_NO_VIVO
    assert INTENCAO_PRIMEIRO_ATIVO_NO_VIVO is False
    assert ATIVO_NO_VIVO is False
    raiz = Path(agente.__file__).parent
    for nome in ("agente.py", "teses_torneio.py"):
        assert "intencao_primeiro" not in (raiz / nome).read_text(
            encoding="utf-8"), nome
        assert "coorte" not in (raiz / nome).read_text(encoding="utf-8"), nome
    fonte = (raiz / "main.py").read_text(encoding="utf-8")
    imports = [l.strip() for l in fonte.splitlines()
               if l.strip().startswith(("import ", "from "))]
    assert not [l for l in imports if "intencao_primeiro" in l
                or "execucao_simulada" in l]
    coorte = [l for l in imports if "coorte_robo" in l]
    assert coorte == ["from simulador.coorte_robo import rodar_coorte"]
    # After the sleeves persisted, before the self-assessment.
    assert fonte.index("for nome in SLEEVES:") \
        < fonte.index("rodar_coorte(") \
        < fonte.index("auto = gerar_autoavaliacao")


def test_emission_moves_nothing_in_the_real_wallet():
    series = _series_gravadas()
    parcial = [SeriePrecos(s.moeda, s.precos[:33], fonte=s.fonte)
               for s in series]
    carteira = Carteira(config=Config())
    plano = emitir_plano(parcial, carteira, Config(), agora=AGORA,
                         variante="controle", ciclo=1)
    assert len(plano.intencoes) == 7     # real recorded buys, day 32
    assert carteira.caixa_usd == 10_000.0 and carteira.posicoes == {}
    assert all(i.valida_ate > i.emitida_em and i.motivo
               for i in plano.intencoes)
    fills = executar_plano_paper(plano, carteira, Config())
    assert len(fills) == 7 and len(carteira.posicoes) == 7
    assert carteira.caixa_usd == 10_000.0 - 7 * 400.0


# --- Live shadow tape as oracle (rows recorded 2026-12-18) -------------------
# (modelo, moeda, valor, preco, qtd_depois, taxas) -- intencoes_sombra.csv,
# all "ok" opening buys from an empty position.
FITA_VIVA = [
    ("controle_saida_regime_candidato", "litecoin", 800.0, 41.06, 19.454457, 1.2),
    ("controle_saida_regime_candidato", "tron", 800.0, 0.2796, 2856.938484, 1.2),
    ("cruzamento_medias", "litecoin", 600.0, 41.06, 14.590843, 0.9),
    ("score_baixo", "arbitrum", 400.0, 0.1062, 3760.828625, 0.6),
    ("score_baixo", "avalanche-2", 400.0, 5.988, 66.700067, 0.6),
    ("score_baixo", "cardano", 400.0, 0.1294, 3086.553323, 0.6),
    ("score_baixo", "polkadot", 400.0, 0.582, 686.254296, 0.6),
]


@pytest.mark.parametrize("modelo,moeda,valor,preco,qtd,taxa", FITA_VIVA)
def test_paper_executor_reproduces_the_live_tape_trade_for_trade(
        modelo, moeda, valor, preco, qtd, taxa):
    intencao = IntencaoOrdem(
        id_cliente=f"fita-{modelo}-{moeda}", moeda=moeda, lado="comprar",
        valor_usd=valor, preco_referencia=preco, modelo=modelo,
        reduzir_apenas=False, emitida_em=AGORA,
        valida_ate="2026-12-18T12:10:00+00:00")
    plano = PlanoCiclo(modelo, 1, AGORA, [], [("intencao", intencao,
                                               {"equivalencia": "ok"})],
                       [], {}, {}, 10_000.0, {})
    carteira = Carteira(config=Config())
    (fill,) = executar_plano_paper(plano, carteira, Config())
    assert fill["taxa_usd"] == taxa
    assert carteira.posicoes[moeda]["qtd"] == qtd      # exact, 6 decimals
    assert carteira.caixa_usd == 10_000.0 - valor


# --- Recorded snapshot, cycle by cycle ---------------------------------------

def test_recorded_replay_equivalence_with_named_rounding():
    series = _series_gravadas(dias=66)   # 35 cycles/model, backtest cadence
    todas = []
    for modelo in ("controle", "dca", "paridade_risco",
                   "tendencia_trailing"):
        todas += comparar_repeticao(series, modelo)
    r = resumir_comparacoes(todas)
    assert r["ciclos"] == 140 and r["trades"] > 150
    assert r["decisoes_diferentes"] == 0
    assert r["taxas_diferentes"] == []           # every fee, to the cent
    assert r["recusados"] == []
    assert r["cooldowns_ou_funding_diferentes"] == 0
    # The only divergence: live branches that commit/credit unrounded
    # dollars (long stop, rebalance buys) vs the contract in cents.
    assert r["pior_diferenca_caixa_usd"] <= 0.02
    assert all("paridade_risco" in d for d in r["posicoes_diferentes"])
    assert r["estado_persistido_igual"] >= r["ciclos"] - 12


def test_flag_on_continuous_run_tracks_the_live_book():
    series = _series_gravadas(dias=55)
    finais = {}
    for rotulo, flag in (("vivo", False), ("intencao", True)):
        carteira = Carteira(config=Config())
        for dia in range(31, 55):
            parcial = [SeriePrecos(s.moeda, s.precos[:dia + 1],
                                   fonte=s.fonte) for s in series]
            rodar_ciclo_com_flag(
                parcial, carteira, Config(), intencao_primeiro=flag,
                agora=AGORA, variante="controle",
                ciclo=(dia - 31) * 24 + 1)
        finais[rotulo] = carteira
    vivo, outra = finais["vivo"], finais["intencao"]
    assert vivo.posicoes == outra.posicoes
    assert vivo.cooldowns == outra.cooldowns
    assert abs(vivo.caixa_usd - outra.caixa_usd) <= 0.05   # stop rounding


# --- Branches the snapshot window does not reach (synthetic, labelled) ------

def test_stop_funding_and_short_stop_in_one_cycle():
    carteira = Carteira(config=Config(), caixa_usd=5_000.0, posicoes={
        "bitcoin": {"qtd": 3.333333, "preco_medio": 100.0},
        "ethereum": {"qtd": -8.0, "preco_medio": 100.0, "tipo": "short"},
        "solana": {"qtd": -4.0, "preco_medio": 100.0, "tipo": "short"}})
    series = [SeriePrecos("bitcoin", [100.0, 81.37], fonte="sintetico"),
              SeriePrecos("ethereum", [100.0, 112.0], fonte="sintetico"),
              SeriePrecos("solana", [100.0, 95.0], fonte="sintetico")]
    c = comparar_ciclo(series, carteira, Config(), agora=AGORA,
                       variante="controle", ciclo=10,
                       funding_rates={"solana": 0.0001})
    assert c.executavel and c.trades == 2 and c.decisoes_iguais
    assert c.taxas_iguais and c.posicoes_iguais
    assert c.cooldowns_iguais and c.funding_igual
    assert abs(c.diferenca_caixa_usd) <= 0.01    # long stop, unrounded live
    plano = emitir_plano(series, carteira, Config(), agora=AGORA,
                         variante="controle", ciclo=10,
                         funding_rates={"solana": 0.0001})
    tipos = [(i.moeda, i.lado, i.tipo, i.reduzir_apenas, i.quantidade_alvo)
             for i in plano.intencoes]
    assert ("ethereum", "comprar", "short", True, 8.0) in tipos
    assert plano.cooldowns == {"bitcoin": 10, "ethereum": 10}
    assert [e[0] for e in plano.eventos] == ["intencao", "intencao",
                                             "funding"]


def test_trailing_peak_is_strategy_state_not_an_order():
    precos = [100.0 + i for i in range(30)]      # closes keep rising
    carteira = Carteira(config=Config(), caixa_usd=9_000.0, posicoes={
        "bitcoin": {"qtd": 5.0, "preco_medio": 100.0,
                    "maior_fechamento": 110.0, "ciclo_entrada": 1}})
    series = [SeriePrecos("bitcoin", precos, fonte="sintetico")]
    plano = emitir_plano(series, carteira, Config(), agora=AGORA,
                         variante="tendencia_trailing", ciclo=50)
    assert plano.intencoes == []                 # no trade this cycle...
    assert plano.meta_posicoes["bitcoin"]["maior_fechamento"] == precos[-1]
    executar_plano_paper(plano, carteira, Config())
    assert carteira.posicoes["bitcoin"]["maior_fechamento"] == precos[-1]


def test_dust_trim_plan_is_refused_whole_and_moves_nothing():
    # A tournament trim that deletes sub-minimum dust unpaid: the shadow
    # mapping flags the dollars; the executor must not encode money
    # vanishing, nor silently pay the dust and change the thesis.
    intencao = IntencaoOrdem(
        id_cliente="c1-paridade-bitcoin", moeda="bitcoin", lado="vender",
        valor_usd=120.0, preco_referencia=100.0, reduzir_apenas=True,
        quantidade_alvo=1.2, emitida_em=AGORA,
        valida_ate="2026-12-18T12:10:00+00:00")
    plano = PlanoCiclo(
        "paridade_risco", 1, AGORA, [],
        [("intencao", intencao,
          {"equivalencia": "divergente",
           "nota": "dolares nao reconciliam: registro implica US$ 100.00, "
                   "quantidade que moveu vale US$ 120.00"})],
        [], {}, {}, 5_000.0, {})
    carteira = Carteira(config=Config(), caixa_usd=5_000.0, posicoes={
        "bitcoin": {"qtd": 1.2, "preco_medio": 90.0}})
    antes = deepcopy((carteira.caixa_usd, carteira.posicoes))
    with pytest.raises(PlanoRecusado, match="nao executavel"):
        executar_plano_paper(plano, carteira, Config())
    assert (carteira.caixa_usd, carteira.posicoes) == antes


def test_reduce_only_beyond_the_position_is_refused():
    intencao = IntencaoOrdem(
        id_cliente="c1-x-bitcoin", moeda="bitcoin", lado="vender",
        valor_usd=500.0, preco_referencia=100.0, reduzir_apenas=True,
        quantidade_alvo=5.0, emitida_em=AGORA,
        valida_ate="2026-12-18T12:10:00+00:00")
    plano = PlanoCiclo("controle", 1, AGORA, [],
                       [("intencao", intencao, {"equivalencia": "ok"})],
                       [], {}, {}, 5_000.0, {})
    carteira = Carteira(config=Config(), caixa_usd=5_000.0, posicoes={
        "bitcoin": {"qtd": 1.0, "preco_medio": 90.0}})
    with pytest.raises(PlanoRecusado, match="maior que a posicao"):
        executar_plano_paper(plano, carteira, Config())


def test_refusal_mid_plan_leaves_no_half_executed_cycle():
    compra = IntencaoOrdem(
        id_cliente="c1-x-solana", moeda="solana", lado="comprar",
        valor_usd=400.0, preco_referencia=100.0, reduzir_apenas=False,
        emitida_em=AGORA, valida_ate="2026-12-18T12:10:00+00:00")
    impossivel = IntencaoOrdem(
        id_cliente="c1-x-bitcoin", moeda="bitcoin", lado="vender",
        valor_usd=500.0, preco_referencia=100.0, reduzir_apenas=True,
        quantidade_alvo=5.0, emitida_em=AGORA,
        valida_ate="2026-12-18T12:10:00+00:00")
    plano = PlanoCiclo("controle", 1, AGORA, [],
                       [("intencao", compra, {"equivalencia": "ok"}),
                        ("intencao", impossivel, {"equivalencia": "ok"})],
                       [], {}, {}, 5_000.0, {})
    carteira = Carteira(config=Config(), caixa_usd=5_000.0, posicoes={
        "bitcoin": {"qtd": 1.0, "preco_medio": 90.0}})
    with pytest.raises(PlanoRecusado):
        executar_plano_paper(plano, carteira, Config())
    assert carteira.caixa_usd == 5_000.0
    assert list(carteira.posicoes) == ["bitcoin"]   # the buy did not land
