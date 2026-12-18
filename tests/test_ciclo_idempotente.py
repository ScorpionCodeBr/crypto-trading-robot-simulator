"""Cycle idempotency guard + crash journal (2026-12-18, queue item 1).

Synthetic, labelled, no network. The defects were reproduced first on
this same setup: a cycle repeated five minutes later charged a full
hour of funding again (US$ 0.10 -> US$ 0.20) and advanced DCA's
clock; a crash after the history append made 2 buys into 4 rows.
"""
import csv
import json

import pytest

import simulador.agente as agente
from simulador.ciclo_idempotente import (aplicar_journal, caminho_journal,
                                         ciclo_duplicado, ultimo_ciclo_em)
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.main import _rodar_uma_tese
from simulador.portfolio import Carteira

# Falling bitcoin keeps a seeded short open; flat ethereum beside it.
SERIES = [SeriePrecos("bitcoin", [129.25 - i * 0.75 for i in range(40)]),
          SeriePrecos("ethereum", [50.0] * 40)]
T0 = "2026-12-18T15:54:00+00:00"


def _run(base, variante, agora, rates=None):
    return _rodar_uma_tese(SERIES, Config(), base / "estado.json",
                           base / "historico.csv", base / "evolucao.csv",
                           variante, rates or {}, agora)


def _rows(path):
    return list(csv.DictReader(path.open())) if path.exists() else []


def _seed_short(base):
    base.mkdir(parents=True, exist_ok=True)
    (base / "estado.json").write_text(json.dumps(
        {"caixa_usd": 11000.0, "ciclos": 10, "trades": 1,
         "posicoes": {"bitcoin": {"qtd": -10.0, "preco_medio": 100.0}},
         "funding_acumulado_usd": 0.0, "cooldowns": {}}))


def test_duplicate_cycle_charges_no_funding_and_writes_nothing(tmp_path):
    _seed_short(tmp_path)
    _run(tmp_path, "controle", T0, {"bitcoin": 0.0008})
    antes = {p.name: p.read_bytes() for p in tmp_path.iterdir()
             if p.suffix in (".json", ".csv")}
    estado = json.loads((tmp_path / "estado.json").read_text())
    assert estado["funding_acumulado_usd"] == 0.1 and estado["ciclos"] == 11
    assert estado["ultimo_ciclo_em"] == T0
    # Five minutes later, and again across the UTC hour boundary --
    # a bucket guard would miss the second one.
    for quando in ("2026-12-18T15:59:00+00:00", "2026-12-18T16:05:00+00:00"):
        r = _run(tmp_path, "controle", quando, {"bitcoin": 0.0008})
        assert r["duplicado_ignorado"] is True
    depois = {p.name: p.read_bytes() for p in tmp_path.iterdir()
              if p.suffix in (".json", ".csv")}
    assert depois == antes  # byte for byte: nothing decided or written
    # The next real cycle (+61 min, the measured live cadence) runs.
    _run(tmp_path, "controle", "2026-12-18T16:55:00+00:00",
         {"bitcoin": 0.0008})
    estado = json.loads((tmp_path / "estado.json").read_text())
    assert estado["ciclos"] == 12 and estado["funding_acumulado_usd"] == 0.2


def test_duplicate_does_not_shift_the_dca_clock(tmp_path):
    _run(tmp_path, "dca", T0)
    _run(tmp_path, "dca", "2026-12-18T15:59:00+00:00")
    assert json.loads((tmp_path / "estado.json").read_text())["ciclos"] == 1


def test_exact_hour_runs_and_54_minutes_does_not(tmp_path):
    _run(tmp_path, "dca", T0)
    assert _run(tmp_path, "dca", "2026-12-18T16:48:00+00:00"
                )["duplicado_ignorado"] is True
    _run(tmp_path, "dca", "2026-12-18T16:54:00+00:00")  # exactly 60 min
    assert json.loads((tmp_path / "estado.json").read_text())["ciclos"] == 2
    assert ciclo_duplicado(T0, None) is False  # a new wallet always runs


def test_legacy_state_without_marker_is_already_protected(tmp_path):
    # State written before the guard existed: the evolution row is
    # the clock, so the first guarded cycle cannot duplicate it.
    _seed_short(tmp_path)
    (tmp_path / "evolucao.csv").write_text(
        "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
        "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n"
        f"{T0},11000.0,10000.0,0.0,bitcoin,1,0.0,0.0\n")
    r = _run(tmp_path, "controle", "2026-12-18T16:05:00+00:00",
             {"bitcoin": 0.0008})
    assert r["duplicado_ignorado"] is True
    assert json.loads((tmp_path / "estado.json").read_text())["ciclos"] == 10
    assert ultimo_ciclo_em({}, [], [{"quando": T0}]) is not None


