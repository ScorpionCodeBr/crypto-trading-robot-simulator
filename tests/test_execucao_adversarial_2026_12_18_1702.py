"""Adversarial hunt on faithful execution + cohort ledger (2026-12-18).

The cohort is a LIVE sample (3rd cycle at the hunt), so every fix
here is a named refusal of corrupted input only: valid executions,
the real cohort tape (replay, reconciliation of every committed
cycle, the results report) and a 1,188-case valid battery were
byte-identical before/after, and the equivalence guard below passes
on the base commit unchanged. Anything that would move a VALID
decision, fee or threshold was left for the dated queue instead
(arrival price far from the mid, paper buy above cash, maker rebate).

Each defect was measured on the base first; the numbers in the
comments are what the base actually did. Fictitious money only.
"""
import json
import math

import pytest

from simulador import (coorte_livro, coorte_robo, intencao_primeiro,
                       intencoes_sombra, limites_pre_trade)
from simulador.config import Config
from simulador.execucao_simulada import (CondicoesMercado, ExecutorSombra,
                                         FiltrosSimbolo, ParametrosExecucao,
                                         executar)
from simulador.intencao import IntencaoOrdem
from simulador.portfolio import Carteira

NAN, INF = float("nan"), float("inf")
CONFIG = Config()
MID = CondicoesMercado(preco_medio=100.0)
AGORA = "2026-12-18T00:00:00+00:00"


def _i(**kw):
    base = dict(id_cliente="c1-controle-bitcoin", moeda="bitcoin",
                lado="comprar", valor_usd=400.0, preco_referencia=100.0,
                reduzir_apenas=False)
    return IntencaoOrdem(**{**base, **kw})


# --- faithful execution: corrupted inputs never become a fill ---------------

@pytest.mark.parametrize("intencao,mercado,filtros,parametros", [
    # NaN age compared False against the validity window: filled.
    (_i(idade_sinal_s=NAN), MID, FiltrosSimbolo(), ParametrosExecucao()),
    (_i(idade_sinal_s=-1e9), MID, FiltrosSimbolo(), ParametrosExecucao()),
    # -50% "fee" credited US$ 200; NaN fee; 500% charged 5x the order.
    (_i(preco_limite=105.0, taxa_maker_pct=-0.5), MID,
     FiltrosSimbolo(), ParametrosExecucao()),
    (_i(preco_limite=105.0, taxa_maker_pct=NAN), MID,
     FiltrosSimbolo(), ParametrosExecucao()),
    (_i(preco_limite=105.0, taxa_maker_pct=5.0), MID,
     FiltrosSimbolo(), ParametrosExecucao()),
    # Infinite step filled with NaN quantity and NaN fee.
    (_i(), MID, FiltrosSimbolo(step_size=INF), ParametrosExecucao()),
    # NaN tick/step crashed with ValueError instead of refusing.
    (_i(), MID, FiltrosSimbolo(step_size=NAN), ParametrosExecucao()),
    (_i(), MID, FiltrosSimbolo(tick_size=NAN), ParametrosExecucao()),
    (_i(), MID, FiltrosSimbolo(tick_size=-5), ParametrosExecucao()),
    # NaN minimum notional let US$ 1 of dust fill.
    (_i(valor_usd=1.0), MID, FiltrosSimbolo(notional_minimo_usd=NAN),
     ParametrosExecucao()),
    (_i(), MID, FiltrosSimbolo(quantidade_minima=NAN), ParametrosExecucao()),
    # Negative impact/drift PAID the intent: buy at 70 / 50 on a 100 mid.
    (_i(), CondicoesMercado(preco_medio=100.0, volume_24h_usd=400.0),
     FiltrosSimbolo(), ParametrosExecucao(coeficiente_impacto=-10)),
    (_i(), CondicoesMercado(preco_medio=100.0, volatilidade_diaria_pct=0.5,
                            latencia_s=86_400),
     FiltrosSimbolo(), ParametrosExecucao(fator_deriva_adversa=-1)),
    # NaN band: reference 100x from the mid filled. NaN spread cap:
    # a 90% spread filled. NaN validity: age 1e9 s filled.
    (_i(preco_referencia=10_000.0), MID, FiltrosSimbolo(),
     ParametrosExecucao(desvio_maximo_pct=NAN)),
    (_i(), CondicoesMercado(preco_medio=100.0, spread_pct=0.9),
     FiltrosSimbolo(), ParametrosExecucao(spread_maximo_pct=NAN)),
    (_i(idade_sinal_s=1e9), MID, FiltrosSimbolo(),
     ParametrosExecucao(validade_sinal_s=NAN)),
    # bool is an int: preco=True was a US$ 1 price that filled.
    (_i(preco_referencia=True), CondicoesMercado(preco_medio=1.0),
     FiltrosSimbolo(), ParametrosExecucao()),
    (_i(), CondicoesMercado(preco_medio=100.0, volatilidade_diaria_pct=True),
     FiltrosSimbolo(), ParametrosExecucao()),
    # Negative latency was clamped to a free instant fill.
    (_i(), CondicoesMercado(preco_medio=100.0, latencia_s=-999),
     FiltrosSimbolo(), ParametrosExecucao()),
])
def test_corrupted_execution_input_is_a_named_refusal(
        intencao, mercado, filtros, parametros):
    r = executar(intencao, mercado, filtros, parametros)
    assert r.status == "rejeitada" and r.motivo
    assert r.quantidade == 0.0 and r.taxa_usd == 0.0


