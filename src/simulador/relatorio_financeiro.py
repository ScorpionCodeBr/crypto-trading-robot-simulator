"""Financial report from the agent's economic history.

Reads `state/historico.csv` (decisions per coin) and `state/evolucao.csv`
(snapshot per cycle: cash, total value, return, accumulated fees)
and generates `results/relatorio_financeiro.html` with:

- summary: initial/final capital, return, gain/loss, total fees
- count of buys, sells and idle cycles
- best and worst cycle (by return)
- table of the evolution over time

All with fictitious money. Not investment advice.
"""
from __future__ import annotations

import csv
import html
from pathlib import Path

from .portao import MARCA_PNL_SHORT_PROVISORIO


def _ler_csv(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    with caminho.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _num(linha: dict, campo: str) -> float:
    try:
        return float(linha.get(campo) or 0)
    except ValueError:
        return 0.0


def resumir_financeiro(historico: list[dict], evolucao: list[dict],
                       capital_inicial: float = 10_000.0) -> dict:
    compras = [d for d in historico if d.get("acao") == "compra"]
    vendas = [d for d in historico if d.get("acao") == "venda"]
    shorts = [d for d in historico if d.get("acao") == "short"]
    # Gate P0.3: a short/funding row means the final value and
    # return contain short P&L with no funding term.
    pnl_short_provisorio = any(
        d.get("acao") in ("short", "funding") for d in historico)
    taxas = sum(_num(d, "taxas_usd") for d in historico)
    valor_final = _num(evolucao[-1], "valor_total_usd") if evolucao else capital_inicial
    retorno_pct = round((valor_final - capital_inicial) / capital_inicial * 100, 2)
    melhor = max(evolucao, key=lambda e: _num(e, "retorno_pct"), default=None)
    pior = min(evolucao, key=lambda e: _num(e, "retorno_pct"), default=None)
    return {
        "ciclos": len(evolucao),
        "decisoes": len(historico),
        "compras": len(compras),
        "vendas": len(vendas),
        "shorts": len(shorts),
        "pnl_short_provisorio": pnl_short_provisorio,
        "marca_pnl_short": (MARCA_PNL_SHORT_PROVISORIO
                            if pnl_short_provisorio else ""),
        "parado": len([d for d in historico if d.get("acao") == "parado"]),
        "taxas_totais_usd": round(taxas, 2),
        "capital_inicial": capital_inicial,
        "valor_final_usd": valor_final,
        "ganho_perda_usd": round(valor_final - capital_inicial, 2),
        "retorno_pct": retorno_pct,
        "melhor_ciclo": melhor,
        "pior_ciclo": pior,
    }


def gerar_relatorio_financeiro(
    historico_path: str | Path = "state/historico.csv",
    evolucao_path: str | Path = "state/evolucao.csv",
    caminho: str | Path = "results/relatorio_financeiro.html",
    capital_inicial: float = 10_000.0,
) -> Path:
    historico = _ler_csv(Path(historico_path))
    evolucao = _ler_csv(Path(evolucao_path))
    r = resumir_financeiro(historico, evolucao, capital_inicial)

    def esc(v):
        return html.escape(str(v))

    marca_html = (f'<div class="aviso"><strong>⚠️ '
                  f'{esc(r["marca_pnl_short"])}</strong></div>'
                  if r["pnl_short_provisorio"] else "")
    linhas = "".join(
        f"<tr><td>{esc(e.get('quando'))}</td><td>US$ {esc(e.get('caixa_usd'))}</td>"
        f"<td>US$ {esc(e.get('valor_total_usd'))}</td><td>{esc(e.get('retorno_pct'))}%</td>"
        f"<td>{esc(e.get('posicoes'))}</td><td>US$ {esc(e.get('taxas_acumuladas_usd'))}</td></tr>"
        for e in evolucao
    )
    pagina = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Financial report — Simulator (paper trading)</title>
<style>body{{font-family:sans-serif;max-width:900px;margin:2em auto;padding:0 1em}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ccc;padding:6px;text-align:left}}
.aviso{{background:#fff3cd;padding:1em;border:1px solid #e6c200}}</style></head>
<body>
<h1>Financial report — Simulator</h1>
<div class="aviso"><strong>Warning:</strong> fictitious money, simulation.
Not investment advice and it does not promise profit.</div>
<h2>Summary</h2>
<p>Cycles recorded: {r['ciclos']} | Decisions: {r['decisoes']} |
Buys: {r['compras']} | Sells: {r['vendas']} | Shorts: {r['shorts']} | Idle: {r['parado']}</p>
<p>Initial capital: US$ {r['capital_inicial']:,.2f} |
Final value: US$ {r['valor_final_usd']:,.2f} |
Gain/loss: US$ {r['ganho_perda_usd']:,.2f} ({r['retorno_pct']}%)</p>
{marca_html}
<p>Total fees paid (fictitious): US$ {r['taxas_totais_usd']:,.2f}</p>
<h2>Evolution by cycle</h2>
<table><tr><th>When</th><th>Cash</th><th>Total value</th>
<th>Return</th><th>Positions</th><th>Accumulated fees</th></tr>{linhas}</table>
</body></html>"""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(pagina, encoding="utf-8")
    return caminho
