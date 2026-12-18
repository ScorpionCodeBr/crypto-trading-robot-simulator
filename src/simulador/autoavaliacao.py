"""Agent self-assessment — a report to itself.

Each cycle, the agent writes `state/autoavaliacao.md` with the current
numbers and an honest reading of the thesis: what it got right, what it
got wrong and which hypothesis failed. It is the report the agent reads
to understand itself, not a report for the user to invest by.

All with fictitious money. Not investment advice.
"""
from __future__ import annotations

import csv
import json
import math
from collections import Counter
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


# A history row is not automatically a decision.  Funding rows and
# settled-funding corrections are ledger entries written by the cycle,
# not choices the agent made; counting every row as a decision made
# the headline disagree with its own parenthesis (hidden-client audit
# of 2026-12-18: "Decisions: 5057" over parts summing to 3,765, the
# rest being funding/correction rows).  Any action outside this set
# is reported as a named ledger row, never silently folded in.
ACOES_DECISAO = ("compra", "venda", "short", "parado")


def _lista_curta(itens: list[str], teto: int = 3) -> str:
    mostrados = ", ".join(itens[:teto])
    resto = len(itens) - teto
    return mostrados + (f", and {resto} more" if resto > 0 else "")


def _linha_ciclos(historico: list[dict], evolucao: list[dict],
                  estado: dict | None = None) -> str:
    """Cycles, reconciled between the two files instead of one count.

    A cycle is a timestamp with at least one decision row (ledger rows
    share their cycle's timestamp and must not invent cycles).  When
    the files disagree the difference is named with its timestamps --
    in the live control wallet the first cycle (2026-12-06T05:55Z,
    five idle rows) ran before any evolution row was recorded, which
    is exactly why the evolution count sat one below the state counter.
    No number is adjusted to make the files agree.
    """
    ciclos = {d.get("quando") for d in historico
              if d.get("acao") in ACOES_DECISAO and d.get("quando")}
    gravados = [e.get("quando") for e in evolucao if e.get("quando")]
    conjunto = set(gravados)
    sem_evolucao = sorted(ciclos - conjunto)
    sem_historico = sorted(conjunto - ciclos)
    duplicadas = len(gravados) - len(conjunto)
    contador = (estado or {}).get("ciclos")
    contador = contador if isinstance(contador, int) and not isinstance(contador, bool) else None
    diverge_contador = contador is not None and contador != len(ciclos)
    if not (sem_evolucao or sem_historico or duplicadas or diverge_contador):
        return f"Cycles recorded: {len(evolucao)} (history and evolution agree)"
    partes = [f"{len(ciclos)} cycle(s) with decisions in the history",
              f"{len(evolucao)} evolution row(s)"]
    if sem_evolucao:
        partes.append(
            f"{len(sem_evolucao)} cycle(s) ran with no evolution row "
            f"recorded ({_lista_curta(sem_evolucao)})")
    if sem_historico:
        partes.append(
            f"{len(sem_historico)} evolution row(s) have no decision "
            f"rows in the history ({_lista_curta(sem_historico)})")
    if duplicadas:
        partes.append(f"{duplicadas} duplicated evolution timestamp(s)")
    if diverge_contador:
        # Legacy wallets carry a counter above every row they kept
        # (cycles counted before these files, or rows never written);
        # the files cannot say which, so the gap is named, not filled.
        partes.append(f"the wallet state counter says {contador}, "
                      f"{abs(contador - len(ciclos))} cycle(s) "
                      f"{'with no rows in either file' if contador > len(ciclos) else 'below the rows kept'}")
    return "Cycles, reconciled: " + "; ".join(partes)


def _ler_estado(caminho: Path) -> dict | None:
    """The wallet state next to the CSVs, or None.  Never raises: this
    report also runs inside the live cycle, and a missing or corrupt
    state file must degrade the cash line to "not verified", not end
    the cycle."""
    try:
        estado = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return estado if isinstance(estado, dict) else None


