"""Latent 0.7.6 defects and the two open questions (2026-12-18).

Labelled synthetic state throughout; fictitious money only, no model
has proven anything, and no frozen definition, live P1 sample or
cohort roster/parameter is touched -- presentation and exit codes
of read-only reports only:

- the cohort text report printed ``recusas_por_etapa`` as a raw
  Python dict the first time a refusal exists (zero today, so the
  live text must stay byte-identical);
- the history-versus-state checker printed DIVERGE and still exited
  0, so a script or a hurried reader saw success (no workflow, cycle
  or script in the repository calls it -- checked before changing);
- ``portao-p1`` buried its verdict under hundreds of lines of JSON,
  and the trailing verdict meant stdout was not parseable JSON
  either (no consumer in the repository parses it -- checked);
- the new self-assessment cohort section dropped the cohort
  report's "criteria different from the code" warning and could
  still call the health clean;
- the validation demo, fixed for a 40-day snapshot in 0.7.6, still
  died with a raw traceback on a valid snapshot under the engine's
  32-closed-day floor.
"""
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from _coorte_fixture import A1, A2, gravar_livro, series

from simulador import reconciliacao_estado, relatorio_coorte
from simulador import main as main_mod
from simulador.autoavaliacao import gerar_autoavaliacao
from simulador.config import Config
from simulador.coorte_robo import rodar_coorte

RAIZ = Path(__file__).resolve().parents[1]


def _nascida(tmp_path):
    state = tmp_path / "state"
    state.mkdir(parents=True)
    (state / "estado.json").write_text(json.dumps(
        {"caixa_usd": 10000.0, "ciclos": 1, "posicoes": {}}),
        encoding="utf-8")
    (state / "evolucao.csv").write_text(
        "quando,caixa_usd,valor_total_usd,retorno_pct\n"
        f"{A2},10000,10000,0\n", encoding="utf-8")
    (state / "historico.csv").write_text(
        "quando,moeda,acao,preco,score,motivo,taxas_usd\n"
        f"{A2},,parado,,,,0\n", encoding="utf-8")
    for fator, quando in ((1.0, A1), (0.8, A2)):
        ss = series(fator=fator)
        gravar_livro(state, ss, quando)
        rodar_coorte(ss, Config(), quando, None, None, state)
    return state


def test_recusas_por_etapa_em_palavras_ordem_do_fluxo(tmp_path):
    # Synthetic refusals injected into a synthetic cohort tape, in
    # scrambled tape order plus one stage this code does not know:
    # the text must read in words, in pipeline order, dropping
    # nothing, while --json keeps the structured counts unchanged.
    state = _nascida(tmp_path)
    fita = state / "coorte_robo" / "controle" / "ciclos.jsonl"
    linhas = [json.loads(l) for l in
              fita.read_text(encoding="utf-8").splitlines() if l.strip()]
    etapas = ["venue", "limites", "etapa_futura", "plano", "limites",
              "projecao", "coorte"]
    linhas[-1]["eventos"] += [
        {"tipo": "recusa", "etapa": e, "moeda": "bitcoin",
         "motivos": [f"motivo_sintetico_{e}: fixture"], "simulado": True}
        for e in etapas]
    fita.write_text("\n".join(json.dumps(l) for l in linhas) + "\n",
                    encoding="utf-8")
    r = relatorio_coorte.relatorio(state)
    assert r["teses"]["controle"]["recusas_por_etapa"] == {
        "venue": 1, "limites": 2, "etapa_futura": 1, "plano": 1,
        "projecao": 1, "coorte": 1}          # structured form intact
    texto = relatorio_coorte.texto(r)
    assert "{'" not in texto and "': " not in texto   # no raw dict
    assert ("recusas 7 (por etapa: plano 1, coorte 1, projeção 1, "
            "limites pré-trade 2, local simulado 1, "
            "etapa_futura 1)") in texto


def test_zero_recusas_texto_exatamente_como_antes(tmp_path):
    # The live cohort has zero refusals: the fragment, its spacing
    # included, is the base text byte for byte.
    texto = relatorio_coorte.texto(
        relatorio_coorte.relatorio(_nascida(tmp_path)))
    assert "por etapa" not in texto
    assert "recusas 0  | posições abertas" in texto


def _estado(tmp_path, caixa):
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "estado.json").write_text(json.dumps(
        {"caixa_usd": caixa, "ciclos": 0, "trades": 0, "posicoes": {}}),
        encoding="utf-8")
    return tmp_path


