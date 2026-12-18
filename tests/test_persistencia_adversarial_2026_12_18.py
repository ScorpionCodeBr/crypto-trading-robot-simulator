"""Persistence/workflow hunt 2026-12-18 (17:02): holes in today's defenses.

Every defect test below fails on 80229ed.  Fictitious money only;
throwaway directories and repos, the live state is only read.
"""
import csv
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from simulador.ciclo_idempotente import (aplicar_journal, ciclo_duplicado,
                                         recuperar_ciclo_pendente,
                                         ultimo_ciclo_em)
from simulador.config import Config
from simulador.estado_atomico import (carregar_com_recuperacao,
                                      registrar_checkpoint, replay_journal)
from simulador.fitas_idempotentes import ciclo_ja_observado
from simulador.reconciliacao_estado import reconciliar_modelo
from simulador.rotacao_registro import (RecusaRotacao, ensaiar,
                                        ler_segmentado, pasta_arquivo)

RAIZ = Path(__file__).resolve().parents[1]
T10 = "2026-12-18T10:00:00+00:00"
T11 = "2026-12-18T11:01:00+00:00"


def test_backup_marker_older_than_evolution_still_refuses_retry():
    # Corrupt state recovered from backup (marker 10:00) while the
    # evolution holds the lost 11:01 cycle: marker-first let an
    # 11:30 retry charge the hour again.
    ultimo = ultimo_ciclo_em({"ultimo_ciclo_em": T10},
                             [{"quando": T11}], [])
    assert ultimo.isoformat() == T11
    assert ciclo_duplicado("2026-12-18T11:30:00+00:00", ultimo)


def test_tape_also_hears_the_evolution_over_a_backup_marker(tmp_path):
    (tmp_path / "estado.json").write_text(json.dumps(
        {"caixa_usd": 1, "ciclos": 1, "ultimo_ciclo_em": T10}))
    (tmp_path / "evolucao.csv").write_text(f"quando,caixa_usd\n{T11},1\n")
    assert ciclo_ja_observado(tmp_path / "fita.csv",
                              "2026-12-18T11:30:00+00:00")


def test_empty_sleeve_directory_is_not_a_wallet(tmp_path):
    (tmp_path / "sleeves" / "leftover").mkdir(parents=True)
    (tmp_path / "estado.json").write_text(json.dumps(
        {"caixa_usd": 1, "ciclos": 1, "ultimo_ciclo_em": T11}))
    assert ciclo_ja_observado(tmp_path / "fita.csv",
                              "2026-12-18T11:10:00+00:00")


def test_nan_state_falls_through_to_the_good_backup(tmp_path):
    (tmp_path / "estado.json").write_text('{"caixa_usd": NaN, "ciclos": 9}')
    (tmp_path / "estado.json.bak1").write_text(
        '{"caixa_usd": 100.0, "ciclos": 8}')
    dados, origem = carregar_com_recuperacao(
        tmp_path / "estado.json", chaves_obrigatorias=("caixa_usd", "ciclos"))
    assert (dados["ciclos"], origem) == (8, "bak1")
    (tmp_path / "estado.json").write_text(
        '{"caixa_usd": 1e999, "ciclos": 9}')
    assert carregar_com_recuperacao(
        tmp_path / "estado.json",
        chaves_obrigatorias=("caixa_usd", "ciclos"))[1] == "bak1"


def test_torn_multibyte_journal_line_is_truncated_not_fatal(tmp_path):
    j = tmp_path / "j.jsonl"
    registrar_checkpoint(j, {"caixa_usd": 1.0}, "t1")
    with open(j, "ab") as f:            # crash tearing a UTF-8 character
        f.write('{"seq":2,"quando":"ç'.encode()[:-1])
    estado, relatorio = replay_journal(j)
    assert estado == {"caixa_usd": 1.0} and "truncada" in relatorio["problema"]
    assert registrar_checkpoint(j, {"caixa_usd": 2.0}, "t2")["seq"] == 2
    assert replay_journal(j)[1]["integro"]