def _shorts_abertos(estado: dict | None) -> dict[str, dict]:
    posicoes = (estado or {}).get("posicoes")
    if not isinstance(posicoes, dict):
        return {}
    abertos = {}
    for moeda, pos in posicoes.items():
        if not isinstance(pos, dict):
            continue
        qtd = pos.get("qtd")
        if (isinstance(qtd, (int, float)) and not isinstance(qtd, bool)
                and math.isfinite(qtd) and qtd < 0):
            abertos[str(moeda)] = pos
    return abertos


def _ultimos_precos(historico: list[dict]) -> dict[str, tuple[str, float]]:
    """Last cycle price per coin, from decision rows only: a funding
    correction row carries a settlement price under a later timestamp
    and would silently rewind the price used here."""
    precos: dict[str, tuple[str, float]] = {}
    for d in historico:
        if d.get("acao") not in ACOES_DECISAO or not d.get("moeda"):
            continue
        preco, quando = _num(d, "preco"), d.get("quando") or ""
        if preco > 0 and math.isfinite(preco) and (
                d["moeda"] not in precos or quando >= precos[d["moeda"]][0]):
            precos[d["moeda"]] = (quando, preco)
    return precos


def _resumo_caixa(caixa: float, historico: list[dict], evolucao: list[dict],
                  estado: dict | None) -> tuple[str, float | None]:
    """(cash line, free cash or None when it cannot be verified).

    Short sale proceeds sit in cash, so gross cash above the initial
    capital is not a reserve -- it is partly money owed to buy the
    shorts back (hidden-client audit of 2026-12-18 read US$ 10,849.90
    of cash in a US$ 10,000 wallet presented as "reserve preserved").
    With the wallet state, the buyback liability at the last recorded
    cycle prices is separated out; without it, the reserve is declared
    not verified instead of comforted.
    """
    shorts = _shorts_abertos(estado)
    if estado is None or not isinstance(estado.get("posicoes"), dict):
        if any(d.get("acao") in ("short", "funding", "funding_correcao")
               for d in historico):
            return (f"Cash in USDC: US$ {caixa:,.2f} gross -- the history "
                    "has shorts/funding and no readable wallet state was "
                    "found next to the CSVs, so short sale proceeds owed "
                    "back cannot be separated from free cash", None)
        return f"Cash in USDC: US$ {caixa:,.2f}", caixa
    caixa_estado = estado.get("caixa_usd")
    if (isinstance(caixa_estado, (int, float))
            and math.isfinite(caixa_estado)
            and abs(caixa_estado - caixa) > 0.01):
        return (f"Cash in USDC: US$ {caixa:,.2f} in the evolution, but the "
                f"wallet state says US$ {caixa_estado:,.2f} -- the files "
                "are not from the same moment, so free cash is not "
                "computed from a mixture of the two", None)
    if not shorts:
        return (f"Cash in USDC: US$ {caixa:,.2f} (no open short, so none "
                "of it is sale proceeds owed back)", caixa)
    precos = _ultimos_precos(historico)
    ultimo_ciclo = evolucao[-1].get("quando") or "" if evolucao else ""
    devido = entrada = 0.0
    sem_preco, preco_velho = [], []
    for moeda, pos in shorts.items():
        qtd = abs(pos["qtd"])
        medio = pos.get("preco_medio")
        medio = medio if isinstance(medio, (int, float)) and math.isfinite(medio) else 0.0
        entrada += qtd * medio
        if moeda in precos:
            quando, preco = precos[moeda]
            if quando < ultimo_ciclo:
                preco_velho.append(moeda)
        else:
            preco = medio
            sem_preco.append(moeda)
        devido += qtd * preco
    livre = caixa - devido
    notas = ""
    if sem_preco:
        notas += (f"; no recorded price for {', '.join(sorted(sem_preco))}, "
                  "valued at entry instead")
    if preco_velho:
        notas += (f"; last recorded price of {', '.join(sorted(preco_velho))} "
                  "predates the last cycle")
    return (f"Cash in USDC: US$ {caixa:,.2f} gross, of which "
            f"US$ {devido:,.2f} is owed to buy back {len(shorts)} open "
            f"short(s) at the last recorded cycle prices (sale proceeds "
            f"at entry: US$ {entrada:,.2f}); free cash "
            f"US$ {livre:,.2f}, before buyback fees{notas}", livre)


