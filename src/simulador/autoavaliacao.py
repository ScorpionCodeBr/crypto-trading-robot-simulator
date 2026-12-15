"""Agent self-assessment — a report to itself.

Each cycle, the agent writes `state/autoavaliacao.md` with the current
numbers and an honest reading of the thesis: what it got right, what it
got wrong and which hypothesis failed. It is the report the agent reads
to understand itself, not a report for the user to invest by.

All with fictitious money. Not investment advice.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path

from .portao import MARCA_PNL_SHORT_PROVISORIO

TESE = (
    "Coins in an uptrend, with positive momentum, relevant volume "
    "and controlled volatility tend to keep rising in the short term, "
    "enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; "
    "short: 0.05% taker + 0.05% slippage)."
)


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


def gerar_autoavaliacao(
    historico_path: str | Path = "state/historico.csv",
    evolucao_path: str | Path = "state/evolucao.csv",
    caminho: str | Path = "state/autoavaliacao.md",
    capital_inicial: float = 10_000.0,
) -> Path:
    historico = _ler_csv(Path(historico_path))
    evolucao = _ler_csv(Path(evolucao_path))
    compras = [d for d in historico if d.get("acao") == "compra"]
    vendas = [d for d in historico if d.get("acao") == "venda"]
    shorts = [d for d in historico if d.get("acao") == "short"]
    # Gate P0.3: any short/funding row means the return and total
    # value below contain short P&L with no funding term — mark it
    # right next to those numbers. No shorts, no mark.
    pnl_short_provisorio = any(
        d.get("acao") in ("short", "funding") for d in historico)
    linha_marca = (f"- ⚠️ {MARCA_PNL_SHORT_PROVISORIO}\n"
                   if pnl_short_provisorio else "")
    parado = [d for d in historico if d.get("acao") == "parado"]
    taxas = sum(_num(d, "taxas_usd") for d in historico)
    valor_final = _num(evolucao[-1], "valor_total_usd") if evolucao else capital_inicial
    retorno = round((valor_final - capital_inicial) / capital_inicial * 100, 2)
    caixa = _num(evolucao[-1], "caixa_usd") if evolucao else capital_inicial

    acertos: list[str] = []
    erros: list[str] = []
    if not compras and not vendas and not shorts:
        acertos.append("The agent stayed idle with no strong signal — it did not buy just to buy.")
    if compras:
        acertos.append(f"{len(compras)} buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.")
    if shorts:
        acertos.append(f"{len(shorts)} short(s) opened only on a weak score with negative 7-day momentum, no leverage.")
    # A take-profit sale is a win, not a broken thesis; only the other
    # sales (score fell, stop) count as mistakes. The thresholds vary by
    # thesis and over time, so the history's reasons are the record.
    vendas_tp = [v for v in vendas if "take-profit" in (v.get("motivo") or "")]
    vendas_outras = [v for v in vendas if v not in vendas_tp]
    if vendas_tp:
        acertos.append(f"{len(vendas_tp)} sell(s) by take-profit — the target gain was reached. See the reasons in the history.")
    if vendas_outras:
        erros.append(f"{len(vendas_outras)} sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.")
    if retorno < 0:
        erros.append(f"Negative return so far: {retorno}%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.")
    else:
        acertos.append(f"Return so far: {retorno}%.")
    if taxas > 0 and not vendas:
        erros.append("Fees were paid and no trade has closed yet — open positions still have to earn them back.")
    if caixa < capital_inicial * 0.20:
        erros.append("CRITICAL ERROR: USDC cash below the 20% minimum reserve.")
    else:
        acertos.append(f"USDC reserve preserved: US$ {caixa:,.2f} in cash (minimum 20% of capital).")
    if not acertos:
        acertos.append("Nothing to celebrate this cycle.")
    if not erros:
        erros.append("No visible error in this cycle's numbers — which does not prove the thesis is right.")

    texto = f"""# Agent self-assessment — a report to itself

Updated at: {datetime.now(timezone.utc).isoformat()}
Fictitious money. Not investment advice.

## The thesis I am testing

{TESE}

## Numbers so far

- Cycles recorded: {len(evolucao)}
- Decisions: {len(historico)} (buys: {len(compras)}, sells: {len(vendas)}, shorts: {len(shorts)}, idle: {len(parado)})
- Initial capital: US$ {capital_inicial:,.2f} | Total value: US$ {valor_final:,.2f}
- Return: {retorno}% | Gain/loss: US$ {valor_final - capital_inicial:,.2f}
{linha_marca}- Accumulated fees (fictitious): US$ {taxas:,.2f}
- Cash in USDC: US$ {caixa:,.2f}

## Wins

{chr(10).join(f"- {a}" for a in acertos)}

## Mistakes

{chr(10).join(f"- {e}" for e in erros)}

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.
"""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto, encoding="utf-8")
    return caminho