def _journal(quando=T11):
    dec = {"quando": quando, "moeda": "BTC", "acao": "compra",
           "preco": 100.0, "score": 1.0, "motivo": "x",
           "taxas_usd": 0.1, "valor_usd": 50.0}
    return {"quando": quando, "ciclo": 1, "decisoes": [dec],
            "carteira": {"caixa_usd": 9950.0, "posicoes": {},
                         "funding_acumulado_usd": 0.0, "cooldowns": {}},
            "trades_total": 1, "taxas_acumuladas": 0.1, "precos": {},
            "capital_inicial": 10000.0}


def test_recovered_row_is_beside_the_fragment_not_glued_to_it(tmp_path):
    hist = tmp_path / "historico.csv"
    hist.write_text("quando,moeda,acao,preco,score,motivo,taxas_usd,"
                    f"valor_usd\r\n{T11},BTC,comp", encoding="utf-8")
    aplicar_journal(_journal(), tmp_path / "estado.json", hist,
                    tmp_path / "evolucao.csv", Config())
    rows = list(csv.DictReader(hist.open(newline="")))
    assert rows[-1]["acao"] == "compra" and rows[-1]["valor_usd"] == "50.0"
    assert rows[0]["acao"] == "comp"          # fragment visible, never hidden


def test_nan_journal_touches_no_file(tmp_path):
    bruto = json.dumps(_journal()).replace("9950.0", "NaN")
    (tmp_path / "ciclo_pendente.json").write_text(bruto)
    with pytest.raises(RuntimeError, match="journal"):
        recuperar_ciclo_pendente(tmp_path / "estado.json",
                                 tmp_path / "historico.csv",
                                 tmp_path / "evolucao.csv", Config())
    assert not (tmp_path / "historico.csv").exists()
    assert not (tmp_path / "estado.json").exists()


def test_incomplete_journal_touches_no_file(tmp_path):
    j = _journal(); del j["precos"]
    (tmp_path / "ciclo_pendente.json").write_text(json.dumps(j))
    with pytest.raises(RuntimeError, match="journal"):
        recuperar_ciclo_pendente(tmp_path / "estado.json",
                                 tmp_path / "historico.csv",
                                 tmp_path / "evolucao.csv", Config())
    assert not (tmp_path / "historico.csv").exists()


@pytest.mark.parametrize("celula", ["nan", "inf", "abc"])
def test_reconciliation_never_approves_or_dies_on_a_bad_cell(tmp_path, celula):
    (tmp_path / "estado.json").write_text(json.dumps(
        {"caixa_usd": 10000.0, "ciclos": 1, "trades": 1, "posicoes": {}}))
    (tmp_path / "historico.csv").write_text(
        "quando,moeda,acao,preco,taxas_usd,valor_usd,motivo\n"
        f"{T11},BTC,compra,100,{celula},{celula},x\n")
    r = reconciliar_modelo("m", tmp_path)
    assert not r["ok"] and any("nao finito" in d or "ilegivel" in d
                               for d in r["divergencias"])


def _segmentada(tmp_path):
    f = tmp_path / "evolucao.csv"
    f.write_text("quando,caixa_usd\n2026-08-01T00:00:00+00:00,100\n"
                 "2026-09-01T00:00:00+00:00,200\n"
                 "2026-12-01T00:00:00+00:00,300\n")
    ensaiar(f, tmp_path / "out",
            agora=datetime(2026, 12, 18, tzinfo=timezone.utc))
    return tmp_path / "out" / "evolucao.csv"


def test_reader_refuses_a_tampered_immutable_segment(tmp_path):
    quente = _segmentada(tmp_path)
    assert len(ler_segmentado(quente)) == 3      # valid: identical
    seg = sorted(pasta_arquivo(quente).glob("*.csv"))[0]
    seg.write_text(seg.read_text().replace("100", "999999"))
    with pytest.raises(RecusaRotacao, match="SHA-256"):
        ler_segmentado(quente)


