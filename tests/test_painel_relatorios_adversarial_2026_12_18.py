"""Adversarial hunt in the read-only panel/reports and the CLI.

Every case was executed against the base first (2026-12-18, synthetic
copies only, live state never touched):

- Self-assessment (it runs INSIDE the live cycle): a NaN total landed
  under Wins ("Return so far: nan%"), text read as 0.0 ("-100.0%,
  CRITICAL ERROR"), infinity as a preserved reserve, missing files
  (a mistyped path) as "stayed idle, 0.0%, reserve preserved", a
  non-UTF-8 byte raised out of the cycle, an out-of-order evolution
  printed an older US$ 12,000 over a newer US$ 8,000, negative fees
  printed as money, and partitioning sales was quadratic (8,000
  sales ~1.7 s of CPU, four times the 4,000-sale cost).
- Panel: truncated/list/missing estado.json and bad timestamps were
  raw tracebacks or unnamed refusals; out-of-order evolution printed
  the older value, a -1.0h largest gap and a reordered drawdown; a
  text price in the newest row silently aged the closing fee back to
  entry; wallet cash and evolution cash from different moments were
  mixed in one row; history fees were never checked against the
  accumulated figure; blank fees read as zero, negative as money; a
  zero-quantity ghost turned the whole closing fee into "n/d"; a
  future last cycle read "ha -26640.0h" and healthy; no measured
  gap read "0h"; a fall below zero read 0.00% drawdown.
- Financial report/CLI: out-of-order evolution printed +20% over a
  newer -20%; the record's own percentage was never checked against
  its own money; the terminal summary was recomputed without the
  wallet, so a legacy open short lost its provisional-P&L mark there
  while the HTML carried it, missing files printed a calm
  US$ 10,000 / 0.0%, and corrupt money was a traceback. Mistyped
  --ate/--variante were tracebacks; `score --version` was an error.

Read-only over the live sample: no decision, fee, state, cohort or
P1 behaviour changes; a valid record prints what it always printed.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

from simulador.autoavaliacao import gerar_autoavaliacao
from simulador.painel import coletar_painel, formatar, resumir_modelo
from simulador.relatorio_financeiro import resumir_financeiro

SRC = Path(__file__).resolve().parent.parent / "src"
H = "quando,moeda,acao,preco,valor_usd,taxas_usd,motivo\n"
E = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
     "taxas_acumuladas_usd\n")
T0 = "2026-12-18T00:00:00+00:00"
T1 = "2026-12-18T01:00:00+00:00"
T2 = "2026-12-18T02:00:00+00:00"


def _auto(tmp_path, historico, evolucao, estado=None):
    (tmp_path / "historico.csv").write_text(H + historico, encoding="utf-8")
    (tmp_path / "evolucao.csv").write_text(E + evolucao, encoding="utf-8")
    if estado is not None:
        (tmp_path / "estado.json").write_text(json.dumps(estado))
    return gerar_autoavaliacao(tmp_path / "historico.csv",
                               tmp_path / "evolucao.csv",
                               tmp_path / "out.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("valor", ["nan", "inf", "-inf", "quebrado", ""])
def test_autoavaliacao_valor_absurdo_nunca_vira_numero(tmp_path, valor):
    texto = _auto(tmp_path, f"{T0},bitcoin,compra,100,1000,1.5,x\n",
                  f"{T0},9000,{valor},,bitcoin,1.5\n")
    assert "Total value: not verified" in texto
    assert "Return NOT verified" in texto
    assert "nan%" not in texto and "inf%" not in texto
    assert "-100.0%" not in texto and "Return so far" not in texto


def test_autoavaliacao_taxa_absurda_e_caixa_absurda_nomeadas(tmp_path):
    texto = _auto(tmp_path, f"{T0},bitcoin,compra,100,1000,-500,x\n",
                  f"{T0},xyz,10500,5,bitcoin,0\n")
    assert "Accumulated fees (fictitious): not verified" in texto
    assert "US$ -500.00" not in texto
    assert "Cash in USDC: not verified" in texto
    assert "reserve NOT verified" in texto
    assert "CRITICAL ERROR" not in texto


def test_autoavaliacao_sem_evolucao_nao_inventa_zero_por_cento(tmp_path):
    texto = _auto(tmp_path, f"{T0},bitcoin,compra,100,9000,13.5,x\n", "")
    assert "the evolution file has no rows" in texto
    assert "Return NOT verified" in texto
    assert "Return so far: 0.0%" not in texto
    assert "reserve preserved" not in texto


def test_autoavaliacao_fora_de_ordem_e_ilegivel_nao_quebra_ciclo(tmp_path):
    texto = _auto(tmp_path, f"{T2},bitcoin,parado,100,0,0,x\n",
                  f"{T2},9000,8000,-20,,0\n{T1},9000,12000,20,,0\n")
    assert "out of order" in texto and "US$ 12,000.00" not in texto
    # A non-UTF-8 byte used to raise UnicodeDecodeError out of the
    # live cycle; it degrades to a named problem now.
    (tmp_path / "historico.csv").write_bytes(
        "quando,acao,motivo\n2026,compra,ação\n".encode("latin-1"))
    texto = gerar_autoavaliacao(
        tmp_path / "historico.csv", tmp_path / "evolucao.csv",
        tmp_path / "out.md").read_text(encoding="utf-8")
    assert "could not be read as UTF-8 CSV" in texto


def test_autoavaliacao_linha_sem_instante_nao_e_concordancia(tmp_path):
    texto = _auto(tmp_path, "", ",9000,5000,-50,,0\n")
    assert "1 evolution row(s) with no timestamp" in texto
    assert "history and evolution agree" not in texto
    assert "Return NOT verified" in texto


def test_autoavaliacao_vendas_lineares_e_particao_exata(tmp_path):
    # 8,000 sales cost ~1.7 s of CPU on the base (quadratic dict
    # membership), inside the live cycle; linear now, same counts.
    historico = "".join(
        f"{T0},c{i},venda,1,1,0,{'take-profit' if i % 2 else 'stop'} {i}\n"
        for i in range(8000))
    inicio = time.process_time()
    texto = _auto(tmp_path, historico, f"{T0},9000,9000,-10,,0\n")
    assert time.process_time() - inicio < 0.8
    assert "4000 sell(s) by take-profit" in texto
    assert "4000 sell(s) — each is a thesis that broke" in texto


def _modelo(pasta, estado, historico="", evolucao=""):
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "estado.json").write_text(
        estado if isinstance(estado, str) else json.dumps(estado))
    (pasta / "historico.csv").write_text(H + historico, encoding="utf-8")
    (pasta / "evolucao.csv").write_text(E + evolucao, encoding="utf-8")
    return pasta


BASE = {"caixa_usd": 9000, "posicoes": {}, "trades": 1, "ciclos": 2}


@pytest.mark.parametrize("estado,trecho", [
    ('{"caixa_usd": 9000, "pos', "não pôde ser lido como JSON"),
    ("[1, 2]", "não é um registro de carteira"),
])
def test_painel_estado_corrompido_recusado_por_nome(tmp_path, estado, trecho):
    with pytest.raises(ValueError, match="modelo_x"):
        resumir_modelo("modelo_x", _modelo(tmp_path, estado))
    with pytest.raises(ValueError) as e:
        resumir_modelo("modelo_x", _modelo(tmp_path, estado))
    assert trecho in str(e.value)


def test_painel_pasta_errada_e_instante_ilegivel_nomeados(tmp_path):
    with pytest.raises(ValueError, match="pasta de estado errada"):
        coletar_painel(tmp_path / "vazio")
    with pytest.raises(ValueError, match="instante ilegível"):
        resumir_modelo("m", _modelo(tmp_path / "a", BASE,
                                    evolucao="ontem,9000,10000,0,,0\n"))
    with pytest.raises(ValueError, match="sem instante"):
        resumir_modelo("m", _modelo(tmp_path / "b", BASE,
                                    evolucao=",9000,10000,0,,0\n"))


@pytest.mark.parametrize("evolucao", [
    f"{T2},9000,8000,-20,,0\n{T1},9000,12000,20,,0\n",   # out of order
    f"{T0},9000,10000,0,,0\n{T0},9000,5000,-50,,0\n",    # duplicated
])
def test_painel_evolucao_reordenada_recusada(tmp_path, evolucao):
    with pytest.raises(ValueError, match="não cresce estritamente"):
        resumir_modelo("m", _modelo(tmp_path, BASE, evolucao=evolucao))


def test_painel_preco_texto_recusado_e_instante_manda_na_ordem(tmp_path):
    estado = {"caixa_usd": 9000, "trades": 1, "ciclos": 2,
              "posicoes": {"bitcoin": {"qtd": 10, "preco_medio": 100}}}
    with pytest.raises(ValueError, match="preço de fechamento de bitcoin"):
        resumir_modelo("m", _modelo(
            tmp_path / "a", estado,
            f"{T0},bitcoin,compra,100,1000,1.5,x\n"
            f"{T1},bitcoin,parado,QUEBRADO,0,0,x\n",
            f"{T1},9000,10000,0,bitcoin,1.5\n"))
    # Newest instant wins over file order: 200 at T1, not 100 below it.
    r = resumir_modelo("m", _modelo(
        tmp_path / "b", estado,
        f"{T1},bitcoin,parado,200,0,0,x\n{T0},bitcoin,compra,100,1000,1.5,x\n",
        f"{T1},9000,11000,10,bitcoin,1.5\n"))
    assert r["precos_fechamento"]["bitcoin"]["preco"] == 200.0


def test_painel_momentos_misturados_e_taxas_nomeados(tmp_path):
    r = resumir_modelo("m", _modelo(
        tmp_path, {"caixa_usd": 100, "posicoes": {}, "trades": 5,
                   "ciclos": 99},
        f"{T0},bitcoin,compra,100,1000,999,x\n",
        f"{T0},9000,10000,0,,1.5\n"))
    assert any("não são do mesmo instante" in a for a in r["avisos"])
    assert any("taxas não reconciliam" in a and "999.00" in a
               for a in r["avisos"])


@pytest.mark.parametrize("taxas", ["-500", "", "muito", "nan"])
def test_painel_taxas_absurdas_recusadas(tmp_path, taxas):
    with pytest.raises(ValueError, match="taxas"):
        resumir_modelo("m", _modelo(tmp_path, BASE,
                                    evolucao=f"{T0},9000,10000,0,,{taxas}\n"))


def test_painel_fantasma_zero_e_drawdown_abaixo_de_zero(tmp_path):
    r = resumir_modelo("m", _modelo(
        tmp_path / "a",
        {"caixa_usd": 9000, "trades": 1, "ciclos": 1,
         "posicoes": {"fantasma": {"qtd": 0, "tipo": "short"}}},
        evolucao=f"{T0},9000,9000,-10,,0\n"))
    assert r["posicoes"] == 0 and r["shorts_abertos"] == 0
    assert r["taxa_fechamento_usd"] == 0.0
    assert any("quantidade zero" in a for a in r["avisos"])
    r = resumir_modelo("m", _modelo(
        tmp_path / "b", {"caixa_usd": -200, "posicoes": {}, "trades": 1,
                         "ciclos": 2},
        evolucao=f"{T0},-100,-100,-101,,0\n{T1},-200,-200,-102,,0\n"))
    assert r["drawdown_max_pct"] is None


def test_painel_ciclo_futuro_lacuna_nao_medida_e_fuso(tmp_path):
    estado = _modelo(tmp_path / "s", BASE,
                     evolucao="2030-01-01T00:00:00+00:00,9000,10000,0,,0\n")
    p = coletar_painel(estado, agora=datetime(2026, 12, 18,
                                              tzinfo=timezone.utc))
    assert p["saude"]["ciclo_no_futuro"] and not p["saude"]["ciclo_atrasado"]
    assert p["saude"]["maior_lacuna_horas"] is None
    assert "NO FUTURO" in formatar(p) and "sem lacuna medida" in formatar(p)
    # 15:00+03:00 is 12:00 UTC: text order would call it the last cycle.
    estado = _modelo(tmp_path / "f", BASE,
                     evolucao=f"{T0},9000,10000,0,,0\n"
                              "2026-12-18T13:00:00+00:00,9000,10000,0,,0\n")
    _modelo(estado / "sleeves" / "outra", BASE,
            evolucao="2026-12-18T15:00:00+03:00,9000,10000,0,,0\n")
    p = coletar_painel(estado, agora=datetime(2026, 12, 18, 14,
                                              tzinfo=timezone.utc))
    assert p["saude"]["ultimo_ciclo"] == "2026-12-18T13:00:00+00:00"


def test_financeiro_ordem_recusada_e_percentual_reconciliado():
    with pytest.raises(ValueError, match="out of order"):
        resumir_financeiro([], [
            {"quando": T2, "valor_total_usd": "8000", "retorno_pct": "-20"},
            {"quando": T1, "valor_total_usd": "12000", "retorno_pct": "20"}])
    r = resumir_financeiro([], [
        {"quando": T0, "caixa_usd": "9000", "valor_total_usd": "8000",
         "retorno_pct": "20.0", "taxas_acumuladas_usd": "0"}])
    assert r["retorno_pct"] == -20.0          # computed from the money
    assert "does not reconcile" in r["linha_retorno_registrado"]
    limpo = resumir_financeiro([], [
        {"quando": T0, "caixa_usd": "9000", "valor_total_usd": "9998.6",
         "retorno_pct": "-0.01", "taxas_acumuladas_usd": "0"}])
    assert limpo["linha_retorno_registrado"] == ""


def _cli(*args, cwd=None):
    env = {**os.environ, "PYTHONPATH": str(SRC)}
    return subprocess.run([sys.executable, "-m", "simulador.main", *args],
                          capture_output=True, text=True, env=env,
                          timeout=120, cwd=cwd)


def test_cli_financeiro_terminal_conta_a_mesma_historia(tmp_path):
    # Legacy open short, no opening row: the HTML always carried the
    # provisional mark, the terminal did not.
    _modelo(tmp_path,
            {"caixa_usd": 10800, "ciclos": 1,
             "posicoes": {"bitcoin": {"qtd": -8, "preco_medio": 100}}},
            f"{T0},bitcoin,parado,100,0,0,x\n",
            f"{T0},10800,9900,-1,bitcoin,0\n")
    r = _cli("relatorio-financeiro",
             "--historico", str(tmp_path / "historico.csv"),
             "--evolucao", str(tmp_path / "evolucao.csv"),
             "--saida", str(tmp_path / "f.html"))
    assert r.returncode == 0, r.stderr
    assert "provisional" in r.stdout and "owed to buy back" in r.stdout
    r = _cli("relatorio-financeiro", "--historico", str(tmp_path / "nao.csv"),
             "--evolucao", str(tmp_path / "nem.csv"),
             "--saida", str(tmp_path / "f2.html"))
    assert "No history file was found" in r.stdout
    (tmp_path / "bad.csv").write_text(
        E + f"{T0},1,nan,,,0\n", encoding="utf-8")
    r = _cli("relatorio-financeiro",
             "--historico", str(tmp_path / "historico.csv"),
             "--evolucao", str(tmp_path / "bad.csv"),
             "--saida", str(tmp_path / "f3.html"))
    assert r.returncode != 0 and "Traceback" not in r.stderr
    assert "Financial report refused" in r.stderr


def test_cli_erros_de_digitacao_nomeados_sem_traceback(tmp_path):
    for args, trecho in (
            (("backtest", "--ate", "lixo"), "YYYY-MM-DD"),
            (("backtest", "--demo", "--coins", "bitcoin", "--days", "90",
              "--variante", "naoexiste"), "unknown variant"),
            (("dex",), "--busca")):
        r = _cli(*args, cwd=tmp_path)
        assert r.returncode != 0, args
        assert "Traceback" not in r.stderr and trecho in r.stderr, args
    r = _cli("score", "--version", cwd=tmp_path)
    assert r.returncode == 0 and "crypto-trading-robot-simulator" in r.stdout
    assert list(tmp_path.rglob("*")) == []    # demo/refusals write nothing