# --- cohort ledger: idempotency, shape, corrupted wallet --------------------

def test_repeated_id_cliente_never_books_the_fill_twice():
    # The venue returns the recorded outcome; the ledger booked it
    # AGAIN (US$ 400 debited twice, position doubled, one execution).
    carteira, executor = Carteira(config=CONFIG), ExecutorSombra(config=CONFIG)
    primeiro = coorte_livro.submeter_e_lancar(
        carteira, CONFIG, _i(), MID, executor, fonte_spread="livro_real")
    assert primeiro["tipo"] == "fill" and carteira.caixa_usd == 9_600.0
    segundo = coorte_livro.submeter_e_lancar(
        carteira, CONFIG, _i(), MID, executor, fonte_spread="livro_real")
    assert segundo["tipo"] == "recusa"
    assert "id_cliente_ja_executado" in segundo["motivos"][0]
    assert carteira.caixa_usd == 9_600.0
    assert carteira.posicoes["bitcoin"]["qtd"] == primeiro["quantidade"]


@pytest.mark.parametrize("intencao,pos,mercado", [
    # Reduce-only "comprar": priced at the buy price, credited as a
    # sale, dust stranded.
    (_i(lado="comprar", reduzir_apenas=True, quantidade_alvo=2.0,
        valor_usd=200.0), {"qtd": 2.0, "preco_medio": 90.0}, MID),
    # NaN position: every bound compared False, the close filled and
    # credited cash. Text crashed the thesis.
    (_i(lado="vender", reduzir_apenas=True, quantidade_alvo=2.0,
        valor_usd=200.0), {"qtd": NAN, "preco_medio": 90.0}, MID),
    (_i(lado="vender", reduzir_apenas=True, quantidade_alvo=2.0,
        valor_usd=200.0), {"qtd": "2", "preco_medio": 90.0}, MID),
    # ceil(NaN mid) crashed instead of a named refusal.
    (_i(lado="vender", reduzir_apenas=True, quantidade_alvo=2.0,
        valor_usd=200.0), {"qtd": 2.0, "preco_medio": 90.0},
     CondicoesMercado(preco_medio=NAN)),
    (_i(valor_usd="400"), None, MID),
])
def test_corrupted_ledger_shape_moves_no_money(intencao, pos, mercado):
    carteira = Carteira(config=CONFIG)
    if pos:
        carteira.posicoes = {"bitcoin": pos}
    antes = (carteira.caixa_usd, json.dumps(carteira.posicoes, default=str))
    evento = coorte_livro.submeter_e_lancar(
        carteira, CONFIG, intencao, mercado, ExecutorSombra(config=CONFIG),
        fonte_spread="livro_real")
    assert evento["tipo"] == "recusa" and evento["motivos"]
    assert (carteira.caixa_usd,
            json.dumps(carteira.posicoes, default=str)) == antes