def test_crash_after_history_is_finished_exactly_once(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("simulated crash before the state save")
    monkeypatch.setattr(agente, "salvar_estado", boom)
    with pytest.raises(RuntimeError):
        _run(tmp_path, "dca", T0)
    monkeypatch.undo()
    assert not (tmp_path / "estado.json").exists()
    assert len(_rows(tmp_path / "historico.csv")) == 2
    assert caminho_journal(tmp_path / "estado.json").exists()
    # Rerun five minutes later: the journal is finished, the
    # duplicate is refused, and the buys exist exactly once.
    r = _run(tmp_path, "dca", "2026-12-18T15:59:00+00:00")
    assert r["duplicado_ignorado"] is True
    historico = _rows(tmp_path / "historico.csv")
    assert len([h for h in historico if h["acao"] == "compra"]) == 2
    estado = json.loads((tmp_path / "estado.json").read_text())
    assert estado["ciclos"] == 1 and estado["trades"] == 2
    assert estado["caixa_usd"] == 9920.0
    assert len(_rows(tmp_path / "evolucao.csv")) == 1
    assert not caminho_journal(tmp_path / "estado.json").exists()


def test_crash_recovery_keeps_the_funding_correction_cash(tmp_path):
    # The correction row and its cash travel in the same journal, so
    # the old failure -- row survived, cash lost, never re-applied
    # because corrections are idempotent through the history -- is gone.
    journal = {
        "versao": 1, "quando": T0, "ciclo": 11,
        "decisoes": [{"quando": T0, "moeda": "bitcoin", "acao": "funding",
                      "preco": 100.0, "score": 0.0,
                      "motivo": "settled correction; settlement X;",
                      "taxas_usd": 0.0, "valor_usd": 3.25,
                      "fonte_preco": "sintetico"}],
        "carteira": {"caixa_usd": 11003.25,
                     "posicoes": {"bitcoin": {"qtd": -10.0,
                                              "preco_medio": 100.0}},
                     "funding_acumulado_usd": 3.25, "cooldowns": {}},
        "trades_total": 1, "taxas_acumuladas": 0.0,
        "precos": {"bitcoin": 100.0}, "capital_inicial": 10000.0}
    alvo = caminho_journal(tmp_path / "estado.json")
    alvo.write_text(json.dumps(journal))
    # History already has the row (crash came after the append).
    agente.registrar_historico(tmp_path / "historico.csv",
                               journal["decisoes"][0])
    _run(tmp_path, "controle", "2026-12-18T16:55:00+00:00", {})
    estado = json.loads((tmp_path / "estado.json").read_text())
    assert estado["funding_acumulado_usd"] == 3.25  # cash kept, once
    correcoes = [h for h in _rows(tmp_path / "historico.csv")
                 if "settlement X" in h["motivo"]]
    assert len(correcoes) == 1


def test_corrupt_journal_raises_instead_of_guessing(tmp_path):
    caminho_journal(tmp_path / "estado.json").write_text('{"lixo": 1}')
    with pytest.raises(RuntimeError):
        _run(tmp_path, "dca", T0)


def test_normal_persistence_equals_the_pre_guard_sequence(tmp_path):
    # P1 gate: applying the journal writes exactly what the old code
    # wrote (append history, save state, append evolution), plus the
    # ultimo_ciclo_em marker -- no decision, fee or cash changes.
    decisoes = [
        {"quando": T0, "moeda": "bitcoin", "acao": "compra", "preco": 100.0,
         "score": 70.0, "motivo": "synthetic", "taxas_usd": 0.6,
         "valor_usd": 400.0, "fonte_preco": "sintetico"},
        {"quando": T0, "moeda": "ethereum", "acao": "parado", "preco": 50.0,
         "score": 50.0, "motivo": "synthetic", "taxas_usd": 0.0,
         "valor_usd": 0.0, "fonte_preco": "sintetico"}]
    dados = {"caixa_usd": 9599.4,
             "posicoes": {"bitcoin": {"qtd": 4.0, "preco_medio": 100.0}},
             "funding_acumulado_usd": 0.0, "cooldowns": {}}
    journal = {"versao": 1, "quando": T0, "ciclo": 3, "decisoes": decisoes,
               "carteira": dados, "trades_total": 1, "taxas_acumuladas": 0.6,
               "precos": {"bitcoin": 100.0, "ethereum": 50.0},
               "capital_inicial": 10000.0}
    novo, velho = tmp_path / "novo", tmp_path / "velho"
    novo.mkdir(); velho.mkdir()
    aplicar_journal(journal, novo / "estado.json", novo / "historico.csv",
                    novo / "evolucao.csv", Config())
    carteira = Carteira(Config())
    carteira.caixa_usd = dados["caixa_usd"]
    carteira.posicoes = dict(dados["posicoes"])
    for d in decisoes:
        agente.registrar_historico(velho / "historico.csv", d)
    agente.salvar_estado(velho / "estado.json", carteira, 3, trades_total=1)
    agente.registrar_evolucao(velho / "evolucao.csv", T0, carteira,
                              journal["precos"], 10000.0, 0.6, trades_total=1)
    for nome in ("historico.csv", "evolucao.csv"):
        assert (novo / nome).read_bytes() == (velho / nome).read_bytes()
    e_novo = json.loads((novo / "estado.json").read_text())
    e_velho = json.loads((velho / "estado.json").read_text())
    assert e_novo.pop("ultimo_ciclo_em") == T0
    e_novo.pop("atualizado_em"); e_velho.pop("atualizado_em")
    assert e_novo == e_velho
    # Applying again changes nothing at all.
    antes = {p.name: p.read_bytes() for p in novo.iterdir()
             if p.suffix == ".csv"}
    aplicar_journal(journal, novo / "estado.json", novo / "historico.csv",
                    novo / "evolucao.csv", Config())
    assert {p.name: p.read_bytes() for p in novo.iterdir()
            if p.suffix == ".csv"} == antes
