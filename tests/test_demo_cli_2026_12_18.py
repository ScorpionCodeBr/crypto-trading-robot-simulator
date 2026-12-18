"""Clean-clone demo queue, items 1/2/3/6 (2026-12-18).

The executed clean-clone demo (manual-only score 6.5/10) found: the
demo HTML never said "synthetic" (a shared file showed a Sharpe and
a return as if from a real backtest), --help hid every subcommand,
a wrong subcommand named no right one, scores were a raw Python
dict dump, and the fixed-seed demo return carried no plain sentence
saying it measures nothing. Presentation only: no decision, fee,
live state, P1 sample or cohort path is touched here.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from simulador import main as main_mod
from simulador.backtest import rodar_backtest, rodar_walk_forward
from simulador.data import SeriePrecos, gerar_dados_sinteticos
from simulador.relatorio import FRASE_DEMO, MARCA_DEMO, gerar_relatorio
from simulador.scoring import pontuar

SRC = Path(__file__).resolve().parent.parent / "src"


def _cli(*args: str, cwd=None) -> subprocess.CompletedProcess:
    import os
    env = {**os.environ, "PYTHONPATH": str(SRC)}
    return subprocess.run([sys.executable, "-m", "simulador.main", *args],
                          capture_output=True, text=True, env=env, timeout=120,
                          cwd=cwd)


def _resultado(fonte: str) -> tuple[list[dict], dict]:
    series = gerar_dados_sinteticos(["bitcoin", "ethereum"], dias=90)
    for s in series:
        s.fonte = fonte
    return [pontuar(s) for s in series], rodar_backtest(series)


# 1 — the demo HTML labels itself, every path that can make it

def test_demo_html_has_banner_title_and_plain_sentence(tmp_path):
    scores, resultado = _resultado("sintetico")
    texto = gerar_relatorio(scores, resultado, caminho=tmp_path / "d.html",
                            demo=True).read_text(encoding="utf-8")
    assert f"<title>{MARCA_DEMO}" in texto
    assert texto.index(MARCA_DEMO, texto.index("<body>")) < texto.index("<h1>")
    assert FRASE_DEMO in texto and "measures nothing" in texto


def test_synthetic_source_labels_html_even_if_caller_forgets_flag(tmp_path):
    # The leak that mattered: any present/future caller that builds
    # this HTML from synthetic series without passing demo=True.
    scores, resultado = _resultado("sintetico")
    texto = gerar_relatorio(scores, resultado,
                            caminho=tmp_path / "d.html").read_text(encoding="utf-8")
    assert MARCA_DEMO in texto and FRASE_DEMO in texto


def test_synthetic_walk_forward_slice_alone_labels_html(tmp_path):
    series = gerar_dados_sinteticos(["bitcoin"], dias=90)
    wf = rodar_walk_forward(series)
    scores, resultado = _resultado("binance")
    texto = gerar_relatorio(scores, resultado, wf,
                            caminho=tmp_path / "d.html").read_text(encoding="utf-8")
    assert MARCA_DEMO in texto


def test_real_data_html_has_no_demo_banner(tmp_path):
    scores, resultado = _resultado("binance")
    texto = gerar_relatorio(scores, resultado,
                            caminho=tmp_path / "r.html").read_text(encoding="utf-8")
    assert MARCA_DEMO not in texto and FRASE_DEMO not in texto
    assert "<title>Report — Trader Simulator (paper trading)</title>" in texto


def test_relatorio_subcommand_demo_html_is_labelled(tmp_path):
    saida = tmp_path / "relatorio.html"
    r = _cli("relatorio", "--demo", "--coins", "bitcoin,ethereum",
             "--saida", str(saida))
    assert r.returncode == 0, r.stderr
    texto = saida.read_text(encoding="utf-8")
    assert MARCA_DEMO in texto and "measures nothing" in texto
    assert "measures nothing" in r.stdout  # terminal says it too


def test_html_never_shows_raw_none(tmp_path):
    curta = [SeriePrecos("bitcoin", [100.0] * 10, fonte="binance")]
    scores, resultado = _resultado("binance")
    resultado = {**resultado, "metricas": {}}
    texto = gerar_relatorio([pontuar(curta[0])], resultado,
                            caminho=tmp_path / "r.html").read_text(encoding="utf-8")
    assert "None" not in texto


# 2 — --help shows the subcommands; a wrong one lists the right ones

def test_help_lists_every_subcommand_with_one_line_each():
    r = _cli("--help")
    assert r.returncode == 0
    for nome, texto in main_mod.SUBCOMANDOS.items():
        assert nome in r.stdout and texto in r.stdout, nome
    assert "--demo" in r.stdout


def test_unknown_subcommand_lists_valid_ones():
    r = _cli("scroe")
    assert r.returncode == 2
    assert "unknown subcommand 'scroe'" in r.stderr
    for nome in main_mod.SUBCOMANDOS:
        assert nome in r.stderr, nome


def test_subcommand_help_still_works():
    r = _cli("score", "--help")
    assert r.returncode == 0 and "--detalhe" in r.stdout and "--json" in r.stdout


# 3 — readable score table, components on request, named machine path

def test_scores_are_aligned_table_not_dict_dump(capsys):
    series = gerar_dados_sinteticos(["bitcoin", "hedera-hashgraph"], dias=90)
    main_mod._mostrar_scores(series)
    saida = capsys.readouterr().out
    assert "Coin" in saida and "7d momentum" in saida and "Volatility" in saida
    assert "{'" not in saida and "None" not in saida and "componentes" not in saida
    linhas = [l for l in saida.splitlines() if "bitcoin" in l or "hedera" in l]
    assert len(linhas) == 2 and all(len(l) < 100 for l in linhas)
    # aligned: the score column ends at the same position on both rows
    assert linhas[0].index("%") == linhas[1].index("%")


def test_scores_detalhe_shows_components_in_plain_words(capsys):
    main_mod._mostrar_scores(gerar_dados_sinteticos(["bitcoin"], dias=90),
                             detalhe=True)
    saida = capsys.readouterr().out
    assert "liquidity adjustment" in saida and "not provided" in saida
    assert "None" not in saida and "{'" not in saida


def test_scores_too_little_data_says_so_without_none(capsys):
    main_mod._mostrar_scores([SeriePrecos("bitcoin", [100.0] * 10)])
    saida = capsys.readouterr().out
    assert "too little data" in saida and "None" not in saida


def test_score_json_is_pure_json_with_demo_label_inside():
    r = _cli("score", "--demo", "--coins", "bitcoin,ethereum", "--json")
    assert r.returncode == 0, r.stderr
    dados = json.loads(r.stdout)  # nothing but JSON on stdout
    assert dados["demo"] is True and dados["synthetic_data"] is True
    assert dados["price_sources"] == {"bitcoin": "sintetico",
                                       "ethereum": "sintetico"}
    assert dados["scores"][0]["componentes"]  # full record for machines


# 6 — fixed seed kept, return plainly disowned in the terminal

def test_demo_terminal_says_return_measures_nothing_next_to_it(capsys):
    _, resultado = _resultado("sintetico")
    main_mod._mostrar_backtest(resultado)
    saida = capsys.readouterr().out
    assert MARCA_DEMO in saida and "measures nothing" in saida
    assert saida.index("Return:") < saida.index("measures nothing") \
        < saida.index("Max drawdown:")


def test_real_backtest_terminal_has_no_demo_note(capsys):
    _, resultado = _resultado("binance")
    main_mod._mostrar_backtest(resultado)
    saida = capsys.readouterr().out
    assert MARCA_DEMO not in saida and "None" not in saida and "['" not in saida


def test_demo_stays_deterministic():
    a = gerar_dados_sinteticos(["bitcoin"], dias=90)
    b = gerar_dados_sinteticos(["bitcoin"], dias=90)
    assert a[0].precos == b[0].precos  # seed untouched, pretty or not


# plain words on the surfaces this front touched

def test_no_raw_boolean_jargon_in_cli_summaries():
    fonte = (SRC / "simulador" / "main.py").read_text(encoding="utf-8")
    for jargao in ("approved={", "eligible={", "aprovado={"):
        assert jargao not in fonte, jargao


def test_dex_summary_in_plain_words(capsys, monkeypatch):
    par = SimpleNamespace(par="X/Y", chain="c", dex="d", preco_usd=1.0,
                          liquidez_usd=10.0, volume_24h=10.0, market_cap=10.0,
                          idade_par_dias=1, como_dicionario=lambda: {})
    monkeypatch.setattr(main_mod, "buscar_pares_por_busca", lambda *a, **k: [par])
    monkeypatch.setattr(main_mod, "avaliar_risco", lambda d: {
        "aprovado": False, "risco": "alto", "motivos_reprovacao": ["thin"],
        "alertas": [], "aviso": "careful"})
    main_mod._cmd_dex(SimpleNamespace(token="", busca="X", limite=1))
    saida = capsys.readouterr().out
    assert "did NOT pass the filter" in saida and "False" not in saida

def test_backtest_demo_sources_summarised_not_dict_dump():
    r = _cli("backtest", "--demo", "--coins", "bitcoin,ethereum")
    assert r.returncode == 0, r.stderr
    assert "sintetico (all 2 coins)" in r.stdout and "{'" not in r.stdout
    assert "measures nothing" in r.stdout


# hidden defect found by reading: 'ciclo --demo' wrote live state

def test_ciclo_demo_refused_and_every_existing_file_unchanged(tmp_path):
    """The exact command, in a tree that already looks like a live
    sample: it must be refused and change no byte, add no file.
    Before the guard it fetched real funding, recorded observations
    and shadow tapes, traded controle and every sleeve on a random
    walk and persisted all of it; only the cohort was skipped."""
    import hashlib
    semeados = {
        "state/estado.json": '{"ciclos": 7, "caixa_usd": 9000.0}',
        "state/historico.csv": "quando,moeda,acao\n2026-12-18,bitcoin,parado\n",
        "state/evolucao.csv": "quando,valor\n2026-12-18,10000\n",
        "state/funding_observacoes.csv": "quando,moeda\n2026-12-18,bitcoin\n",
        "state/funding_liquidado.csv": "quando,moeda\n",
        "state/qualidade_sombra.csv": "quando\n",
        "state/livro_sombra.csv": "quando\n",
        "state/risco_sombra.csv": "quando\n",
        "state/autoavaliacao.md": "# live\n",
        "state/sleeves/buy_and_hold/estado.json": '{"ciclos": 7}',
        "state/coorte_robo/manifesto.json": '{"nascimento": "real"}',
    }
    for relativo, texto in semeados.items():
        caminho = tmp_path / relativo
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(texto, encoding="utf-8")

    def arvore():
        return {c.relative_to(tmp_path).as_posix():
                hashlib.sha256(c.read_bytes()).hexdigest()
                for c in sorted(tmp_path.rglob("*")) if c.is_file()}

    antes = arvore()
    r = _cli("ciclo", "--demo", cwd=tmp_path)
    assert r.returncode != 0
    assert "Refused" in r.stderr and "Nothing was fetched" in r.stderr
    assert "score --demo" in r.stderr  # says where the demo does live
    assert arvore() == antes  # byte for byte, nothing added or removed


def test_synthetic_series_reaching_cycle_refused_before_writes(
        tmp_path, monkeypatch):
    # Defence in depth for a future loader: demo=False, but the
    # series themselves say synthetic.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(main_mod, "_carregar_series",
                        lambda *a, **k: (gerar_dados_sinteticos(["bitcoin"]), []))
    args = SimpleNamespace(coins="bitcoin", days=40, demo=False,
                           estado="state/estado.json",
                           historico="state/historico.csv")
    with pytest.raises(SystemExit, match="synthetic"):
        main_mod._cmd_ciclo(args)
    assert list(tmp_path.rglob("*")) == []
