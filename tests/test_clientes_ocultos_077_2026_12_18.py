"""Hidden clients of 0.7.7 (2026-12-18): the reader CLIs little
exercised in the recent rounds -- financial report, tournament
judgement, gate evidence, shadow book, manual self-assessment.

Three personas, one rule each.  The hurried user pointed a report's
``--saida`` at the record it was reading and the report happily
replaced the history (and the wallet state) with HTML, exit 0.  The
manual-only user mistyped ``--state`` for the gate commands and got a
calm empty sample at exit 0, the exact defect 0.7.5 fixed for the
module CLIs but not for these subcommands; P2 and the funding clock
still buried their verdict under JSON with no machine path, the exact
defect 0.7.6 fixed for P1 alone.  The rigorous technician fed corrupt
evidence and got raw tracebacks from the tournament, the gates and
the shadow book, a tournament that named a corrupt thesis and still
exited 0, a financial terminal that dropped the fees/cycles
divergences its own HTML carried, and a manual self-assessment that
overwrote the existing record from a directory, an empty file or a
wrong header.

Presentation, exit codes and reader guards only: no collector number,
frozen definition, live cycle decision, cohort roster or dated-queue
item is touched.  Paper trading only; no model has proven anything.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
T0 = "2026-12-18T00:00:00+00:00"
T1 = "2026-12-18T01:00:00+00:00"
H = ("quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd,"
     "fonte_preco\n")
E = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
     "taxas_acumuladas_usd\n")


def _cli(*args):
    env = {**os.environ, "PYTHONPATH": str(RAIZ / "src")}
    return subprocess.run([sys.executable, "-m", *args],
                          capture_output=True, text=True, env=env,
                          timeout=120, cwd=RAIZ)


def _carteira(pasta: Path) -> dict:
    pasta.mkdir(parents=True, exist_ok=True)
    arquivos = {
        "historico.csv": H + f"{T0},bitcoin,compra,100,80,x,1.00,400,binance\n",
        "evolucao.csv": E + f"{T0},9600,9999,-0.01,bitcoin,1.00\n",
        "estado.json": ('{"caixa_usd": 9600, "ciclos": 1, "posicoes": '
                        '{"bitcoin": {"qtd": 3.99, "preco_medio": 100}}}'),
    }
    for nome, texto in arquivos.items():
        (pasta / nome).write_text(texto, encoding="utf-8")
    return arquivos


# --- hurried: a report never writes over the record it reads -------

@pytest.mark.parametrize("alvo", ["historico.csv", "evolucao.csv",
                                  "estado.json", "./historico.csv"])
def test_relatorio_financeiro_recusa_saida_sobre_a_entrada(tmp_path, alvo):
    antes = _carteira(tmp_path)
    r = _cli("simulador.main", "relatorio-financeiro",
             "--historico", str(tmp_path / "historico.csv"),
             "--evolucao", str(tmp_path / "evolucao.csv"),
             "--saida", str(tmp_path / alvo))
    assert r.returncode != 0, r.stdout
    assert "Traceback" not in r.stderr
    assert "refused" in r.stderr.lower() or "refuses" in r.stderr.lower()
    for nome, texto in antes.items():      # nothing was changed
        assert (tmp_path / nome).read_text(encoding="utf-8") == texto


def test_saida_hardlink_da_entrada_tambem_e_recusada(tmp_path):
    antes = _carteira(tmp_path)
    os.link(tmp_path / "historico.csv", tmp_path / "copia.html")
    r = _cli("simulador.main", "relatorio-financeiro",
             "--historico", str(tmp_path / "historico.csv"),
             "--evolucao", str(tmp_path / "evolucao.csv"),
             "--saida", str(tmp_path / "copia.html"))
    assert r.returncode != 0, r.stdout
    assert (tmp_path / "historico.csv").read_text(
        encoding="utf-8") == antes["historico.csv"]


def test_autoavaliacao_recusa_saida_sobre_a_entrada(tmp_path):
    antes = _carteira(tmp_path)
    r = _cli("simulador.main", "autoavaliacao",
             "--historico", str(tmp_path / "historico.csv"),
             "--evolucao", str(tmp_path / "evolucao.csv"),
             "--saida", str(tmp_path / "." / "evolucao.csv"))
    assert r.returncode != 0, r.stdout
    assert "Traceback" not in r.stderr
    for nome, texto in antes.items():
        assert (tmp_path / nome).read_text(encoding="utf-8") == texto


# --- manual-only: a wrong --state is not an empty sample ------------

@pytest.mark.parametrize("comando", ["portao-p1", "portao-p2",
                                     "funding-evidencia"])
@pytest.mark.parametrize("alvo", ["nao-existe", "um-arquivo"])
def test_portoes_recusam_state_que_nao_e_pasta(tmp_path, comando, alvo):
    (tmp_path / "um-arquivo").write_text("x", encoding="utf-8")
    r = _cli("simulador.main", comando, "--state", str(tmp_path / alvo))
    assert r.returncode != 0, r.stdout
    assert alvo in r.stderr and "Traceback" not in r.stderr
    assert "0 live days" not in r.stdout   # no calm empty sample


def test_livro_sombra_caminho_errado_versao_e_corrompido(tmp_path):
    r = _cli("simulador.livro_sombra", "--state", str(tmp_path / "nada"))
    assert r.returncode != 0 and "nada" in r.stderr
    r = _cli("simulador.livro_sombra", "--version")
    assert r.returncode == 0 and "crypto-trading-robot-simulator" in r.stdout
    (tmp_path / "livro_sombra.csv").write_bytes(b"quando,moeda\n\xff,x\n")
    r = _cli("simulador.livro_sombra", "--state", str(tmp_path))
    assert r.returncode != 0 and "Traceback" not in r.stderr, r.stderr


# --- verdict first, --json pure (P2 and funding, as P1 in 0.7.6) ----

@pytest.mark.parametrize("comando,inicio,chave", [
    ("portao-p2", "Gate P2", "avaliacao"),
    ("funding-evidencia", "Gate P0.3", "dias_consecutivos"),
])
def test_portao_veredito_primeiro_e_json_puro(tmp_path, comando, inicio,
                                              chave):
    r = _cli("simulador.main", comando, "--state", str(tmp_path))
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith(inicio), r.stdout[:200]
    r = _cli("simulador.main", comando, "--state", str(tmp_path), "--json")
    assert r.returncode == 0, r.stderr
    dados = json.loads(r.stdout)           # stdout is JSON, nothing else
    assert chave in dados


def test_portao_corrompido_recusa_nomeada_sem_traceback(tmp_path):
    (tmp_path / "evolucao.csv").write_text(
        E + f"{T0},9600,nan,0,,0\n", encoding="utf-8")
    r = _cli("simulador.main", "portao-p1", "--state", str(tmp_path))
    assert r.returncode != 0
    assert "Traceback" not in r.stderr and "non-finite" in r.stderr


# --- rigorous: tournament tracebacks and a corrupt exit 0 -----------

def test_torneio_fita_corrompida_recusa_nomeada_sem_traceback(tmp_path):
    for regua, preco in (("buy_and_hold", 100), ("dca", 200)):
        pasta = tmp_path / "sleeves" / regua
        pasta.mkdir(parents=True)
        (pasta / "historico.csv").write_text(
            H + f"{T0},bitcoin,parado,{preco},0,x,0,0,binance\n",
            encoding="utf-8")
    r = _cli("simulador.julgamento_torneio", "--state", str(tmp_path))
    assert r.returncode != 0
    assert "Traceback" not in r.stderr and "price tape conflict" in r.stderr
    (tmp_path / "sleeves" / "dca" / "historico.csv").write_bytes(
        b"quando,moeda\n\xff,x\n")
    r = _cli("simulador.julgamento_torneio", "--state", str(tmp_path))
    assert r.returncode != 0 and "Traceback" not in r.stderr, r.stderr


def test_torneio_indisponivel_nao_sai_zero_e_json_continua_puro(tmp_path):
    pasta = tmp_path / "sleeves" / "rompimento_donchian"
    pasta.mkdir(parents=True)
    (pasta / "historico.csv").write_text(
        H + f"{T0},,parado,0,0,sleeve born: x,0,0,x\n", encoding="utf-8")
    (pasta / "evolucao.csv").write_text(
        E + f"{T0},10000,nan,0,,0\n", encoding="utf-8")
    (pasta / "estado.json").write_text(
        '{"caixa_usd": 10000, "posicoes": {}}', encoding="utf-8")
    r = _cli("simulador.julgamento_torneio", "--state", str(tmp_path))
    assert r.returncode == 1, r.stdout     # corrupt named, never calm 0
    assert "indisponivel" in r.stdout and "rompimento_donchian" in r.stdout
    r = _cli("simulador.julgamento_torneio", "--state", str(tmp_path),
             "--json")
    assert r.returncode == 1
    dados = json.loads(r.stdout)           # warning on stderr, JSON pure
    assert dados["teses"]["rompimento_donchian"]["veredito"] == "indisponivel"
    assert "rompimento_donchian" in r.stderr


def test_torneio_vazio_mas_existente_continua_zero(tmp_path):
    # An existing empty state is an unborn sample, not corruption:
    # the exit-1 rule must not turn a fresh clone red.
    r = _cli("simulador.julgamento_torneio", "--state", str(tmp_path))
    assert r.returncode == 0, r.stderr
    assert "ainda não nasceu" in r.stdout


# --- rigorous: the terminal tells the same story as the HTML --------

def test_terminal_financeiro_nomeia_divergencia_de_taxas_e_ciclos(tmp_path):
    (tmp_path / "historico.csv").write_text(
        H + f"{T0},bitcoin,parado,100,0,x,0,0,binance\n"
        + f"{T1},bitcoin,compra,100,80,x,1.00,400,binance\n",
        encoding="utf-8")
    (tmp_path / "evolucao.csv").write_text(
        E + f"{T1},9600,9999,-0.01,bitcoin,999.00\n", encoding="utf-8")
    r = _cli("simulador.main", "relatorio-financeiro",
             "--historico", str(tmp_path / "historico.csv"),
             "--evolucao", str(tmp_path / "evolucao.csv"),
             "--saida", str(tmp_path / "f.html"))
    assert r.returncode == 0, r.stderr
    assert "Fees do not reconcile" in r.stdout, r.stdout
    assert "no evolution row" in r.stdout, r.stdout


# --- manual self-assessment: no record, no overwrite ----------------

@pytest.mark.parametrize("caso", ["pasta", "vazio", "cabecalho-errado"])
def test_autoavaliacao_manual_recusa_entrada_sem_registro(tmp_path, caso):
    _carteira(tmp_path)
    (tmp_path / "autoavaliacao.md").write_text("ORIGINAL", encoding="utf-8")
    if caso == "pasta":
        historico = tmp_path
    elif caso == "vazio":
        historico = tmp_path / "zero.csv"
        historico.write_text("", encoding="utf-8")
    else:
        historico = tmp_path / "errado.csv"
        historico.write_text("x,y\n1,2\n", encoding="utf-8")
    r = _cli("simulador.main", "autoavaliacao",
             "--historico", str(historico),
             "--evolucao", str(tmp_path / "evolucao.csv"),
             "--saida", str(tmp_path / "autoavaliacao.md"))
    assert r.returncode != 0, r.stdout
    assert "Traceback" not in r.stderr
    assert (tmp_path / "autoavaliacao.md").read_text(
        encoding="utf-8") == "ORIGINAL"
