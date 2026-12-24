"""Financial report from the agent's economic history.

Reads `state/historico.csv` (decisions and ledger rows per coin),
`state/evolucao.csv` (snapshot per cycle: cash, total value, return,
accumulated fees) and, when it sits next to them, `estado.json` (the
wallet), and generates `results/relatorio_financeiro.html` with:

- summary: initial/final capital, return, gain/loss, total fees
- decisions counted apart from ledger rows, cycles reconciled
  between the two files and the wallet counter
- gross cash separated from short sale proceeds owed back
- table of the evolution over time

Reconciled, never adjusted (2026-12-18, the same defect the
self-assessment fixed that day): the live control wallet printed
"Decisions: 5101" over parts summing to 3,805 -- the other 1,296 rows
are funding and funding-correction ledger entries, not choices -- and
"Cycles recorded: 330" while the history held 331 decision cycles
and the wallet counter said 331.  Ledger rows are named with their
kinds, a cycle evidenced by either file counts once, and every
disagreement between history, evolution and counter is named with
its timestamps.  Cash above the initial capital is not a reserve:
with the wallet state, what is owed to buy open shorts back is
separated from free cash; without it, free cash is declared not
verified.  The reconciliation logic is reused from
`autoavaliacao.py` so the two reports can never tell different
stories about the same files.

Who calls this: only the manual `relatorio-financeiro` CLI command.
It never runs inside the live cycle, so corrupt money numbers are
refused by name (file, field, instant) instead of printed, while a
missing or unreadable wallet state degrades to a named "not
verified" line rather than ending the report.  It reads both CSVs
whole and prints every evolution row: linear in the record, no
declared ceiling (the history is meant to grow for years, and a cap
here would one day refuse the real report), measured on the real
state in the round that wrote this.

All with fictitious money. Not investment advice.
"""
from __future__ import annotations

import csv
import html
import math
from collections import Counter
from pathlib import Path

from .autoavaliacao import (
    ACOES_DECISAO, _ler_estado, _linha_ciclos, _problema_ultima_linha,
    _recusar_saida_nos_registros, _recusar_saida_sobre_entrada,
    _resumo_caixa, _shorts_abertos)
from .portao import MARCA_PNL_SHORT_PROVISORIO


def _ler_csv(caminho: Path, colunas: tuple = ()) -> list[dict]:
    if not caminho.exists():
        return []
    try:
        with caminho.open(newline="", encoding="utf-8") as f:
            leitor = csv.DictReader(f)
            faltam = [c for c in colunas
                      if c not in (leitor.fieldnames or [])]
            if faltam:
                # A wrong or truncated header used to read as a calm
                # wallet with zero decisions and US$ 0.00 of fees
                # beside hundreds of evolution cycles, no warning
                # anywhere (hidden clients, 2026-12-18).  Only the
                # manual report names its columns; the live cycle
                # calls this without them and reads what it always
                # read.
                raise ValueError(
                    f"{caminho} is not the record it should be: its "
                    f"header lacks {', '.join(faltam)} (found: "
                    f"{', '.join(leitor.fieldnames or []) or 'nothing'}); "
                    "correct the file or the path, not the report")
            return list(leitor)
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise ValueError(
            f"the financial report could not read {caminho} as a CSV "
            f"file ({type(e).__name__}); the file looks corrupt, and "
            "inventing numbers from it would be worse than refusing"
        ) from None


def _numero(linha: dict, campo: str, arquivo: str) -> float | None:
    """A recorded number, None when the field is blank or absent, or
    a named refusal: text, infinity and not-a-number are not money,
    and the old code silently read text as zero."""
    bruto = linha.get(campo)
    if bruto is None or (isinstance(bruto, str) and not bruto.strip()):
        return None
    quando = linha.get("quando") or "a row with no timestamp"
    if isinstance(bruto, bool):
        valor = math.nan
    else:
        try:
            valor = float(bruto)
        except (TypeError, ValueError):
            raise ValueError(
                f"the financial report refuses the {arquivo}: {campo} "
                f"at {quando} is not a number; correct the record, "
                "not the report") from None
    if not math.isfinite(valor):
        raise ValueError(
            f"the financial report refuses the {arquivo}: {campo} at "
            f"{quando} is not a finite number, so it cannot be "
            "printed as money; correct the record, not the report")
    return valor


