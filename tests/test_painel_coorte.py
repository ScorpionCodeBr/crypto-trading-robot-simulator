"""Cohort section of the unified panel: read-only, honest, fail-safe.

Labelled synthetic state throughout (the cohort fixture); the live
wallet beside it is a minimal fictitious record, so every test also
proves the cohort never takes the live panel down with it.
"""
import hashlib
import json
from datetime import datetime, timedelta, timezone

from _coorte_fixture import A1, A2, gravar_livro, series

from simulador import relatorio_coorte
from simulador.config import Config
from simulador.coorte_robo import REGUAS_COORTE, TESES_COORTE, rodar_coorte
from simulador.painel import coletar_painel, formatar

AGORA = datetime(2026, 12, 19, 2, 0, tzinfo=timezone.utc)   # A2 + 1h


def _vivo(state):
    state.mkdir(parents=True, exist_ok=True)
    (state / "estado.json").write_text(json.dumps(
        {"caixa_usd": 10000.0, "ciclos": 1, "trades": 0,
         "funding_acumulado_usd": 0.0, "posicoes": {}}), encoding="utf-8")
    (state / "evolucao.csv").write_text(
        "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
        "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n"
        f"{A2},10000,10000,0,,0,0.0,0.0\n", encoding="utf-8")
    (state / "historico.csv").write_text(
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd,"
        "fonte_preco\n", encoding="utf-8")
    return state


def _nascida(tmp_path):
    state = _vivo(tmp_path / "state")
    for fator, quando in ((1.0, A1), (0.8, A2)):
        ss = series(fator=fator)
        gravar_livro(state, ss, quando)
        rodar_coorte(ss, Config(), quando, None, None, state)
    return state


def _secao(texto):
    return texto.split("Coorte do robô simulado", 1)[1].split("\nSaúde:", 1)[0]


def _hashes(state):
    return {str(f): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(state.rglob("*")) if f.is_file()}


def test_before_birth_says_so_and_invents_no_number(tmp_path):
    p = coletar_painel(_vivo(tmp_path / "state"), agora=AGORA)
    assert p["coorte_robo"]["nascida"] is False
    secao = _secao(formatar(p))
    assert "Ainda não nasceu" in secao
    assert "primeiro ciclo horário" in secao and "por código" in secao
    assert "US$" not in secao            # no invented cohort number
    assert "relatorio_coorte" in secao
    assert formatar(p).startswith("VALOR TOTAL (fictício): US$ 10,000.00")


def test_born_total_first_all_together_no_ranking_too_early(tmp_path):
    state = _nascida(tmp_path)
    antes = _hashes(state)
    p = coletar_painel(state, agora=AGORA)
    assert _hashes(state) == antes       # read-only, both samples
    c = p["coorte_robo"]
    direto = relatorio_coorte.relatorio(state)
    # One money calculation: the panel numbers ARE the report's.
    assert c["valor_total_usd"] == direto["valor_total_usd"]
    assert c["taxas_pagas_usd"] == direto["taxas_pagas_usd"]
    assert c["taxa_fechamento_usd"] == direto["taxa_fechamento_usd"]
    assert c["carteiras"] == 14 and c["capital_total_usd"] == 140_000.0
    # Pre-registration order, never sorted by return.
    assert [t["tese"] for t in c["teses"]] == TESES_COORTE + REGUAS_COORTE
    secao = _secao(formatar(p))
    assert secao.index("VALOR TOTAL DA COORTE") < secao.index("- controle:")
    assert "46,0%" in secao and "não é ranking" in secao
    assert "cedo demais" in secao and "provada" not in secao
    assert "buy_and_hold (régua)" in secao and "dca (régua)" in secao
    assert "taxas pagas" in secao and "fechamento estimado" in secao
    assert "replay conferindo" in secao
    assert "não é P1 nem P2" in formatar(p)
    # The warned live comparison is not compacted into distortion.
    assert "mesma tese viva" not in secao
    assert "não é contrafactual limpo" in secao   # named at the pointer
    assert "aprovado=False" not in secao and "None" not in secao
    json.dumps(p, allow_nan=False, default=str)   # --json never explodes


def test_corrupt_wallet_named_cohort_and_live_intact(tmp_path):
    state = _nascida(tmp_path)
    fita = state / "coorte_robo" / "controle" / "ciclos.jsonl"
    linhas = [json.loads(l) for l in fita.read_text().splitlines()]
    linhas[-1]["valor_total_usd"] = float("inf")
    fita.write_text("\n".join(json.dumps(l) for l in linhas) + "\n",
                    encoding="utf-8")   # Infinity on the tape
    p = coletar_painel(state, agora=AGORA)
    texto = formatar(p)
    assert texto.startswith("VALOR TOTAL (fictício): US$ 10,000.00")
    # 2026-12-18, the honest-judge fix: one unreadable wallet is named
    # beside a standing cohort. The base took the whole section down
    # for it, which hid thirteen healthy wallets behind one bad line.
    c = p["coorte_robo"]
    assert c["nascida"] is True and c["com_ciclos"] == 13
    assert c["saude"]["ilegiveis"] == ["controle"]
    assert "controle" not in [t["tese"] for t in c["teses"]]
    secao = _secao(texto)
    assert "controle: ilegível" in secao and "não finito" in secao
    assert "marcador" in secao       # its place in the total, labelled
    assert "US$ inf" not in secao
    json.dumps(p, allow_nan=False, default=str)


def test_unreadable_manifest_is_a_named_section_problem(tmp_path):
    state = _vivo(tmp_path / "state")
    pasta = state / "coorte_robo"
    pasta.mkdir()
    (pasta / "manifesto.json").write_text("{quebrado", encoding="utf-8")
    p = coletar_painel(state, agora=AGORA)
    assert p["coorte_robo"]["nascida"] is None
    assert "nenhum número da coorte" in _secao(formatar(p))
    assert p["valor_total_usd"] == 10000.0


def test_partial_late_and_divergent_replay_are_health_facts(tmp_path):
    state = _nascida(tmp_path)
    # One wallet loses its tape (partial), another's recorded cash is
    # tampered (replay must diverge), and the clock is read late.
    (state / "coorte_robo" / "dca_queda" / "ciclos.jsonl").unlink()
    fita = state / "coorte_robo" / "controle" / "ciclos.jsonl"
    linhas = [json.loads(l) for l in fita.read_text().splitlines()]
    linhas[-1]["carteira_depois"]["caixa_usd"] += 100.0
    fita.write_text("\n".join(json.dumps(l) for l in linhas) + "\n",
                    encoding="utf-8")
    p = coletar_painel(state, agora=AGORA + timedelta(hours=10))
    c = p["coorte_robo"]
    assert c["nascida"] is True and c["com_ciclos"] == 13
    assert c["saude"]["sem_ciclos"] == ["dca_queda"]
    assert c["saude"]["replay_divergente"] == ["controle"]
    assert c["ciclo_atrasado"]
    secao = _secao(formatar(p))
    assert "CICLO DA COORTE ATRASADO" in secao
    assert "sem nenhum ciclo: dca_queda" in secao
    assert "replay divergente do registro: controle" in secao
    # A missing wallet still holds its fictitious capital in the total
    # (the report's rule); a crash is a health fact, not a US$ 10k loss.
    assert c["valor_total_usd"] == relatorio_coorte.relatorio(
        state)["valor_total_usd"]
