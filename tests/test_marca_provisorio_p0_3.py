"""Gate P0.3, suspension branch: provisional marking of short P&L.

New shorts are suspended (funding only partly measured via an
unverified OKX proxy since 2026-12-16), so every report
that shows a return/total value containing shorts must carry the
canonical mark from `portao.MARCA_PNL_SHORT_PROVISORIO` — and a
result with no shorts must not carry it. No network anywhere here.
"""
import html
from pathlib import Path

import simulador.backtest as backtest_mod
from simulador.autoavaliacao import gerar_autoavaliacao
from simulador.backtest import rodar_backtest
from simulador.data import SeriePrecos, gerar_dados_sinteticos
from simulador.portao import MARCA_PNL_SHORT_PROVISORIO
from simulador.portfolio import Trade
from simulador.relatorio import gerar_relatorio
from simulador.relatorio_financeiro import (
    gerar_relatorio_financeiro, resumir_financeiro)

RAIZ = Path(__file__).resolve().parent.parent
FRASE = "provisional — funding term only partly measured"


def _escrever(tmp_path, nome, texto):
    caminho = tmp_path / nome
    caminho.write_text(texto, encoding="utf-8")
    return caminho


_EVOLUCAO = (
    "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
    "trades_total,taxas_acumuladas_usd\n"
    "2026-12-06T00:00:00Z,10799.2,9999.2,-0.01,bitcoin,1,0.8\n")


def test_marca_canonica_contem_frase_e_referencia_ao_portao():
    assert FRASE in MARCA_PNL_SHORT_PROVISORIO
    assert "P0.3" in MARCA_PNL_SHORT_PROVISORIO
    assert "charged as zero live" in MARCA_PNL_SHORT_PROVISORIO
    assert "settled OKX proxy" in MARCA_PNL_SHORT_PROVISORIO
    assert "backfill never advances" in MARCA_PNL_SHORT_PROVISORIO
    assert "OKX proxy" in MARCA_PNL_SHORT_PROVISORIO
    assert "not yet verified" in MARCA_PNL_SHORT_PROVISORIO
    assert "never measured" not in MARCA_PNL_SHORT_PROVISORIO
    assert "suspended" in MARCA_PNL_SHORT_PROVISORIO


def test_autoavaliacao_com_short_marca_junto_aos_numeros(tmp_path):
    hist = _escrever(
        tmp_path, "historico.csv",
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"
        "2026-12-06T00:00:00Z,bitcoin,short,100.0,30.0,ok,0.8,800.0\n")
    evol = _escrever(tmp_path, "evolucao.csv", _EVOLUCAO)
    texto = gerar_autoavaliacao(
        hist, evol, tmp_path / "autoavaliacao.md").read_text(encoding="utf-8")
    assert MARCA_PNL_SHORT_PROVISORIO in texto
    # Right next to the return/total-value numbers, not buried below.
    numeros = texto.split("## Wins")[0]
    assert MARCA_PNL_SHORT_PROVISORIO in numeros


def test_autoavaliacao_so_com_funding_tambem_marca(tmp_path):
    hist = _escrever(
        tmp_path, "historico.csv",
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"
        "2026-12-06T00:00:00Z,bitcoin,funding,0.0,0.0,not calculated,0.0,0.0\n")
    evol = _escrever(tmp_path, "evolucao.csv", _EVOLUCAO)
    texto = gerar_autoavaliacao(
        hist, evol, tmp_path / "autoavaliacao.md").read_text(encoding="utf-8")
    assert MARCA_PNL_SHORT_PROVISORIO in texto


def test_autoavaliacao_sem_short_nao_marca(tmp_path):
    hist = _escrever(
        tmp_path, "historico.csv",
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"
        "2026-12-06T00:00:00Z,cardano,compra,1.0,80.0,ok,0.6,400.0\n")
    evol = _escrever(tmp_path, "evolucao.csv", _EVOLUCAO)
    texto = gerar_autoavaliacao(
        hist, evol, tmp_path / "autoavaliacao.md").read_text(encoding="utf-8")
    assert FRASE not in texto


def test_resumo_financeiro_com_short_tem_flag_e_marca():
    historico = [{"acao": "short", "taxas_usd": "0.8"},
                 {"acao": "compra", "taxas_usd": "0.6"}]
    evolucao = [{"quando": "2026-12-06T00:00:00+00:00", "valor_total_usd": "9999.2",
                 "retorno_pct": "-0.01"}]
    r = resumir_financeiro(historico, evolucao)
    assert r["shorts"] == 1
    assert r["pnl_short_provisorio"] is True
    assert r["marca_pnl_short"] == MARCA_PNL_SHORT_PROVISORIO


def test_resumo_financeiro_sem_short_sem_marca():
    r = resumir_financeiro([{"acao": "compra", "taxas_usd": "0.6"}], [])
    assert r["shorts"] == 0
    assert r["pnl_short_provisorio"] is False
    assert r["marca_pnl_short"] == ""


def test_html_financeiro_com_short_mostra_marca(tmp_path):
    hist = _escrever(
        tmp_path, "historico.csv",
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"
        "2026-12-06T00:00:00Z,bitcoin,short,100.0,30.0,ok,0.8,800.0\n")
    evol = _escrever(tmp_path, "evolucao.csv", _EVOLUCAO)
    texto = gerar_relatorio_financeiro(
        hist, evol, tmp_path / "fin.html").read_text(encoding="utf-8")
    assert html.escape(MARCA_PNL_SHORT_PROVISORIO) in texto
    assert "Shorts: 1" in texto


