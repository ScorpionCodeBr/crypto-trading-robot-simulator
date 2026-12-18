"""Integration seams, second pass (2026-12-18): where the areas hunted
in the first pass meet. Every defect below was reproduced on the base
first, and each one is a neighbour failure, not a local one:

- the panel refuses a boolean cash, but the live cycle traded it as a
  US$ 1 wallet and rewrote it as valid, erasing the corruption (a good
  backup beside it was never used); a null cash beside open positions
  silently rebirthed a US$ 10,000 wallet;
- a corrupt cooldown fails closed in the strategy, then crashed the
  state save mid-journal -- history appended, journal left, every
  retry dead the same way;
- a type-corrupt crash journal appended its history rows before the
  crash, or committed ``ciclos: "11"`` for the next cycle to trip on;
- the settled-funding collector caps a rate at 2.5%/8h, but the money
  consumer never re-asked: a corrupt ledger row at 500%/8h corrected
  US$ 4,000 into cash, NaN/infinity poisoned it, and one torn history
  row crashed every correction forever;
- a corrupt ledger killed the whole cycle before any wallet, despite
  the collector's own "a failing source never fails the cycle";
- the RSI time stop trusted a corrupt entry cycle the other tournament
  guards already refused;
- a NaN fee in the history crashed the journal unnamed, text was
  silently read as zero and a negative fee wrote negative accumulated
  fees;
- one corrupt sleeve killed every later sleeve, the cohort and the
  self-assessment, and the workflow's save step (no ``if:``) then
  skipped the whole hour -- the cohort isolates a thesis, the live
  sample did not isolate a wallet.

Synthetic fixtures and tmp trees only; fictitious money.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from simulador.agente import rodar_ciclo
from simulador.ciclo_idempotente import recuperar_ciclo_pendente
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.estado_atomico import EstadoIlegivel
from simulador.funding_liquidado import (calcular_correcoes,
                                         coletar_liquidado, dias_completos)
from simulador.main import _rodar_uma_tese
from simulador.portfolio import Carteira

T = "2026-12-18T15:54:00+00:00"
SERIES = [SeriePrecos("bitcoin", [100.0] * 40),
          SeriePrecos("ethereum", [50.0] * 40)]
BASE = {"caixa_usd": 9000.0, "ciclos": 10, "trades": 0, "posicoes": {},
        "funding_acumulado_usd": 0.0, "cooldowns": {}}


def _run(base, variante="controle", agora=T, series=None, rates=None):
    return _rodar_uma_tese(series or SERIES, Config(), base / "estado.json",
                           base / "historico.csv", base / "evolucao.csv",
                           variante, rates or {}, agora)


def _seed(base, estado):
    base.mkdir(parents=True, exist_ok=True)
    (base / "estado.json").write_text(json.dumps(estado))


# --- persistence -> live cycle: types crossing the boundary -----------

def test_boolean_cash_recovers_the_good_backup_never_a_one_dollar_wallet(tmp_path):
    _seed(tmp_path, {**BASE, "caixa_usd": True})
    (tmp_path / "estado.json.bak1").write_text(json.dumps(BASE))
    r = _run(tmp_path)
    assert r["caixa_usd"] == 9000.0
    assert json.loads((tmp_path / "estado.json").read_text())["ciclos"] == 11


@pytest.mark.parametrize("estado", [
    {**BASE, "caixa_usd": True},
    {**BASE, "caixa_usd": "9000"},
    # Null cash beside an open position: a new US$ 10,000 wallet with
    # the position erased was the base behaviour.
    {**BASE, "caixa_usd": None,
     "posicoes": {"bitcoin": {"qtd": 1.0, "preco_medio": 100.0}}},
    {**BASE, "posicoes": {"bitcoin": {"qtd": True, "preco_medio": 100.0}}},
    {**BASE, "posicoes": {"bitcoin": {"qtd": 1.0, "preco_medio": 0.0}}},
    {**BASE, "posicoes": {"bitcoin": [1, 100]}},
    {**BASE, "ciclos": True},
    {**BASE, "ciclos": "10"},
    {**BASE, "funding_acumulado_usd": "0"},
    {**BASE, "cooldowns": ["bitcoin"]},
])
def test_type_corrupt_state_is_refused_by_name_and_writes_nothing(tmp_path, estado):
    _seed(tmp_path, estado)
    with pytest.raises(EstadoIlegivel):
        _run(tmp_path)
    assert not (tmp_path / "historico.csv").exists()
    assert not (tmp_path / "evolucao.csv").exists()
    assert json.loads((tmp_path / "estado.json").read_text()) == estado


def test_valid_legacy_state_still_cycles(tmp_path):
    # Integer cash, strategy meta inside the position, a zero-quantity
    # ghost the panel names: none of it is the corruption above.
    _seed(tmp_path, {"caixa_usd": 9000, "ciclos": 10,
                     "posicoes": {"bitcoin": {"qtd": 1.0, "preco_medio": 100.0,
                                              "ciclo_entrada": 1},
                                  "ethereum": {"qtd": 0.0, "preco_medio": 50.0}},
                     "funding_acumulado_usd": 0, "cooldowns": {}})
    r = _run(tmp_path)
    assert r["valor_total_usd"] == 9100.0


def test_corrupt_cooldown_stays_fail_closed_through_the_save(tmp_path):
    # The strategy refuses the coin; the save used to crash on
    # ``ciclos - "ontem"`` after the history append, leaving a journal
    # every retry died on. The corrupt entry must survive verbatim --
    # dropping it would re-enter blind next cycle.
    _seed(tmp_path, {**BASE, "cooldowns": {"bitcoin": "ontem"}})
    _run(tmp_path)
    estado = json.loads((tmp_path / "estado.json").read_text())
    assert estado["cooldowns"] == {"bitcoin": "ontem"}
    assert "bitcoin" not in estado["posicoes"]
    assert not (tmp_path / "ciclo_pendente.json").exists()
    _run(tmp_path, agora="2026-12-18T16:55:00+00:00")   # and again
    assert json.loads((tmp_path / "estado.json").read_text())["ciclos"] == 12


# --- crash journal -> history/state/next cycle ------------------------

def _journal():
    return {"versao": 1, "quando": T, "ciclo": 11,
            "decisoes": [{"quando": T, "moeda": "bitcoin", "acao": "compra",
                          "preco": 100.0, "score": 80.0, "motivo": "x",
                          "taxas_usd": 1.0, "valor_usd": 1000.0,
                          "fonte_preco": "binance"}],
            "carteira": {"caixa_usd": 9000.0,
                         "posicoes": {"bitcoin": {"qtd": 1.0,
                                                  "preco_medio": 100.0}},
                         "funding_acumulado_usd": 0.0, "cooldowns": {}},
            "trades_total": 1, "taxas_acumuladas": 1.0,
            "precos": {"bitcoin": 100.0}, "capital_inicial": 10000.0}


@pytest.mark.parametrize("mutacao", [
    lambda j: j["carteira"].__setitem__("caixa_usd", "9000"),
    lambda j: j["carteira"].__setitem__("caixa_usd", True),
    lambda j: j.__setitem__("precos", {"bitcoin": "100"}),
    lambda j: j.__setitem__("decisoes", ["compra bitcoin"]),
    lambda j: j["decisoes"][0].__setitem__("taxas_usd", True),
    lambda j: j.__setitem__("ciclo", "11"),
    lambda j: j.__setitem__("taxas_acumuladas", -1.0),
    lambda j: j.__setitem__("quando", "ontem"),
])
def test_type_corrupt_journal_touches_no_file(tmp_path, mutacao):
    j = _journal()
    mutacao(j)
    (tmp_path / "ciclo_pendente.json").write_text(json.dumps(j))
    with pytest.raises(RuntimeError, match="journal"):
        recuperar_ciclo_pendente(tmp_path / "estado.json",
                                 tmp_path / "historico.csv",
                                 tmp_path / "evolucao.csv", Config())
    assert not (tmp_path / "historico.csv").exists()
    assert not (tmp_path / "estado.json").exists()
    assert (tmp_path / "ciclo_pendente.json").exists()  # evidence kept


def test_valid_journal_still_recovers_exactly_once(tmp_path):
    (tmp_path / "ciclo_pendente.json").write_text(json.dumps(_journal()))
    r = recuperar_ciclo_pendente(tmp_path / "estado.json",
                                 tmp_path / "historico.csv",
                                 tmp_path / "evolucao.csv", Config())
    assert r["ciclo"] == 11
    estado = json.loads((tmp_path / "estado.json").read_text())
    assert estado["caixa_usd"] == 9000.0 and estado["ciclos"] == 11


# --- settled-funding ledger -> cash -----------------------------------

_LINHA = {"preco": "100.0", "score": "0.0", "taxas_usd": "0.0",
          "valor_usd": "0.0"}


def _historico_funding():
    return [{**_LINHA, "quando": "2026-12-10T07:00:00+00:00",
             "moeda": "bitcoin", "acao": "funding",
             "motivo": "Funding not calculated this cycle"},
            {**_LINHA, "quando": "2026-12-16T21:00:00+00:00",
             "moeda": "bitcoin", "acao": "funding",
             "motivo": "short funding received; source: okx (proxy)"}]


def _liquidado(taxa="0.0001", quando="2026-12-10T08:00:00+00:00"):
    return [{"liquidacao_em": quando, "moeda": "bitcoin", "simbolo": "BTC",
             "taxa_8h": taxa, "intervalo_horas": "8", "fonte": "okx",
             "tipo": "proxy", "coletado_em": "x", "coleta": "ciclo"}]


_POS = {"bitcoin": {"qtd": -8.0, "preco_medio": 100.0}}
_AGORA = "2026-12-17T15:00:00+00:00"


@pytest.mark.parametrize("taxa", ["5.0", "-5.0", "nan", "inf", "abc", ""])
def test_rate_the_collector_refuses_never_reaches_cash(taxa):
    # 500%/8h corrected US$ 4,000 on an US$ 800 short on the base; the
    # collector's own declared cap is 2.5%/8h.
    d, r = calcular_correcoes(_historico_funding(), _POS, _liquidado(taxa),
                              _AGORA)
    assert d == [] and r["corrompidas"] == 1


def test_torn_history_row_and_corrupt_ledger_row_spare_the_valid_correction():
    historico = _historico_funding() + [
        {**_LINHA, "quando": "2026-12-11T0", "moeda": "bitcoin",
         "acao": "parado", "motivo": "torn append"}]
    ledger = _liquidado() + _liquidado(quando="ontem") + [{"fonte": "okx"}]
    d, r = calcular_correcoes(historico, _POS, ledger, _AGORA)
    assert [x["valor_usd"] for x in d] == [0.08]   # the valid one, exact
    assert r["corrompidas"] >= 3


def test_infinite_recorded_price_is_no_correction_basis():
    historico = [{**x, "preco": "inf"} if i == 0 else x
                 for i, x in enumerate(_historico_funding())]
    d, _r = calcular_correcoes(historico, _POS, _liquidado(), _AGORA)
    assert d == []


def test_corrupt_ledger_never_fails_the_collection(tmp_path):
    def offline(url, **k):
        raise OSError("offline")
    for conteudo in ("lixo,outro\n1,2\n", None):
        caminho = tmp_path / "funding_liquidado.csv"
        caminho.write_bytes(b"\xff\xfe\x00lixo") if conteudo is None \
            else caminho.write_text(conteudo)
        r = coletar_liquidado(caminho, datetime(2026, 12, 18,
                                                tzinfo=timezone.utc),
                              get=offline)
        assert r["erros"]           # named, never raised into the cycle


def test_corrupt_settlement_row_covers_no_day_and_crashes_no_judge():
    linhas = _liquidado(quando="ontem") + [{"fonte": "okx"}]
    assert dias_completos(linhas, "okx")["dias_completos_total"] == 0


# --- strategy meta and history money ----------------------------------

@pytest.mark.parametrize("entrada", [True, "1", None, 1.5, -10 ** 6])
def test_corrupt_entry_cycle_never_time_stops_a_position(entrada):
    c = Carteira(Config())
    c.caixa_usd = 9000.0
    c.posicoes = {"bitcoin": {"qtd": 1.0, "preco_medio": 100.0,
                              "ciclo_entrada": entrada}}
    d = rodar_ciclo([SeriePrecos("bitcoin", [100.0] * 40, fonte="sintetico")],
                    c, Config(), agora=T, variante="rsi_reversao", ciclo=400)
    assert "bitcoin" in c.posicoes
    assert not any("time stop" in x["motivo"] for x in d)


def test_valid_entry_cycle_still_time_stops():
    c = Carteira(Config())
    c.caixa_usd = 9000.0
    c.posicoes = {"bitcoin": {"qtd": 1.0, "preco_medio": 100.0,
                              "ciclo_entrada": 1}}
    d = rodar_ciclo([SeriePrecos("bitcoin", [100.0] * 40, fonte="sintetico")],
                    c, Config(), agora=T, variante="rsi_reversao", ciclo=400)
    assert any("time stop" in x["motivo"] for x in d)


@pytest.mark.parametrize("taxa", ["nan", "inf", "abc", "-50"])
def test_corrupt_history_fee_refuses_the_wallet_by_name(tmp_path, taxa):
    _seed(tmp_path, BASE)
    (tmp_path / "historico.csv").write_text(
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd,fonte_preco\n"
        f"2026-12-17T00:00:00+00:00,bitcoin,compra,100,80,x,{taxa},1000,binance\n")
    antes = (tmp_path / "historico.csv").read_bytes()
    with pytest.raises(RuntimeError, match="fee"):
        _run(tmp_path)
    assert (tmp_path / "historico.csv").read_bytes() == antes
    assert not (tmp_path / "evolucao.csv").exists()


# --- one wallet, not the whole hour -----------------------------------

def test_one_corrupt_sleeve_loses_only_itself_and_the_run_stays_red(tmp_path, capsys):
    from test_coorte_equivalencia import _rodar_ciclo
    raiz = tmp_path / "x"
    # The first sleeve in order, type-corrupt with no backup.
    _seed(raiz / "state/sleeves/take_profit", {**BASE, "caixa_usd": True})
    with pytest.raises(SystemExit, match="take_profit"):
        _rodar_ciclo(raiz, coorte=True)
    saida = capsys.readouterr().out
    assert "ALERT" in saida and "take_profit" in saida
    # Controle, a later sleeve, the cohort and the self-assessment all
    # persisted; only the corrupt wallet lost its cycle.
    assert json.loads((raiz / "state/estado.json").read_text())["ciclos"] == 1
    assert (raiz / "state/sleeves/buy_and_hold/estado.json").exists()
    assert (raiz / "state/coorte_robo/manifesto.json").exists()
    assert (raiz / "state/autoavaliacao.md").exists()
    assert json.loads((raiz / "state/sleeves/take_profit/estado.json")
                      .read_text())["caixa_usd"] is True   # evidence kept


def test_workflow_saves_the_valid_wallets_of_a_red_cycle():
    texto = (Path(__file__).parent.parent / ".github/workflows/agendado.yml"
             ).read_text(encoding="utf-8")
    ciclo = texto.split("Agent cycle")[1]
    salvar = ciclo.split("Save state and history")[1].split("- name:")[0]
    # A red cycle (one wallet refused) must still commit the wallets
    # that persisted; a skipped cycle (red tests) saves nothing.
    assert "steps.ciclo.outcome != 'skipped'" in salvar
    assert "id: ciclo" in ciclo.split("Save state")[0]
