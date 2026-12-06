"""Relatório financeiro a partir do histórico econômico do agente.

Lê `state/historico.csv` (decisões por moeda) e `state/evolucao.csv`
(snapshot por ciclo: caixa, valor total, retorno, taxas acumuladas)
e gera `results/relatorio_financeiro.html` com:

- resumo: capital inicial/final, retorno, ganho/perda, taxas totais
- contagem de compras, vendas e ciclos parado
- melhor e pior ciclo (por retorno)
- tabela da evolução ao longo do tempo

Tudo com dinheiro fictício. Não é recomendação de investimento.
"""
from __future__ import annotations

import csv
import html
from pathlib import Path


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

    linhas = "".join(
        f"<tr><td>{esc(e.get('quando'))}</td><td>US$ {esc(e.get('caixa_usd'))}</td>"
        f"<td>US$ {esc(e.get('valor_total_usd'))}</td><td>{esc(e.get('retorno_pct'))}%</td>"
        f"<td>{esc(e.get('posicoes'))}</td><td>US$ {esc(e.get('taxas_acumuladas_usd'))}</td></tr>"
        for e in evolucao
    )
    pagina = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>Relatório financeiro — Simulador (paper trading)</title>
<style>body{{font-family:sans-serif;max-width:900px;margin:2em auto;padding:0 1em}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ccc;padding:6px;text-align:left}}
.aviso{{background:#fff3cd;padding:1em;border:1px solid #e6c200}}</style></head>
<body>
<h1>Relatório financeiro — Simulador</h1>
<div class="aviso"><strong>Aviso:</strong> dinheiro fictício, simulação.
Não é recomendação de investimento e não promete lucro.</div>
<h2>Resumo</h2>
<p>Ciclos registrados: {r['ciclos']} | Decisões: {r['decisoes']} |
Compras: {r['compras']} | Vendas: {r['vendas']} | Parado: {r['parado']}</p>
<p>Capital inicial: US$ {r['capital_inicial']:,.2f} |
Valor final: US$ {r['valor_final_usd']:,.2f} |
Ganho/perda: US$ {r['ganho_perda_usd']:,.2f} ({r['retorno_pct']}%)</p>
<p>Taxas totais pagas (fictícias): US$ {r['taxas_totais_usd']:,.2f}</p>
<h2>Evolução por ciclo</h2>
<table><tr><th>Quando</th><th>Caixa</th><th>Valor total</th>
<th>Retorno</th><th>Posições</th><th>Taxas acumuladas</th></tr>{linhas}</table>
</body></html>"""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(pagina, encoding="utf-8")
    return caminho
