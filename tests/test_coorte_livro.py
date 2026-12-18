"""Cohort ledger glue: the money traps, idempotence, crash, replay.

Every number is checked against the wallet itself (cash moved,
quantity booked), never against the glue's own arithmetic restated.
Fictitious money, simulated fills, no network.
"""
import json

import pytest

from simulador import coorte_livro
from simulador.config import Config
from simulador.execucao_simulada import CondicoesMercado, ExecutorSombra
from simulador.intencao import IntencaoOrdem
from simulador.portfolio import Carteira

CONFIG = Config()


def _intencao(**kw):
    base = dict(id_cliente="c1-controle-bitcoin", moeda="bitcoin",
                lado="comprar", valor_usd=400.0, preco_referencia=100.0,
                motivo="fixture", modelo="controle", reduzir_apenas=False,
                emitida_em="2026-12-19T00:00:00+00:00",
                valida_ate="2026-12-19T00:10:00+00:00")
    return IntencaoOrdem(**{**base, **kw})


def _lancar(carteira, intencao, mercado):
    return coorte_livro.submeter_e_lancar(
        carteira, CONFIG, intencao, mercado, ExecutorSombra(config=CONFIG),
        fonte_spread="livro_real")


def test_close_never_sells_above_the_target():
    carteira = Carteira(config=CONFIG)
    carteira.caixa_usd = 9600.0
    carteira.posicoes = {"bitcoin": {"qtd": 4.0, "preco_medio": 100.0}}
    fill = _lancar(carteira, _intencao(
        lado="vender", reduzir_apenas=True, quantidade_alvo=4.0),
        CondicoesMercado(preco_medio=100.0, spread_pct=0.01))
    assert fill["tipo"] == "fill" and fill["quantidade"] == 4.0
    assert fill["preco_executado"] < 100.0          # spread was paid
    assert carteira.posicoes == {} and fill["zerou_posicao"]
    # Cash is exactly the recorded flow, to the cent.
    assert carteira.caixa_usd == round(9600.0 + fill["fluxo_caixa_usd"], 2)
    assert fill["fluxo_caixa_usd"] == round(
        fill["valor_executado_usd"] - fill["taxa_usd"], 2)
    assert fill["simulado"] is True


def test_close_with_mid_above_reference_leaves_no_dust():
    # The trap the design's first draft missed: at the reference
    # notional this stop would sell ~99.8% and strand a sub-minimum
    # remainder. A quantity order fills the target whole.
    carteira = Carteira(config=CONFIG)
    carteira.caixa_usd = 9600.0
    carteira.posicoes = {"bitcoin": {"qtd": 4.0, "preco_medio": 125.0}}
    fill = _lancar(carteira, _intencao(
        lado="vender", reduzir_apenas=True, quantidade_alvo=4.0),
        CondicoesMercado(preco_medio=100.2, spread_pct=0.0002))
    assert fill["quantidade"] == 4.0 and carteira.posicoes == {}


def test_opening_never_debits_above_the_committed_dollars():
    for preco in (0.07, 1.0, 100.0, 45398.9, 99991.0):
        for valor in (40.0, 375.0, 400.0, 800.0, 1200.0, 7999.99):
            carteira = Carteira(config=CONFIG)
            fill = _lancar(carteira, _intencao(
                valor_usd=valor, preco_referencia=preco),
                CondicoesMercado(preco_medio=preco * 1.001,
                                 spread_pct=0.0017))
            assert fill["tipo"] == "fill", (preco, valor, fill)
            assert -fill["fluxo_caixa_usd"] <= valor
            assert carteira.caixa_usd == round(
                10_000.0 + fill["fluxo_caixa_usd"], 2)
            assert carteira.posicoes["bitcoin"]["qtd"] == fill["quantidade"]
            # Fee on top, not the live all-in rate: no double slippage.
            assert fill["taxa_usd"] == round(
                fill["quantidade"] * fill["preco_executado"]
                * CONFIG.taxa_spot_pct, 2)


def test_venue_refusal_and_bad_shapes_book_nothing():
    carteira = Carteira(config=CONFIG)
    poeira = _lancar(carteira, _intencao(valor_usd=5.0),
                     CondicoesMercado(preco_medio=100.0))
    assert poeira["tipo"] == "recusa" and poeira["etapa"] == "venue"
    short = _lancar(carteira, _intencao(lado="vender", tipo="short"),
                    CondicoesMercado(preco_medio=100.0))
    assert short["tipo"] == "recusa" and short["etapa"] == "coorte"
    carteira.posicoes = {"bitcoin": {"qtd": 1.0, "preco_medio": 100.0}}
    demais = _lancar(carteira, _intencao(
        lado="vender", reduzir_apenas=True, quantidade_alvo=2.0,
        valor_usd=200.0), CondicoesMercado(preco_medio=100.0))
    assert demais["tipo"] == "recusa"
    assert carteira.caixa_usd == 10_000.0
    assert carteira.posicoes["bitcoin"]["qtd"] == 1.0