@pytest.mark.parametrize("fill", [
    # NaN quantity passed reconciliation whenever cash matched.
    {"tipo": "fill", "moeda": "bitcoin", "lado": "comprar",
     "quantidade": NAN, "fluxo_caixa_usd": -400.0, "quantidade_alvo": None},
    # A "sell" of -4 coins explained a position from nothing.
    {"tipo": "fill", "moeda": "bitcoin", "lado": "vender",
     "quantidade": -4.0, "fluxo_caixa_usd": -400.0, "quantidade_alvo": None},
    {"tipo": "fill", "moeda": "bitcoin", "lado": "segurar",
     "quantidade": 4.0, "fluxo_caixa_usd": -400.0, "quantidade_alvo": None},
    {"tipo": "fill", "moeda": "bitcoin", "lado": "comprar",
     "quantidade": True, "fluxo_caixa_usd": -400.0, "quantidade_alvo": None},
])
def test_reconciliation_refuses_the_corrupted_fill_itself(fill):
    carteira = Carteira(config=CONFIG)
    carteira.caixa_usd = 9_600.0
    carteira.posicoes = {"bitcoin": {"qtd": 4.0, "preco_medio": 100.0}}
    with pytest.raises(coorte_livro.ErroReconciliacao):
        coorte_livro.reconciliar_ciclo(
            caixa_antes=10_000.0, posicoes_antes={}, carteira=carteira,
            eventos=[fill])


@pytest.mark.parametrize("eventos,carteira", [
    # Buy of -5 coins crediting US$ 500 replayed ok=True.
    ([{"tipo": "fill", "moeda": "bitcoin", "lado": "comprar",
       "quantidade": -5.0, "fluxo_caixa_usd": 500.0}],
     {"caixa_usd": 10_500.0, "posicoes": {"bitcoin": {"qtd": -5.0}}}),
    # Selling more than held, arithmetic consistent, negative long.
    ([{"tipo": "fill", "moeda": "bitcoin", "lado": "vender",
       "quantidade": 5.0, "fluxo_caixa_usd": 500.0}],
     {"caixa_usd": 10_500.0, "posicoes": {"bitcoin": {"qtd": -5.0}}}),
    # Negative cash, arithmetic consistent.
    ([{"tipo": "fill", "moeda": "bitcoin", "lado": "comprar",
       "quantidade": 200.0, "fluxo_caixa_usd": -20_000.0}],
     {"caixa_usd": -10_000.0, "posicoes": {"bitcoin": {"qtd": 200.0}}}),
])
def test_replay_never_certifies_corruption_that_adds_up(eventos, carteira):
    r = coorte_livro.replay(
        [{"eventos": eventos, "carteira_depois": carteira}], 10_000.0)
    assert r["ok"] is False and r["divergencias"]


def test_corrupt_final_line_with_blank_lines_is_really_cut(tmp_path):
    # "good\nbad\n\n": the old cut kept the corrupt line, the redone
    # cycle appended after it, and every later read raised forever.
    caminho = tmp_path / "ciclos.jsonl"
    # Real cycle-line shape since the dated tape validation
    # (2026-12-18): {"chave": "k1"} is now corruption by name.
    def valida(chave, ciclo):
        return {"chave": chave, "ciclo": ciclo, "eventos": [],
                "carteira_depois": {"caixa_usd": 10_000.0, "posicoes": {},
                                    "cooldowns": {}},
                "valor_total_usd": 10_000.0,
                "taxas_acumuladas_usd": 0.0, "trades_total": 0}
    k1, k3 = "2026-12-19T00:00:00+00:00", "2026-12-19T02:00:00+00:00"
    caminho.write_text(json.dumps(valida(k1, 1)) + '\n{"chave": trunc\n\n')
    linhas, notas = coorte_livro.ler_cauda_ciclos(caminho)
    assert [l["chave"] for l in linhas] == [k1] and notas
    with caminho.open("a") as f:
        f.write(json.dumps(valida(k3, 3)) + "\n")
    linhas, _ = coorte_livro.ler_cauda_ciclos(caminho)
    assert [l["chave"] for l in linhas] == [k1, k3]


def test_last_line_above_the_tail_window_stops_instead_of_rebasing(tmp_path):
    # One line above 1 MiB read as [] = "no cycles yet": the wallet
    # would rebirth at full capital over a real tape.
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text(json.dumps(
        {"chave": "k1", "x": "y" * (1024 * 1024 + 10)}) + "\n")
    with pytest.raises(coorte_livro.ErroReconciliacao):
        coorte_livro.ler_cauda_ciclos(caminho)


def test_commit_refuses_a_cycle_key_already_on_the_tape(tmp_path):
    linha = {"chave": "k1", "ciclo": 1, "tese": "controle", "versao": "v",
             "carteira_depois": {"caixa_usd": 10_000.0},
             "valor_total_usd": 10_000.0, "taxas_acumuladas_usd": 0.0,
             "trades_total": 0}
    coorte_livro.cometer_ciclo(tmp_path, linha)
    with pytest.raises(coorte_livro.ErroReconciliacao):
        coorte_livro.cometer_ciclo(tmp_path, dict(linha))
    assert len((tmp_path / "ciclos.jsonl").read_text().splitlines()) == 1
    coorte_livro.cometer_ciclo(tmp_path, {**linha, "chave": "k2", "ciclo": 2})
    assert len((tmp_path / "ciclos.jsonl").read_text().splitlines()) == 2