def _redondo(valor: float, casas: int = 2) -> float:
    arredondado = round(valor, casas)
    return 0.0 if arredondado == 0 else arredondado


def resumir_financeiro(historico: list[dict], evolucao: list[dict],
                       capital_inicial: float = 10_000.0,
                       estado: dict | None = None,
                       nota_estado: str = "") -> dict:
    if (isinstance(capital_inicial, bool)
            or not isinstance(capital_inicial, (int, float))
            or not math.isfinite(capital_inicial) or capital_inicial <= 0):
        raise ValueError(
            "the financial report refuses an initial capital that is "
            "not a positive finite number")
    contagem = Counter(str(d.get("acao") or "(blank)") for d in historico)
    livro = {acao: n for acao, n in sorted(contagem.items())
             if acao not in ACOES_DECISAO}
    decisoes = sum(contagem.get(a, 0) for a in ACOES_DECISAO)
    linha_livro = ""
    if livro:
        detalhe = ", ".join(f"{acao}: {n}" for acao, n in livro.items())
        linha_livro = (
            f"Ledger rows, not decisions: {sum(livro.values())} "
            f"({detalhe}) -- funding and corrections the cycle wrote; "
            f"decisions + ledger = {len(historico)} history rows")
    # A cycle evidenced by either file counts once; the reconciled
    # line names every disagreement, including a wallet counter
    # above every row kept.  Ledger rows never invent cycles.
    ciclos_historico = {d.get("quando") for d in historico
                        if d.get("acao") in ACOES_DECISAO and d.get("quando")}
    instantes_evolucao = {e.get("quando") for e in evolucao if e.get("quando")}
    # Gate P0.3: a short/funding row, or a short still open in the
    # wallet (legacy positions have no opening row), means the final
    # value and return contain short P&L with no funding term.
    pnl_short_provisorio = any(
        d.get("acao") in ("short", "funding") for d in historico
    ) or bool(_shorts_abertos(estado))
    taxas = 0.0
    for d in historico:
        taxa = _numero(d, "taxas_usd", "history") or 0.0
        if taxa < 0:
            raise ValueError(
                "the financial report refuses the history: a negative "
                f"fee at {d.get('quando') or 'a row with no timestamp'} "
                "is not a fee this simulator can pay; correct the "
                "record, not the report")
        taxas += taxa
    if not math.isfinite(taxas):
        raise ValueError(
            "the financial report refuses the history: the fees add "
            "up past every finite number, so the record is corrupt")
    # Every evolution number this report prints is validated here,
    # once, so the table can never show raw text the summary refused.
    linhas = []
    for e in evolucao:
        linha = {"quando": e.get("quando") or "",
                 "posicoes": e.get("posicoes") or ""}
        for campo in ("caixa_usd", "valor_total_usd", "retorno_pct",
                      "taxas_acumuladas_usd"):
            linha[campo] = _numero(e, campo, "evolution")
        if (linha["taxas_acumuladas_usd"] is not None
                and linha["taxas_acumuladas_usd"] < 0):
            raise ValueError(
                "the financial report refuses the evolution: negative "
                f"accumulated fees at {linha['quando'] or 'a row with no timestamp'}")
        linhas.append(linha)
    # The last row is the final state only while the file increases
    # to a unique, readable final instant: out of order, this report
    # printed an older US$ 12,000 (+20%) over a newer US$ 8,000.
    # Manual command, so corrupt order is refused by name like
    # corrupt money (the self-assessment, inside the live cycle,
    # degrades the same check to "not verified").
    problema_ordem = _problema_ultima_linha(evolucao) if evolucao else ""
    if problema_ordem:
        raise ValueError(
            f"the financial report refuses the evolution: "
            f"{problema_ordem}; correct the record, not the report")
    ultima = linhas[-1] if linhas else None
    if ultima is not None and ultima["valor_total_usd"] is None:
        raise ValueError(
            "the financial report refuses the evolution: the last row "
            f"({ultima['quando'] or 'no timestamp'}) records no total "
            "value, and a final value will not be invented for it")
    valor_final = ultima["valor_total_usd"] if ultima else capital_inicial
    retorno_pct = (valor_final - capital_inicial) / capital_inicial * 100
    if not math.isfinite(retorno_pct):
        raise ValueError(
            "the financial report refuses the evolution: the final "
            "value is so large the return is not a finite number, so "
            "the record is corrupt")
    acumuladas = ultima["taxas_acumuladas_usd"] if ultima else None
    if acumuladas is not None and abs(acumuladas - taxas) > 0.01:
        linha_taxas = (
            f"Fees do not reconcile: the history rows add up to "
            f"US$ {taxas:,.2f}, the last evolution row records "
            f"US$ {acumuladas:,.2f} accumulated -- both are shown, "
            "neither was adjusted to match the other")
    elif acumuladas is not None:
        linha_taxas = ("The history rows and the last evolution row "
                       "agree on the accumulated fees.")
    else:
        linha_taxas = ("No accumulated-fees figure was recorded to "
                       "check the history against.")
    caixa = ultima["caixa_usd"] if ultima else None
    if ultima is None:
        linha_caixa, caixa_livre = (
            "Cash: no evolution row was recorded, so there is no "
            "cash figure to separate", None)
    elif caixa is None:
        linha_caixa, caixa_livre = (
            "Cash: the last evolution row records no cash figure, so "
            "free cash is not verified", None)
    else:
        linha_caixa, caixa_livre = _resumo_caixa(
            caixa, historico, evolucao, estado)

    def _retorno(linha: dict) -> float:
        if linha["retorno_pct"] is not None:
            return linha["retorno_pct"]
        valor = linha["valor_total_usd"]
        return ((valor - capital_inicial) / capital_inicial * 100
                if valor is not None else -math.inf)

    # The table prints the recorded return, the summary computes it
    # from the value: if the record's own percentage disagrees with
    # its own money (beyond 2-decimal rounding; the live record sits
    # within 0.005 pp), both sides are named, neither adjusted.
    divergentes = [
        linha for linha in linhas
        if linha["retorno_pct"] is not None
        and linha["valor_total_usd"] is not None
        and abs(linha["retorno_pct"]
                - (linha["valor_total_usd"] - capital_inicial)
                / capital_inicial * 100) > 0.02]
    linha_retorno_registrado = ""
    if divergentes:
        d = divergentes[0]
        linha_retorno_registrado = (
            f"Recorded return does not reconcile: {len(divergentes)} "
            f"evolution row(s) carry a percentage their own total "
            f"value does not produce (first at {d['quando']}: recorded "
            f"{d['retorno_pct']:.2f}% over US$ "
            f"{d['valor_total_usd']:,.2f}); the summary above is "
            "computed from the money, the table shows the record as "
            "written, and neither was adjusted.")
    com_valor = [linha for linha in linhas
                 if linha["retorno_pct"] is not None
                 or linha["valor_total_usd"] is not None]
    return {
        # Cycles evidenced by either file; `linha_ciclos` is the
        # reconciled sentence a reader should be shown.
        "ciclos": len(ciclos_historico | instantes_evolucao),
        "linha_ciclos": _linha_ciclos(historico, evolucao, estado),
        "ciclos_historico": len(ciclos_historico),
        "linhas_evolucao": len(evolucao),
        "decisoes": decisoes,
        "linhas_livro": sum(livro.values()),
        "livro_detalhe": livro,
        "linha_livro": linha_livro,
        "compras": contagem.get("compra", 0),
        "vendas": contagem.get("venda", 0),
        "shorts": contagem.get("short", 0),
        "pnl_short_provisorio": pnl_short_provisorio,
        "marca_pnl_short": (MARCA_PNL_SHORT_PROVISORIO
                            if pnl_short_provisorio else ""),
        "parado": contagem.get("parado", 0),
        "taxas_totais_usd": _redondo(taxas),
        "linha_taxas": linha_taxas,
        "linha_retorno_registrado": linha_retorno_registrado,
        "capital_inicial": capital_inicial,
        "valor_final_usd": valor_final,
        "ganho_perda_usd": _redondo(valor_final - capital_inicial),
        "retorno_pct": _redondo(retorno_pct),
        "caixa_bruto_usd": caixa,
        "caixa_livre_usd": caixa_livre,
        "linha_caixa": linha_caixa,
        "nota_estado": nota_estado,
        "evolucao_validada": linhas,
        "melhor_ciclo": max(com_valor, key=_retorno, default=None),
        "pior_ciclo": min(com_valor, key=_retorno, default=None),
    }