def test_strategy_state_only_from_what_filled():
    class Plano:
        meta_posicoes = {"bitcoin": {"tranches": 2},
                         "ethereum": {"maior_fechamento": 120.0},
                         "solana": {"tranches": 1}}
        cooldowns = {"cardano": 7, "tron": 7}
    carteira = Carteira(config=CONFIG)
    carteira.posicoes = {
        "bitcoin": {"qtd": 1.0, "preco_medio": 100.0, "tranches": 1},
        "ethereum": {"qtd": 1.0, "preco_medio": 100.0,
                     "maior_fechamento": 110.0}}
    coorte_livro.aplicar_estado_estrategia(
        carteira, Plano(), preenchidas={"cardano"},
        recusadas={"bitcoin", "tron"}, cooldowns_antes={})
    # Refused tranche does not count as done; no-intent peak updates;
    # meta for a position that never opened is dropped.
    assert carteira.posicoes["bitcoin"]["tranches"] == 1
    assert carteira.posicoes["ethereum"]["maior_fechamento"] == 120.0
    assert "solana" not in carteira.posicoes
    # Cooldown only from the sale that filled.
    assert carteira.cooldowns == {"cardano": 7}


def _linha(chave="2026-12-19T00:00:00+00:00", ciclo=1, eventos=(),
           caixa=10_000.0, posicoes=None):
    return {"chave": chave, "ciclo": ciclo, "tese": "controle",
            "versao": "controle-v2", "eventos": list(eventos),
            "carteira_depois": {"caixa_usd": caixa,
                                "posicoes": posicoes or {},
                                "cooldowns": {}},
            "valor_total_usd": caixa, "taxas_acumuladas_usd": 0.0,
            "trades_total": 0}


def test_commit_crash_between_tape_and_cache_and_truncated_tail(tmp_path):
    pasta = tmp_path / "controle"
    coorte_livro.cometer_ciclo(pasta, _linha())
    # Crash after the tape, before/without the cache: the tape rules.
    (pasta / "estado.json").unlink()
    linhas, notas = coorte_livro.ler_cauda_ciclos(pasta / "ciclos.jsonl")
    assert len(linhas) == 1 and notas == []
    # Crash mid-append: the half line is cut, named, cycle redoable.
    with (pasta / "ciclos.jsonl").open("a", encoding="utf-8") as f:
        f.write('{"chave": "2026-12-19T01:00:00+00:00", "ciclo": 2, "ev')
    linhas, notas = coorte_livro.ler_cauda_ciclos(pasta / "ciclos.jsonl")
    assert len(linhas) == 1 and "truncada" in notas[0]
    coorte_livro.cometer_ciclo(
        pasta, _linha("2026-12-19T01:00:00+00:00", ciclo=2))
    linhas, _ = coorte_livro.ler_cauda_ciclos(pasta / "ciclos.jsonl")
    assert [l["ciclo"] for l in linhas] == [1, 2]
    assert json.loads((pasta / "estado.json").read_text())["ciclo"] == 2


def test_corruption_before_the_end_stops_the_thesis_loudly(tmp_path):
    pasta = tmp_path / "controle"
    pasta.mkdir()
    (pasta / "ciclos.jsonl").write_text(
        "lixo\n" + json.dumps(_linha()) + "\n", encoding="utf-8")
    with pytest.raises(coorte_livro.ErroReconciliacao):
        coorte_livro.ler_cauda_ciclos(pasta / "ciclos.jsonl")


def test_reconciliation_refuses_a_cycle_that_does_not_add_up():
    carteira = Carteira(config=CONFIG)
    carteira.caixa_usd = 9999.0       # a dollar from nowhere
    with pytest.raises(coorte_livro.ErroReconciliacao):
        coorte_livro.reconciliar_ciclo(
            caixa_antes=10_000.0, posicoes_antes={}, carteira=carteira,
            eventos=[])


def test_replay_is_the_wallet_to_the_cent():
    carteira = Carteira(config=CONFIG)
    compra = _lancar(carteira, _intencao(),
                     CondicoesMercado(preco_medio=100.1, spread_pct=0.001))
    qtd = carteira.posicoes["bitcoin"]["qtd"]
    venda = _lancar(carteira, _intencao(
        id_cliente="c2-controle-bitcoin", lado="vender",
        reduzir_apenas=True, quantidade_alvo=round(qtd / 2, 6),
        valor_usd=200.0, preco_referencia=110.0),
        CondicoesMercado(preco_medio=110.0, spread_pct=0.001))
    linhas = [_linha(eventos=[compra]),
              _linha("2026-12-19T01:00:00+00:00", ciclo=2, eventos=[venda],
                     caixa=carteira.caixa_usd,
                     posicoes=carteira.posicoes)]
    resultado = coorte_livro.replay(linhas, 10_000.0)
    assert resultado["ok"] and resultado["caixa_usd"] == carteira.caixa_usd
    linhas[-1]["carteira_depois"]["caixa_usd"] += 0.01
    assert not coorte_livro.replay(linhas, 10_000.0)["ok"]