def test_reader_refuses_a_duplicated_manifest_entry(tmp_path):
    quente = _segmentada(tmp_path)
    m_path = pasta_arquivo(quente) / "manifesto.json"
    m = json.loads(m_path.read_text())
    m["segmentos"].append(m["segmentos"][0])
    m_path.write_text(json.dumps(m))
    with pytest.raises(RecusaRotacao, match="unique"):
        ler_segmentado(quente)


def test_ci_token_is_read_only_and_bounded():
    ci = (RAIZ / ".github" / "workflows" / "ci.yml").read_text()
    assert "permissions:\n  contents: read" in ci
    assert "timeout-minutes:" in ci


def _git(pasta, *args):
    return subprocess.run(["git", *args], cwd=pasta, check=True,
                          capture_output=True, text=True)


def test_push_refuses_a_textual_merge_of_two_states(tmp_path):
    # Integrator changed caixa_usd, the cycle changed ciclos: git
    # auto-merged a Franken-state neither side wrote and pushed it.
    remoto = tmp_path / "remoto.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main",
                    str(remoto)], check=True)
    clones = []
    for nome in ("a", "b"):
        _git(tmp_path, "clone", "-q", str(remoto), nome)
        c = tmp_path / nome
        _git(c, "config", "user.name", "test")
        _git(c, "config", "user.email", "test@users.noreply.github.com")
        clones.append(c)
    a, b = clones
    (a / "state").mkdir()
    estado = {"caixa_usd": 10000.0, "posicoes": {}, "ciclos": 1,
              "trades": 0, "funding_acumulado_usd": 0.0, "cooldowns": {},
              "ultimo_ciclo_em": T10}
    (a / "state" / "estado.json").write_text(json.dumps(estado, indent=2))
    _git(a, "add", "-A"); _git(a, "commit", "-qm", "base")
    _git(a, "push", "-q", "origin", "main")
    _git(b, "pull", "-q", "origin", "main")
    estado["caixa_usd"] = 5000.0
    (b / "state" / "estado.json").write_text(json.dumps(estado, indent=2))
    _git(b, "commit", "-qam", "state from elsewhere")
    _git(b, "push", "-q", "origin", "main")
    estado.update(caixa_usd=10000.0, ciclos=2, ultimo_ciclo_em=T11)
    (a / "state" / "estado.json").write_text(json.dumps(estado, indent=2))
    r = subprocess.run(["bash", str(RAIZ / "scripts" / "push_estado.sh"),
                        "main"], cwd=a, capture_output=True, text=True,
                       env={**os.environ, "PUSH_ESTADO_ESPERA": "0"})
    assert r.returncode == 1 and "both sides changed state/ file" in r.stderr
    assert not (a / ".git" / "MERGE_HEAD").exists()


def test_live_state_witnesses_agree_read_only():
    """Equivalence guard: on the real record the marker IS the latest
    witness, so max() changes no valid cycle; every state loads."""
    pastas = [RAIZ / "state"] + sorted(
        p for p in (RAIZ / "state" / "sleeves").iterdir()
        if (p / "estado.json").exists())
    assert len(pastas) >= 2
    for pasta in pastas:
        estado, origem = carregar_com_recuperacao(
            pasta / "estado.json",
            chaves_obrigatorias=("caixa_usd", "ciclos"))
        assert origem == "principal"
        with (pasta / "evolucao.csv").open(newline="",
                                           encoding="utf-8") as f:
            evolucao = list(csv.DictReader(f))
        ultimo = ultimo_ciclo_em(estado, evolucao, [])
        assert ultimo is not None
        assert ultimo.isoformat() >= estado["ultimo_ciclo_em"]
        assert ultimo.isoformat() == max(
            estado["ultimo_ciclo_em"], evolucao[-1]["quando"])