def gerar_relatorio_financeiro(
    historico_path: str | Path = "state/historico.csv",
    evolucao_path: str | Path = "state/evolucao.csv",
    caminho: str | Path = "results/relatorio_financeiro.html",
    capital_inicial: float = 10_000.0,
    estado_path: str | Path | None = None,
) -> Path:
    historico_path, evolucao_path = Path(historico_path), Path(evolucao_path)
    estado_path = (Path(estado_path) if estado_path is not None
                   else evolucao_path.parent / "estado.json")
    # Before reading anything: --saida over the history, the
    # evolution or the wallet used to destroy the record at exit 0
    # (autoavaliacao._recusar_saida_sobre_entrada, 2026-12-18).
    _recusar_saida_sobre_entrada(
        caminho, (("history", historico_path),
                  ("evolution", evolucao_path),
                  ("wallet state", estado_path)), "financial report")
    _recusar_saida_nos_registros(
        caminho, evolucao_path.parent, "financial report")
    historico = _ler_csv(historico_path, ("quando", "acao"))
    evolucao = _ler_csv(evolucao_path, ("quando", "valor_total_usd"))
    estado = _ler_estado(estado_path)
    notas = []
    if not historico_path.exists():
        notas.append(f"No history file was found at {historico_path}: "
                     "the decision counts below are empty, not a "
                     "record of staying idle.")
    if not evolucao_path.exists():
        notas.append(f"No evolution file was found at {evolucao_path}: "
                     "there is no recorded value, so the final value "
                     "shown is just the initial capital.")
    if estado is None:
        notas.append(
            f"The wallet state at {estado_path} "
            + ("does not exist" if not estado_path.exists()
               else "exists but could not be read (corrupt?)")
            + ", so open positions could not be checked against it.")
    r = resumir_financeiro(historico, evolucao, capital_inicial,
                           estado=estado, nota_estado=" ".join(notas))

    def esc(v):
        return html.escape(str(v))

    def dinheiro(v):
        return "not recorded" if v is None else f"US$ {v:,.2f}"

    def percentual(v):
        return "not recorded" if v is None else f"{_redondo(v):.2f}%"

    marca_html = (f'<div class="aviso"><strong>⚠️ '
                  f'{esc(r["marca_pnl_short"])}</strong></div>'
                  if r["pnl_short_provisorio"] else "")
    notas_html = "".join(f'<div class="aviso">{esc(n)}</div>' for n in notas)
    livro_html = f"<p>{esc(r['linha_livro'])}</p>" if r["linha_livro"] else ""
    retorno_html = (f'<div class="aviso">{esc(r["linha_retorno_registrado"])}</div>'
                    if r["linha_retorno_registrado"] else "")
    linhas = "".join(
        f"<tr><td>{esc(e['quando'])}</td><td>{dinheiro(e['caixa_usd'])}</td>"
        f"<td>{dinheiro(e['valor_total_usd'])}</td>"
        f"<td>{percentual(e['retorno_pct'])}</td>"
        f"<td>{esc(e['posicoes']) or 'none'}</td>"
        f"<td>{dinheiro(e['taxas_acumuladas_usd'])}</td></tr>"
        for e in r["evolucao_validada"]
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
{notas_html}
<h2>Summary</h2>
<p>{esc(r['linha_ciclos'])}</p>
<p>Decisions: {r['decisoes']} | Buys: {r['compras']} | Sells: {r['vendas']} |
Shorts: {r['shorts']} | Idle: {r['parado']}</p>
{livro_html}
<p>Initial capital: US$ {r['capital_inicial']:,.2f} |
Final value: US$ {r['valor_final_usd']:,.2f} |
Gain/loss: US$ {r['ganho_perda_usd']:,.2f} ({r['retorno_pct']:.2f}%)</p>
{marca_html}
<p>Total fees paid (fictitious): US$ {r['taxas_totais_usd']:,.2f}.
{esc(r['linha_taxas'])}</p>
<p>{esc(r['linha_caixa'])}</p>
{retorno_html}
<h2>Evolution by cycle</h2>
<p>Cash in this table is gross cash as recorded each cycle; while a
short is open it includes sale proceeds owed back (see the cash line
above for the last cycle, separated).</p>
<table><tr><th>When</th><th>Cash (gross)</th><th>Total value</th>
<th>Return</th><th>Positions</th><th>Accumulated fees</th></tr>{linhas}</table>
</body></html>"""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(pagina, encoding="utf-8")
    return caminho
