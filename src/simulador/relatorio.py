"""Relatório HTML do simulador — sem dependências externas.

Gera `results/relatorio.html` com scores, métricas, trades e avisos.
Todo texto é escapado (html.escape) para não quebrar o HTML.
"""
from __future__ import annotations

import html
from pathlib import Path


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
        "<table><tr><th>Moeda</th><th>Score</th><th>Tendência</th>"
        "<th>Momentum 7d</th><th>Volatilidade</th></tr>" + linhas + "</table>"
    )


def _tabela_trades(trades) -> str:
    if not trades:
        return "<p>Nenhum trade executado.</p>"
    linhas = "".join(
        f"<tr><td>{_esc(t.moeda)}</td><td>{_esc(t.tipo)}</td>"
        f"<td>US$ {_esc(t.preco)}</td><td>US$ {_esc(t.valor_usd)}</td>"
        f"<td>{_esc(t.motivo)}</td></tr>"
        for t in trades
    )
    return (
        "<table><tr><th>Moeda</th><th>Tipo</th><th>Preço</th>"
        "<th>Valor</th><th>Motivo</th></tr>" + linhas + "</table>"
    )


def gerar_relatorio(
    scores: list[dict],
    resultado_backtest: dict,
    walk_forward: dict | None = None,
    caminho: str | Path = "results/relatorio.html",
) -> Path:
    """Gera o relatório HTML e retorna o caminho do arquivo."""
    metricas = resultado_backtest.get("metricas", {})
    win = metricas.get("win_rate_pct")
    cagr = metricas.get("cagr_pct")
    win_txt = f"{win}%" if win is not None else "— (nenhum trade fechado)"
    cagr_txt = f"{cagr}%" if cagr is not None else "— (período menor que 1 ano)"
    wf_html = ""
    if walk_forward:
        treino = walk_forward["treino"]
        teste = walk_forward["teste"]
        wf_html = (
            "<h2>Walk-forward (treino/teste)</h2>"
            f"<p>Treino: {treino['retorno_pct']}% | Teste: {teste['retorno_pct']}% | "
            f"Diferença: {walk_forward['diferenca_retorno_pct']}%</p>"
            f"<p><strong>Aviso de overfitting:</strong> "
            f"{'SIM — teste muito pior que o treino' if walk_forward['aviso_overfitting'] else 'não detectado'}</p>"
        )
    pagina = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>Relatório — Simulador Trader (paper trading)</title>
<style>body{{font-family:sans-serif;max-width:900px;margin:2em auto;padding:0 1em}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ccc;padding:6px;text-align:left}}
.aviso{{background:#fff3cd;padding:1em;border:1px solid #e6c200}}</style></head>
<body>
<h1>Relatório — Simulador Trader</h1>
<div class="aviso"><strong>Aviso:</strong> simulação com dinheiro fictício.
Não é previsão, não é recomendação de investimento e não promete lucro.
Resultado passado não garante resultado futuro.</div>
<h2>Backtest</h2>
<p>Capital inicial: US$ {resultado_backtest['capital_inicial']:,.2f} |
Valor final: US$ {resultado_backtest['valor_final']:,.2f} |
Retorno: {resultado_backtest['retorno_pct']}%</p>
<p>Drawdown máximo: {resultado_backtest.get('drawdown_max_pct')}% |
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
