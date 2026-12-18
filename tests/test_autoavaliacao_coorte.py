"""Simulated robot cohort in the self-assessment: read-only, honest.

Labelled synthetic state throughout (the cohort fixture).  The
self-assessment is the report the agent reads to judge itself, and
until 2026-12-18 it did not mention the cohort at all -- the panel
and the cohort report did, so the agent's own snapshot silently
omitted a whole separate sample running beside P1.  The section
reuses the panel's fail-safe collector over ``relatorio_coorte``
(one money calculation, verdicts in the report's own words); these
tests prove total first, all wallets together in pre-registration
order with no winner alone, too-early verdicts, graceful absence,
a corrupt cohort never ending the live cycle, no mutation, and the
pre-existing report byte-identical apart from its timestamp.
"""
import hashlib
import json
import re

from _coorte_fixture import A1, A2, gravar_livro, series

from simulador import relatorio_coorte
from simulador.autoavaliacao import gerar_autoavaliacao
from simulador.config import Config
from simulador.coorte_robo import REGUAS_COORTE, TESES_COORTE, rodar_coorte


def _vivo(state):
    state.mkdir(parents=True, exist_ok=True)
    (state / "estado.json").write_text(json.dumps(
        {"caixa_usd": 10000.0, "ciclos": 1, "posicoes": {}}),
        encoding="utf-8")
    (state / "evolucao.csv").write_text(
        "quando,caixa_usd,valor_total_usd,retorno_pct\n"
        f"{A2},10000,10000,0\n", encoding="utf-8")
    (state / "historico.csv").write_text(
        "quando,moeda,acao,preco,score,motivo,taxas_usd\n"
        f"{A2},,parado,,,,0\n", encoding="utf-8")
    return state


def _nascida(tmp_path):
    state = _vivo(tmp_path / "state")
    for fator, quando in ((1.0, A1), (0.8, A2)):
        ss = series(fator=fator)
        gravar_livro(state, ss, quando)
        rodar_coorte(ss, Config(), quando, None, None, state)
    return state


def _gerar(state, tmp_path, nome="autoavaliacao.md"):
    return gerar_autoavaliacao(
        state / "historico.csv", state / "evolucao.csv",
        tmp_path / nome).read_text(encoding="utf-8")


def _secao(texto):
    return texto.split("## Simulated robot cohort", 1)[1]


def _hashes(state):
    return {str(f): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(state.rglob("*")) if f.is_file()}


def _sem_instante(texto):
    return re.sub(r"^Updated at: .*$", "Updated at: <t>", texto, flags=re.M)


def test_born_total_first_all_together_too_early_no_mutation(tmp_path):
    state = _nascida(tmp_path)
    antes = _hashes(state)
    texto = _gerar(state, tmp_path)
    assert _hashes(state) == antes        # read-only: state untouched
    secao = _secao(texto)
    direto = relatorio_coorte.relatorio(state)
    # One money calculation: the section's total IS the report's.
    total = f"US$ {direto['valor_total_usd']:,.2f}"
    assert total in secao and "US$ 140,000.00" in secao
    assert secao.index("COHORT TOTAL VALUE") < secao.index("- controle:")
    # Every wallet together, pre-registration order, rulers labelled:
    # never sorted by return, so no winner can appear alone.
    nomes = re.findall(r"^- (\S+?)(?: \(ruler\))?:", secao, flags=re.M)
    assert nomes == TESES_COORTE + REGUAS_COORTE
    assert "buy_and_hold (ruler)" in secao and "dca (ruler)" in secao
    assert "not a ranking" in secao and "46,0%" in secao
    # Age and cycles, verdicts in the report's own words.
    assert f"age {direto['idade_dias']} day(s)" in secao
    assert "cycles 2" in secao
    assert "cedo demais" in secao          # below the frozen floors
    assert "provada" not in secao and "proved thesis" not in secao
    assert "No model has proven anything" in secao
    assert "not P1 or P2" in secao and "does not close R02" in secao
    assert "fees paid" in secao and "closing" in secao
    assert "relatorio_coorte" in secao     # pointer to the full report
    assert "None" not in secao


def test_absent_cohort_says_so_and_invents_no_number(tmp_path):
    texto = _gerar(_vivo(tmp_path / "state"), tmp_path)
    secao = _secao(texto)
    assert "not born yet" in secao.lower()
    assert "US$" not in secao              # no invented cohort number
    assert "not P1 or P2" in secao


def test_pre_existing_report_identical_before_the_section(tmp_path):
    # The cohort changes nothing the agent already read about the
    # live wallet: with and without a born cohort beside the same
    # control record, everything before the new final section is
    # byte-identical apart from the generation timestamp.
    com = _gerar(_nascida(tmp_path), tmp_path, "com.md")
    sem_state = _vivo(tmp_path / "outro" / "state")
    sem = gerar_autoavaliacao(
        sem_state / "historico.csv", sem_state / "evolucao.csv",
        tmp_path / "sem.md").read_text(encoding="utf-8")
    corte = "\n## Simulated robot cohort"
    assert corte in com and corte in sem
    assert _sem_instante(com.split(corte)[0]) == _sem_instante(
        sem.split(corte)[0])
    assert com.split(corte)[0].endswith("snapshot of the moment.\n")


def test_unreadable_cohort_named_live_report_whole(tmp_path):
    # This report runs inside the live cycle: a cohort the existing
    # readers cannot read (corrupt manifest) becomes a named section
    # problem through the panel's existing fail-safe -- never a crash
    # ending the cycle, never a guessed number.  No new tape
    # validation is added here (dated queue items 9/16 stay dated).
    state = _nascida(tmp_path)
    (state / "coorte_robo" / "manifesto.json").write_text(
        "{not json", encoding="utf-8")
    texto = _gerar(state, tmp_path)
    assert "## Numbers so far" in texto and "## Mistakes" in texto
    secao = _secao(texto)
    assert "⚠️" in secao and "COHORT TOTAL VALUE" not in secao
