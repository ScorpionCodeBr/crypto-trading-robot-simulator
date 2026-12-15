"""HTML report for the simulator — no external dependencies.

Generates `results/relatorio.html` with scores, metrics, trades and warnings.
All text is escaped (html.escape) so it does not break the HTML.
"""
from __future__ import annotations

import html
from pathlib import Path

from .portao import MARCA_PNL_SHORT_PROVISORIO


def _esc(valor) -> str:
    return html.escape(str(valor))


def _tabela_scores(scores: list[dict]) -> str:
    linhas = "".join(
        f"<tr><td>{_esc(s.get('moeda'))}</td><td>{_esc(s.get('score'))}</td>"
        f"<td>{_esc(s.get('tendencia_pct'))}%</td>"
        f"<td>{_esc(s.get('momentum_7d_pct'))}%</td>"
        f"<td>{_esc(s.get('volatilidade_diaria_pct'))}%</td></tr>"
        for s in scores
    )
    return (
        "<table><tr><th>Coin</th><th>Score</th><th>Trend</th>"
        "<th>7d Momentum</th><th>Volatility</th></tr>" + linhas + "</table>"
    )


def _tabela_trades(trades) -> str:
    if not trades:
        return "<p>No trades executed.</p>"
    linhas = "".join(
        f"<tr><td>{_esc(t.moeda)}</td><td>{_esc(t.tipo)}</td>"
        f"<td>US$ {_esc(t.preco)}</td><td>US$ {_esc(t.valor_usd)}</td>"
        f"<td>{_esc(t.motivo)}</td></tr>"
        for t in trades
    )
    return (
        "<table><tr><th>Coin</th><th>Type</th><th>Price</th>"
        "<th>Value</th><th>Reason</th></tr>" + linhas + "</table>"
    )


def gerar_relatorio(
    scores: list[dict],
    resultado_backtest: dict,
    walk_forward: dict | None = None,
    caminho: str | Path = "results/relatorio.html",
) -> Path:
    """Generates the HTML report and returns the file path."""
    metricas = resultado_backtest.get("metricas", {})
    win = metricas.get("win_rate_pct")
    cagr = metricas.get("cagr_pct")
    win_txt = f"{win}%" if win is not None else "— (no closed trades)"
    cagr_txt = f"{cagr}%" if cagr is not None else "— (period shorter than 1 year)"
    # Gate P0.3: mark the return/final value when they contain
    # short P&L — via the backtest flag, a short trade in the list,
    # or either walk-forward slice (older result dicts may lack the
    # flag, so the trades are checked too).
    pnl_short_provisorio = bool(
        resultado_backtest.get("pnl_short_provisorio")
        or any(getattr(t, "tipo", None) == "short"
               for t in resultado_backtest.get("trades", []))
        or (walk_forward and (
            walk_forward.get("pnl_short_provisorio")
            or walk_forward["treino"].get("pnl_short_provisorio")
            or walk_forward["teste"].get("pnl_short_provisorio"))))
    marca_html = (f'<div class="aviso"><strong>⚠️ '
                  f'{_esc(MARCA_PNL_SHORT_PROVISORIO)}</strong></div>'
                  if pnl_short_provisorio else "")
    wf_html = ""
    if walk_forward:
        treino = walk_forward["treino"]
        teste = walk_forward["teste"]
        wf_marca = (f'<div class="aviso"><strong>⚠️ '
                    f'{_esc(MARCA_PNL_SHORT_PROVISORIO)}</strong></div>'
                    if (treino.get("pnl_short_provisorio")
                        or teste.get("pnl_short_provisorio")) else "")
        wf_html = (
            "<h2>Walk-forward (train/test)</h2>"
            f"<p>Train: {treino['retorno_pct']}% | Test: {teste['retorno_pct']}% | "
            f"Difference: {walk_forward['diferenca_retorno_pct']}%</p>"
            + wf_marca
            + f"<p><strong>Overfitting warning:</strong> "
            f"{'YES — test much worse than train' if walk_forward['aviso_overfitting'] else 'not detected'}</p>"
        )
    pagina = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Report — Trader Simulator (paper trading)</title>
<style>body{{font-family:sans-serif;max-width:900px;margin:2em auto;padding:0 1em}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ccc;padding:6px;text-align:left}}
.aviso{{background:#fff3cd;padding:1em;border:1px solid #e6c200}}</style></head>
<body>
<h1>Report — Trader Simulator</h1>
<div class="aviso"><strong>Warning:</strong> simulation with fictitious money.
Not a forecast, not investment advice, and it does not promise profit.
Past results do not guarantee future results.</div>
<h2>Backtest</h2>
<p>Initial capital: US$ {resultado_backtest['capital_inicial']:,.2f} |
Final value: US$ {resultado_backtest['valor_final']:,.2f} |
Return: {resultado_backtest['retorno_pct']}%</p>
{marca_html}
<p>Max drawdown: {resultado_backtest.get('drawdown_max_pct')}% |
Sharpe: {metricas.get('sharpe')} | Sortino: {metricas.get('sortino')} |
Win rate: {win_txt} | CAGR: {cagr_txt} |
Trades: {resultado_backtest['num_trades']}</p>
{wf_html}
<h2>Scores</h2>
{_tabela_scores(scores)}
<h2>Trades</h2>
{_tabela_trades(resultado_backtest.get('trades', []))}
</body></html>"""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(pagina, encoding="utf-8")
    return caminho