def test_reconciliacao_divergente_sai_1_nomeado_json_puro(tmp_path, capsys):
    state = _estado(tmp_path / "diverge", 9000.0)  # cash no history made
    with pytest.raises(SystemExit) as saida:
        reconciliacao_estado.main(["--state", str(state)])
    assert saida.value.code == 1
    texto = capsys.readouterr()
    assert "DIVERGE" in texto.out
    assert "exit 1" in texto.out + texto.err
    with pytest.raises(SystemExit) as saida:
        reconciliacao_estado.main(["--state", str(state), "--json"])
    assert saida.value.code == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False  # pure JSON


def test_reconciliacao_ok_continua_exit_zero(tmp_path, capsys):
    state = _estado(tmp_path / "ok", 10000.0)
    reconciliacao_estado.main(["--state", str(state)])   # no SystemExit
    assert "controle: ok" in capsys.readouterr().out


def test_portao_p1_veredito_primeiro_json_depois_mesmos_numeros(
        tmp_path, capsys):
    from simulador.evidencia_p1 import coletar_evidencia_p1
    main_mod._cmd_portao_p1(SimpleNamespace(state=str(tmp_path),
                                            json=False))
    texto = capsys.readouterr().out
    linhas = texto.splitlines()
    assert linhas[0].startswith("Gate P1 (controle):")
    assert "not approved yet" in linhas[0]
    # What is still missing, in words, before the evidence dump.
    assert "P1.1 live sample" in texto.split("Evidence (JSON")[0]
    evidencia = json.loads(
        texto.split("Evidence (JSON", 1)[1].split("\n", 1)[1])
    assert evidencia == json.loads(json.dumps(
        coletar_evidencia_p1(tmp_path), ensure_ascii=False))


def test_portao_p1_json_e_json_puro(tmp_path, capsys):
    main_mod._cmd_portao_p1(SimpleNamespace(state=str(tmp_path), json=True))
    r = json.loads(capsys.readouterr().out)   # whole stdout parses
    assert r["avaliacao_controle"]["aprovado"] is False


def test_autoavaliacao_nao_esconde_criterios_diferentes(tmp_path):
    state = _nascida(tmp_path)
    manifesto = state / "coorte_robo" / "manifesto.json"
    dados = json.loads(manifesto.read_text(encoding="utf-8"))
    dados["criterios"]["controle"]["dias_minimos"] += 1
    manifesto.write_text(json.dumps(dados), encoding="utf-8")
    # The cohort report names it; the agent's own report must too.
    assert relatorio_coorte.relatorio(state)["saude"][
        "criterios_diferentes_do_codigo"] == ["controle"]
    texto = gerar_autoavaliacao(
        state / "historico.csv", state / "evolucao.csv",
        tmp_path / "auto.md").read_text(encoding="utf-8")
    secao = texto.split("## Simulated robot cohort", 1)[1]
    assert "criteria different from the code: controle" in secao
    assert "every wallet on the same cycle and replay checking out" \
        not in secao
    assert "cedo demais" in secao       # verdicts untouched


def test_demo_snapshot_abaixo_do_piso_recusa_por_nome(tmp_path):
    dados = json.loads((RAIZ / "data" / "recorded"
                        / "binance-20coins-121d-2026-12-15.json").read_text())
    dados["series"] = [{**s, "precos": s["precos"][-10:]}
                       for s in dados["series"][:5]]
    curto = tmp_path / "short10.json"
    curto.write_text(json.dumps(dados))
    r = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "demo_validacao_risco.py"),
         "--snapshot", str(curto)],
        capture_output=True, text=True, timeout=120)
    assert r.returncode != 0
    assert "Refused:" in r.stdout + r.stderr
    assert "31" in r.stdout + r.stderr
    assert "Traceback" not in r.stderr


def test_painel_nao_esconde_criterios_diferentes(tmp_path):
    from datetime import datetime, timezone

    from simulador import painel
    state = _nascida(tmp_path)
    manifesto = state / "coorte_robo" / "manifesto.json"
    dados = json.loads(manifesto.read_text(encoding="utf-8"))
    dados["criterios"]["controle"]["dias_minimos"] += 1
    manifesto.write_text(json.dumps(dados), encoding="utf-8")
    secao = "\n".join(painel._linhas_coorte({"coorte_robo":
        painel._coletar_coorte(state, datetime.now(timezone.utc))}))
    assert "critérios diferentes do código: controle" in secao
    assert "todas as carteiras no mesmo ciclo e replay conferindo" \
        not in secao