def test_duplicated_book_row_is_ambiguous_never_last_wins(tmp_path):
    caminho = tmp_path / "livro.csv"
    caminho.write_text("quando,moeda,estado,mid,spread_pct\n"
                       "T,bitcoin,ok,100,0.001\nT,bitcoin,ok,50,0.001\n"
                       "T,ethereum,ok,10,0.001\n")
    livro = coorte_robo.livro_do_ciclo(caminho, "T")
    assert "bitcoin" not in livro          # declared fallback, labelled
    assert livro["ethereum"]["mid"] == 10.0


# --- shadow intents: NaN never reconciles ------------------------------------

@pytest.mark.parametrize("decisoes,antes,depois", [
    ([{"acao": "compra", "moeda": "bitcoin", "preco": 100.0,
       "valor_usd": NAN, "taxas_usd": 0.4, "motivo": "x"}],
     {}, {"bitcoin": {"qtd": 4.0}}),
    ([{"acao": "compra", "moeda": "bitcoin", "preco": 100.0,
       "valor_usd": 400.0, "taxas_usd": NAN, "motivo": "x"}],
     {}, {"bitcoin": {"qtd": 4.0}}),
    # A -100 "fee" made US$ 300 explain US$ 400 of coins.
    ([{"acao": "compra", "moeda": "bitcoin", "preco": 100.0,
       "valor_usd": 300.0, "taxas_usd": -100.0, "motivo": "x"}],
     {}, {"bitcoin": {"qtd": 4.0}}),
    ([{"acao": "compra", "moeda": "bitcoin", "preco": 100.0,
       "valor_usd": "abc", "taxas_usd": 0.4, "motivo": "x"}],
     {}, {"bitcoin": {"qtd": 4.0}}),
    # NaN position both sides: no divergence at all on the base.
    ([], {"bitcoin": {"qtd": NAN}}, {"bitcoin": {"qtd": NAN}}),
    # Position became NaN beside a sell: invented a clean full close.
    ([{"acao": "venda", "moeda": "bitcoin", "preco": 100.0,
       "valor_usd": 199.8, "taxas_usd": 0.2, "motivo": "x"}],
     {"bitcoin": {"qtd": 2.0}}, {"bitcoin": {"qtd": NAN}}),
])
def test_shadow_corruption_is_a_named_divergence(decisoes, antes, depois):
    r = intencoes_sombra.intencoes_do_ciclo(
        modelo="controle", ciclo=1, agora=AGORA, decisoes=decisoes,
        posicoes_antes=antes, posicoes_depois=depois)
    assert r["intencoes"] == [] and len(r["divergencias"]) == 1


# --- intent-first paper executor (flag off): shape before money --------------

def _plano(eventos):
    return intencao_primeiro.PlanoCiclo(
        modelo="controle", ciclo=1, agora=AGORA, decisoes=[],
        eventos=eventos, divergencias=[], cooldowns={}, meta_posicoes={},
        caixa_inicio_usd=10_000.0, posicoes_inicio={})


_OK = {"equivalencia": "ok"}


@pytest.mark.parametrize("eventos,pos", [
    ([("intencao", _i(valor_usd=NAN), _OK)], {}),
    ([("intencao", _i(valor_usd=-400.0), _OK)], {}),   # credited cash
    ([("intencao", _i(valor_usd=True), _OK)], {}),
    ([("intencao", _i(preco_referencia=0.0), _OK)], {}),  # ZeroDivision
    ([("intencao", _i(lado="vender"), _OK)], {}),      # long open "sell"
    # Quantity rounds to 0.0: cash debited into an empty position.
    ([("intencao", _i(preco_referencia=1e9), _OK)], {}),
    ([("intencao", _i(), _OK), ("intencao", _i(), _OK)], {}),  # same id
    ([("funding", {"valor_usd": NAN}, {})], {}),
    ([("funding", {"valor_usd": INF}, {})], {}),
    # Long close over a short credited proceeds for coins never held.
    ([("intencao", _i(lado="vender", reduzir_apenas=True,
                      quantidade_alvo=2.0, valor_usd=200.0), _OK)],
     {"bitcoin": {"qtd": -2.0, "preco_medio": 90.0, "tipo": "short"}}),
    ([("intencao", _i(lado="vender", reduzir_apenas=True,
                      quantidade_alvo=2.0, valor_usd=200.0), _OK)],
     {"bitcoin": {"qtd": NAN, "preco_medio": 90.0}}),
])
def test_paper_plan_corruption_refuses_whole(eventos, pos):
    carteira = Carteira(config=CONFIG)
    carteira.posicoes = pos
    with pytest.raises(intencao_primeiro.PlanoRecusado):
        intencao_primeiro.executar_plano_paper(_plano(eventos), carteira,
                                               CONFIG)
    assert carteira.caixa_usd == 10_000.0      # atomic: nothing landed