def gerar_autoavaliacao(
    historico_path: str | Path = "state/historico.csv",
    evolucao_path: str | Path = "state/evolucao.csv",
    caminho: str | Path = "state/autoavaliacao.md",
    capital_inicial: float = 10_000.0,
    estado_path: str | Path | None = None,
) -> Path:
    historico = _ler_csv(Path(historico_path))
    evolucao = _ler_csv(Path(evolucao_path))
    compras = [d for d in historico if d.get("acao") == "compra"]
    vendas = [d for d in historico if d.get("acao") == "venda"]
    shorts = [d for d in historico if d.get("acao") == "short"]
    # Gate P0.3: any short/funding row means the return and total
    # value below contain short P&L with no funding term — mark it
    # right next to those numbers. No shorts, no mark.
    estado = _ler_estado(
        Path(estado_path) if estado_path is not None
        else Path(evolucao_path).parent / "estado.json")
    # An open short in the wallet marks the numbers too, even when the
    # history has no opening row for it (legacy positions exist).
    pnl_short_provisorio = any(
        d.get("acao") in ("short", "funding") for d in historico
    ) or bool(_shorts_abertos(estado))
    linha_marca = (f"- ⚠️ {MARCA_PNL_SHORT_PROVISORIO}\n"
                   if pnl_short_provisorio else "")
    parado = [d for d in historico if d.get("acao") == "parado"]
    taxas = sum(_num(d, "taxas_usd") for d in historico)
    valor_final = _num(evolucao[-1], "valor_total_usd") if evolucao else capital_inicial
    retorno = round((valor_final - capital_inicial) / capital_inicial * 100, 2)
    caixa = _num(evolucao[-1], "caixa_usd") if evolucao else capital_inicial
    decisoes = len(compras) + len(vendas) + len(shorts) + len(parado)
    livro = Counter(str(d.get("acao") or "(blank)") for d in historico
                    if d.get("acao") not in ACOES_DECISAO)
    linha_livro = ""
    if livro:
        detalhe = ", ".join(f"{acao}: {n}" for acao, n in sorted(livro.items()))
        linha_livro = (f"- Ledger rows, not decisions: {sum(livro.values())} "
                       f"({detalhe}) -- funding and corrections the cycle "
                       f"wrote; decisions + ledger = {len(historico)} "
                       "history rows\n")
    linha_caixa, caixa_livre = _resumo_caixa(caixa, historico, evolucao, estado)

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
    if caixa_livre is None:
        erros.append("USDC reserve NOT verified: free cash could not be "
                     "separated from short sale proceeds (see the cash "
                     "line above) -- gross cash is not a reserve.")
    elif caixa_livre < capital_inicial * 0.20:
        erros.append(f"CRITICAL ERROR: free USDC cash of US$ {caixa_livre:,.2f} "
                     "is below the 20% minimum reserve (gross cash includes "
                     "short sale proceeds owed back).")
    else:
        acertos.append(f"USDC reserve preserved: US$ {caixa_livre:,.2f} of free "
                       "cash (minimum 20% of capital; short sale proceeds "
                       "owed back are not counted).")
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

- {_linha_ciclos(historico, evolucao, estado)}
- Decisions: {decisoes} (buys: {len(compras)}, sells: {len(vendas)}, shorts: {len(shorts)}, idle: {len(parado)})
{linha_livro}- Initial capital: US$ {capital_inicial:,.2f} | Total value: US$ {valor_final:,.2f}
- Return: {retorno}% | Gain/loss: US$ {valor_final - capital_inicial:,.2f}
{linha_marca}- Accumulated fees (fictitious): US$ {taxas:,.2f}
- {linha_caixa}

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