def test_html_financeiro_sem_short_nao_mostra_marca(tmp_path):
    hist = _escrever(
        tmp_path, "historico.csv",
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"
        "2026-12-06T00:00:00Z,cardano,compra,1.0,80.0,ok,0.6,400.0\n")
    evol = _escrever(tmp_path, "evolucao.csv", _EVOLUCAO)
    texto = gerar_relatorio_financeiro(
        hist, evol, tmp_path / "fin.html").read_text(encoding="utf-8")
    assert FRASE not in texto


def test_backtest_sintetico_sem_short_flag_falsa():
    # controle never shorts; tese_antiga may, but new shorts are
    # suspended (P0.3) — either way the flag must be False, no mark.
    series = gerar_dados_sinteticos(
        ["bitcoin", "ethereum", "binancecoin", "solana"],
        dias=120, seed=11)
    for variante in ("controle", "tese_antiga"):
        resultado = rodar_backtest(series, variante=variante)
        assert resultado["pnl_short_provisorio"] is False
        assert resultado["marca_pnl_short"] == ""


def test_backtest_com_decisao_short_flag_verdadeira(monkeypatch):
    # The engine cannot open a short today (suspension), so the flag
    # logic is exercised by feeding one short decision through the
    # same cycle seam the backtest uses — synthetic, no network.
    chamadas = {"n": 0}

    def ciclo_com_short(*args, **kwargs):
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            return [{"quando": "t", "moeda": "bitcoin", "acao": "short",
                     "preco": 100.0, "score": 30.0, "motivo": "short",
                     "taxas_usd": 0.8, "valor_usd": 800.0}]
        return []

    monkeypatch.setattr(backtest_mod, "rodar_ciclo", ciclo_com_short)
    series = [SeriePrecos(moeda="bitcoin",
                          precos=[100.0 + i for i in range(60)])]
    resultado = rodar_backtest(series, variante="tese_antiga")
    assert resultado["pnl_short_provisorio"] is True
    assert resultado["marca_pnl_short"] == MARCA_PNL_SHORT_PROVISORIO


def _resultado_backtest(trades, flag=False):
    return {
        "capital_inicial": 10_000.0, "valor_final": 9_999.2,
        "retorno_pct": -0.01, "drawdown_max_pct": 1.0, "num_trades": len(trades),
        "pnl_short_provisorio": flag,
        "marca_pnl_short": MARCA_PNL_SHORT_PROVISORIO if flag else "",
        "trades": trades,
        "metricas": {"sharpe": 0.0, "sortino": 0.0,
                     "win_rate_pct": None, "cagr_pct": None},
    }


def test_html_relatorio_com_trade_short_mostra_marca(tmp_path):
    trades = [Trade("bitcoin", "short", 100.0, 800.0, "short opened")]
    texto = gerar_relatorio(
        [], _resultado_backtest(trades, flag=True),
        caminho=tmp_path / "rel.html").read_text(encoding="utf-8")
    assert html.escape(MARCA_PNL_SHORT_PROVISORIO) in texto
    # Even an older result dict without the flag is marked via trades.
    texto2 = gerar_relatorio(
        [], _resultado_backtest(trades, flag=False),
        caminho=tmp_path / "rel2.html").read_text(encoding="utf-8")
    assert html.escape(MARCA_PNL_SHORT_PROVISORIO) in texto2


def test_html_relatorio_sem_short_nao_mostra_marca(tmp_path):
    trades = [Trade("bitcoin", "compra", 100.0, 400.0, "buy")]
    texto = gerar_relatorio(
        [], _resultado_backtest(trades),
        caminho=tmp_path / "rel.html").read_text(encoding="utf-8")
    assert FRASE not in texto


def test_print_backtest_com_flag_mostra_marca(capsys):
    from simulador.main import _mostrar_backtest
    resultado = _resultado_backtest(
        [Trade("bitcoin", "short", 100.0, 800.0, "short")], flag=True)
    resultado.update({"sharpe": 0.0, "sortino": 0.0, "win_rate_pct": None,
                      "cagr_pct": None, "posicoes_finais": ["bitcoin"]})
    _mostrar_backtest(resultado)
    assert MARCA_PNL_SHORT_PROVISORIO in capsys.readouterr().out


def test_docs_contem_marca_e_nao_a_afirmacao_falsa_de_funding():
    # Docs wrap lines at ~72 cols; compare with whitespace normalised.
    def doc(nome):
        return " ".join((RAIZ / nome).read_text(encoding="utf-8").split())

    readme = doc("README.md")
    portao = doc("PORTAO.md")
    assert FRASE in readme
    assert FRASE in portao
    falsa = "Funding on futures shorts is modeled from the real Binance rate"
    assert falsa not in readme
    assert falsa not in portao
    # The headline number is stated to contain no short P&L, and the
    # pt-BR README / thesis report / strategy carry the same marking.
    assert "permitir_short=False" in readme
    for nome in ("README.pt-BR.md", "RELATORIO_TESE.md", "STRATEGY.md"):
        assert FRASE in doc(nome), nome
    # P0 closed on this branch; P1 still open; nothing authorises
    # real money.
    assert "P0 is CLOSED" in portao
    assert "P1 remains OPEN" in portao