# --- pre-trade limits: corrupted sizing fails closed at the source -----------

@pytest.mark.parametrize("params", [
    {"fatia_por_moeda_pct": NAN}, {"fatia_por_moeda_pct": -1},
    {"fatia_por_moeda_pct": True}, {"fatia_por_moeda_pct": "0.04"},
    {"tranche_pct": 0.04},                      # bare KeyError before
    {"tranche_pct": 0.04, "tranches_maximas": NAN},
    {"score_compra": 60, "max_por_moeda_pct": INF},
])
def test_corrupted_sizing_derives_no_limits(params):
    with pytest.raises(ValueError, match="params_invalidos"):
        limites_pre_trade.limites_do_modelo("x", params)


# --- equivalence guard: valid paths unchanged (passes on the base) -----------

def test_valid_execution_ledger_and_limits_value_identical():
    r = executar(_i(), MID)
    assert (r.status, r.preco_executado, r.quantidade, r.taxa_usd,
            r.valor_executado_usd) == (
        "preenchida", 100.03743767658038, 3.998503053358827, 0.4, 400.0)
    # Stressed declared parameters and real symbol filters still fill.
    r = executar(_i(), MID, FiltrosSimbolo(tick_size=0.01, step_size=0.00001,
                                           quantidade_minima=0.0001),
                 ParametrosExecucao(coeficiente_impacto=2.5,
                                    fator_deriva_adversa=5.0))
    assert r.status in ("preenchida", "parcial") and r.quantidade > 0
    r = executar(_i(preco_limite=101.0, taxa_maker_pct=0.0005), MID)
    assert r.status == "preenchida" and r.taxa_usd == 0.2

    carteira, executor = Carteira(config=CONFIG), ExecutorSombra(config=CONFIG)
    e = coorte_livro.submeter_e_lancar(carteira, CONFIG, _i(), MID, executor,
                                       fonte_spread="livro_real")
    assert (e["tipo"], carteira.caixa_usd,
            carteira.posicoes["bitcoin"]["qtd"]) == ("fill", 9_600.0, 3.994505)
    qtd = carteira.posicoes["bitcoin"]["qtd"]
    e = coorte_livro.submeter_e_lancar(
        carteira, CONFIG,
        _i(id_cliente="c2", lado="vender", reduzir_apenas=True,
           quantidade_alvo=qtd, valor_usd=round(qtd * 100, 2)),
        MID, executor, fonte_spread="livro_real")
    assert e["tipo"] == "fill" and e["zerou_posicao"] is True
    assert math.isfinite(carteira.caixa_usd) and not carteira.posicoes

    todos = limites_pre_trade.limites_de_todos()
    assert todos["controle"].teto_por_moeda_usd > 0
    assert all(math.isfinite(l.teto_por_moeda_usd) for l in todos.values())

    # Valid shadow reconstruction + paper plan, exact cents.
    r = intencoes_sombra.intencoes_do_ciclo(
        modelo="controle", ciclo=7, agora=AGORA,
        decisoes=[{"acao": "compra", "moeda": "bitcoin", "preco": 100.0,
                   "valor_usd": 400.0, "taxas_usd": 0.6, "motivo": "m"}],
        posicoes_antes={}, posicoes_depois={"bitcoin": {"qtd": 3.994}})
    assert r["divergencias"] == [] and r["intencoes"][0][1]["equivalencia"] == "ok"
    carteira = Carteira(config=CONFIG)
    intencao_primeiro.executar_plano_paper(
        _plano([("funding", {"valor_usd": -1.25}, {}),
                ("intencao", r["intencoes"][0][0], r["intencoes"][0][1])]),
        carteira, CONFIG)
    assert carteira.caixa_usd == 9_598.75
    assert carteira.posicoes["bitcoin"]["qtd"] == 3.994
