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
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .portao import MARCA_PNL_SHORT_PROVISORIO

TESE = (
    "HYPOTHESIS UNDER TEST (not a verified relationship): coins "
    "with positive momentum, relevant volume and controlled volatility "
    "may outperform after costs. Past momentum is an entry filter, not "
    "a forecast; forward outcomes must be measured independently. "
    "The fee assumptions are the Binance-model fees documented in Config."
)


def _recusar_saida_sobre_entrada(saida, entradas, relatorio: str) -> None:
    """A report never writes over the record it reads.

    Measured 2026-12-18 (hidden clients of 0.7.7): the financial
    report with ``--saida`` pointed at its own history replaced the
    history with HTML at exit 0 -- and then re-read the wreck for
    the terminal summary, which calmly said 0 buys and US$ 0.00 of
    fees -- the same command replaced the wallet state, and the
    manual self-assessment replaced the evolution.  Resolved paths
    catch ``./`` and symlinks, ``samefile`` catches a hard link; the
    wallet state is fenced even when it does not exist yet, because
    HTML created at that path IS a corrupt wallet.  The live cycle
    always passes distinct paths, so this guard cannot end a cycle.
    """
    saida = Path(saida)
    for rotulo, entrada in entradas:
        entrada = Path(entrada)
        mesmo = saida.resolve() == entrada.resolve() or (
            saida.exists() and entrada.exists()
            and os.path.samefile(saida, entrada))
        if mesmo:
            raise ValueError(
                f"the {relatorio} refuses to write over the {rotulo} "
                f"it reads ({entrada}); --saida is a new report file, "
                "never a record of the sample. Nothing was changed")


def _recusar_saida_nos_registros(saida, estado_dir, relatorio: str,
                                 frase_saida: str = "--saida is a "
                                                    "new report file") -> None:
    """A report never writes over ANY record of the sample.

    The exact-path guard above only fences the files a given report
    reads itself.  Proven 2026-12-24 on a copy of the live state:
    ``autoavaliacao --saida state/sleeves/buy_and_hold/estado.json``
    and the same flag on the financial report replaced a sleeve
    wallet's state with report text at exit 0 -- a sleeve state is a
    record of the sample even when this report did not read it, and
    the health panel already fences the whole record area for this
    reason (2026-12-24, 0.7.17).  The fence is the wallet registry
    and the wallet state directly under ``estado_dir``, plus every
    path under its ``sleeves/`` or ``coorte_robo/`` directories; a
    report directly under ``estado_dir`` itself (the live cycle's
    own ``autoavaliacao.md``) stays legitimate.

    ``frase_saida`` names the flag and file kind being written, for
    callers that are not ``--saida`` reports (e.g. the backtest's
    ``--gravar-snapshot``); it defaults to the exact original
    wording, so every existing caller's message stays identical.
    """
    saida_res = Path(saida).resolve()
    estado_dir = Path(estado_dir)
    registros = [estado_dir / "registro_carteiras.json",
                 estado_dir / "estado.json"]
    pastas_registro = [estado_dir / "sleeves",
                       estado_dir / "coorte_robo"]
    sobre_registro = any(
        saida_res == r.resolve() for r in registros
    ) or any(
        p.resolve() in saida_res.parents for p in pastas_registro
    )
    if sobre_registro:
        raise ValueError(
            f"the {relatorio} refuses to write over a record of the "
            f"sample under {estado_dir.resolve()} (wallet registry, "
            f"wallet state, sleeves or cohort tapes); {frase_saida}, "
            "never a record of the sample. "
            "Nothing was changed")


def _ler_csv_nomeado(caminho: Path, rotulo: str) -> tuple[list[dict], str]:
    """(rows, problem).  This report runs inside the live cycle, so a
    missing or unreadable file must degrade to a named problem --
    never end the cycle (a non-UTF-8 byte raised UnicodeDecodeError
    out of here before 2026-12-18), and never read as a quiet wallet
    either: a mistyped path used to report "stayed idle, return
    0.0%, reserve preserved" about files that do not exist."""
    if not caminho.exists():
        return [], f"no {rotulo} file was found at {caminho}"
    try:
        with caminho.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f)), ""
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        return [], (f"the {rotulo} file at {caminho} could not be read "
                    f"as UTF-8 CSV ({type(e).__name__}); it looks corrupt")


def _num(linha: dict, campo: str) -> float:
    try:
        return float(linha.get(campo) or 0)
    except ValueError:
        return 0.0


def _dinheiro(linha: dict, campo: str) -> float | None:
    """A finite recorded number, or None.  Blank, text, NaN and
    infinity are not money: the old ``_num`` read text as 0.0 (a
    corrupt total became "-100.0%, CRITICAL ERROR") and passed NaN
    through (``nan < 0`` is False, so "Return so far: nan%" landed
    under Wins)."""
    bruto = linha.get(campo)
    if bruto is None or isinstance(bruto, bool) or (
            isinstance(bruto, str) and not bruto.strip()):
        return None
    try:
        valor = float(bruto)
    except (TypeError, ValueError):
        return None
    return valor if math.isfinite(valor) else None


def _instante(texto) -> datetime | None:
    """An ISO timestamp as an aware datetime, or None.  Naive stamps
    are read as UTC, as everywhere in the committed record."""
    if not isinstance(texto, str) or not texto.strip():
        return None
    try:
        quando = datetime.fromisoformat(texto.strip().replace("Z", "+00:00")
                                        if texto.strip().endswith("Z")
                                        else texto.strip())
    except ValueError:
        return None
    return quando if quando.tzinfo else quando.replace(tzinfo=timezone.utc)


def _problema_ultima_linha(evolucao: list[dict]) -> str:
    """Why the last evolution row cannot be taken as the final state,
    or "".  Rows are appended per cycle, so an unreadable timestamp,
    a later cycle sitting above the last row, or the final instant
    recorded twice means "the last row" is ambiguous -- the old code
    printed an out-of-order file's older US$ 12,000 as the current
    value over a newer US$ 8,000.  An earlier duplicated instant is
    already named by ``_linha_ciclos`` and does not cloud a unique
    final row."""
    instantes = [_instante(e.get("quando")) for e in evolucao]
    ilegiveis = sum(1 for i in instantes if i is None)
    if ilegiveis:
        return (f"{ilegiveis} evolution row(s) have no readable "
                "timestamp, so which row is the final state cannot "
                "be verified")
    if instantes[-1] != max(instantes):
        return ("the evolution is out of order (a later cycle sits "
                "above the last row), so the last row is not the "
                "final state")
    if instantes.count(instantes[-1]) > 1:
        return ("the final evolution instant is recorded more than "
                "once, so the final state is ambiguous")
    return ""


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
    # A row with no timestamp is not agreement: one blank evolution
    # row used to read "Cycles recorded: 1 (history and evolution
    # agree)" over an empty history.
    sem_instante = len(evolucao) - len(gravados)
    contador = (estado or {}).get("ciclos")
    contador = contador if isinstance(contador, int) and not isinstance(contador, bool) else None
    diverge_contador = contador is not None and contador != len(ciclos)
    if not (sem_evolucao or sem_historico or duplicadas or sem_instante
            or diverge_contador):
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
    if sem_instante:
        partes.append(f"{sem_instante} evolution row(s) with no timestamp")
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
            and not isinstance(caixa_estado, bool)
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
        medio = medio if (isinstance(medio, (int, float))
                          and not isinstance(medio, bool)
                          and math.isfinite(medio)) else 0.0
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
    if not (math.isfinite(devido) and math.isfinite(entrada)
            and math.isfinite(livre)):
        return (f"Cash in USDC: US$ {caixa:,.2f} gross -- the open "
                "shorts' buyback value is not a finite number "
                "(quantity x price overflowed), so free cash is not "
                "verified and the wallet state looks corrupt", None)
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


def _secao_coorte(state_dir: Path) -> str:
    """The simulated robot cohort, read-only, at the end of the report.

    Money, verdicts and health are the panel's fail-safe collector
    over ``relatorio_coorte`` unchanged -- never a second money
    calculation here, and no new tape validation (dated queue items
    9/16 stay dated): a cohort the existing readers cannot read is
    the collector's named section problem, so this report, which
    runs inside the live cycle, never ends the cycle and never
    guesses a number.  Verdicts and the multiple-comparison account
    are quoted in the cohort report's own Portuguese words rather
    than reinterpreted, so "too early" can never drift into a claim
    the report did not make.  Every wallet together in
    pre-registration order: no winner alone, not a ranking.  Speed,
    honestly: like the panel section and like this file's own full
    history read above, a verdict needs each wallet's whole hourly
    tape (one small line per wallet per hour, plus the report's own
    live-history reads; measured 2026-12-18 on the live record under
    shared load: ~0.04 s before this section, ~0.4-0.5 s warm and
    ~1.5 s with cold imports after it, inside an hourly cycle).
    There is no declared cap: the cost grows linearly with the
    sample, unbounded, and that limit is recorded here, not hidden
    -- if it ever bites, the fix is a bounded reader proven
    equivalent, never dropping the section in silence.
    """
    from .painel import _coletar_coorte, _pct

    c = _coletar_coorte(Path(state_dir), datetime.now(timezone.utc))
    cabeca = ("\n## Simulated robot cohort (separate sample, read-only)\n\n"
              "A new, dated sample beside the live one (ROBOT_COHORT.md): "
              "it is not P1 or P2, it does not close R02, it proves no "
              "thesis and it does not speed up the calendar. No model "
              "has proven anything yet. Fictitious money only.\n\n")
    ponteiro = ("\nFull cohort report (execution fidelity, drawdown, "
                "refusals by stage and the warned comparison with the "
                "live wallets, which is not a clean counterfactual): "
                "PYTHONPATH=src python -m simulador.relatorio_coorte\n")
    if c["nascida"] is None:
        return cabeca + f"- ⚠️ {c['problema']}.\n" + ponteiro
    if not c["nascida"]:
        return (cabeca + "- Not born yet, and no number is invented "
                f"here. The cohort report's own words: \"{c['nota']}\"\n"
                + ponteiro)
    linhas = [
        f"- COHORT TOTAL VALUE (fictitious): US$ {c['valor_total_usd']:,.2f} "
        f"of US$ {c['capital_total_usd']:,.2f} in {c['carteiras']} wallets "
        f"({c['com_ciclos']} with cycles) | net if everything closed now "
        f"US$ {c['valor_total_liquido_usd']:,.2f} | fees paid "
        f"US$ {c['taxas_pagas_usd']:,.2f} + estimated closing "
        f"US$ {c['taxa_fechamento_usd']:,.2f}",
        f"- Born {c['nascimento']} | age {c['idade_dias']} day(s) | "
        f"last cycle {c['ultimo_ciclo'] or 'none recorded yet'}"
        + ("  ⚠️ COHORT CYCLE LATE (>2.5h)" if c["ciclo_atrasado"] else "")
        + ("  ⚠️ COHORT CYCLE IN THE FUTURE (broken clock or record)"
           if c["ciclo_no_futuro"] else "")
        + f" | recorded refusals {c['recusas_total']}",
        "- All together, in pre-registration order (not a ranking, "
        "no promotion suggested, first place never appears alone). "
        "The cohort report's own multiple-comparison account: "
        f"\"{c['conta_comparacao_multipla']}\"",
    ]
    for t in c["teses"]:
        vs = ""
        if not t["regua"] and t["vs_buy_and_hold_pp"] is not None:
            vs = f" | vs buy-and-hold {t['vs_buy_and_hold_pp']:+.2f} pp"
            if t["vs_dca_pp"] is not None:
                vs += f" | vs DCA {t['vs_dca_pp']:+.2f} pp"
        linhas.append(
            f"- {t['tese']}{' (ruler)' if t['regua'] else ''}: net "
            f"US$ {t['valor_liquido_usd']:,.2f} "
            f"({_pct(t['retorno_liquido_pct'])}){vs} | fees "
            f"US$ {t['taxas_pagas_usd']:,.2f} + closing "
            f"US$ {t['taxa_fechamento_usd']:,.2f} | cycles {t['ciclos']}, "
            f"trades {t['trades']}, closed {t['fechados']}, refusals "
            f"{t['recusas']} — verdict in the cohort report's own words: "
            f"\"{t['veredito']}\"")
    saude, problemas = c["saude"], []
    if saude.get("sem_ciclos"):
        problemas.append("no cycle yet: " + ", ".join(saude["sem_ciclos"]))
    if saude.get("atrasadas"):
        problemas.append("behind the last cycle: "
                         + ", ".join(saude["atrasadas"]))
    if saude.get("replay_divergente"):
        problemas.append("⚠️ replay divergent from the record: "
                         + ", ".join(saude["replay_divergente"]))
    if saude.get("criterios_diferentes_do_codigo"):
        # The cohort report names this; dropping it here let the
        # section call the health clean while the frozen manifest
        # criteria and today's code disagreed (2026-12-18).
        problemas.append(
            "⚠️ criteria different from the code: "
            + ", ".join(saude["criterios_diferentes_do_codigo"])
            + " (the manifest's frozen criteria rule)")
    problemas += [f"⚠️ {p}" for p in saude.get("problemas", [])]
    linhas.append("- Cohort health: " + ("; ".join(problemas) if problemas
                  else "every wallet on the same cycle and replay "
                       "checking out") + ".")
    return cabeca + "\n".join(linhas) + "\n" + ponteiro


def gerar_autoavaliacao(
    historico_path: str | Path = "state/historico.csv",
    evolucao_path: str | Path = "state/evolucao.csv",
    caminho: str | Path = "state/autoavaliacao.md",
    capital_inicial: float = 10_000.0,
    estado_path: str | Path | None = None,
    state_dir: str | Path | None = None,
) -> Path:
    _caminho_estado = (Path(estado_path) if estado_path is not None
                       else Path(evolucao_path).parent / "estado.json")
    _recusar_saida_sobre_entrada(
        caminho, (("history", historico_path),
                  ("evolution", evolucao_path),
                  ("wallet state", _caminho_estado)), "self-assessment")
    _recusar_saida_nos_registros(
        caminho,
        Path(state_dir) if state_dir is not None
        else Path(evolucao_path).parent,
        "self-assessment")
    historico, problema_historico = _ler_csv_nomeado(
        Path(historico_path), "history")
    evolucao, problema_evolucao = _ler_csv_nomeado(
        Path(evolucao_path), "evolution")
    problemas = [x for x in (problema_historico, problema_evolucao) if x]
    if not historico and not problema_historico:
        problemas.append("the history file has no rows, so there is no "
                         "record of any decision -- or of staying idle")
    if not evolucao and not problema_evolucao:
        problemas.append("the evolution file has no rows, so no value, "
                         "return or cash was ever recorded")
    compras = [d for d in historico if d.get("acao") == "compra"]
    vendas = [d for d in historico if d.get("acao") == "venda"]
    shorts = [d for d in historico if d.get("acao") == "short"]
    # Gate P0.3: any short/funding row means the return and total
    # value below contain short P&L with no funding term — mark it
    # right next to those numbers. No shorts, no mark.
    estado = _ler_estado(_caminho_estado)
    # An open short in the wallet marks the numbers too, even when the
    # history has no opening row for it (legacy positions exist).
    pnl_short_provisorio = any(
        d.get("acao") in ("short", "funding") for d in historico
    ) or bool(_shorts_abertos(estado))
    linha_marca = (f"- ⚠️ {MARCA_PNL_SHORT_PROVISORIO}\n"
                   if pnl_short_provisorio else "")
    parado = [d for d in historico if d.get("acao") == "parado"]
    # Money is verified or named unverified, never repaired: this
    # file is what the agent reads to judge itself, and a corrupt
    # number read as 0/NaN/inf taught it a false lesson (see
    # _dinheiro).  The cycle still finishes either way.
    capital_ok = (isinstance(capital_inicial, (int, float))
                  and not isinstance(capital_inicial, bool)
                  and math.isfinite(capital_inicial)
                  and capital_inicial > 0)
    if not capital_ok:
        problemas.append("the initial capital handed to this report is "
                         "not a positive finite number")
    taxas, problema_taxas = 0.0, ""
    if not historico:
        taxas, problema_taxas = None, "no history rows to add up"
    else:
        for d in historico:
            bruto = d.get("taxas_usd")
            taxa = (0.0 if bruto is None or (isinstance(bruto, str)
                                             and not bruto.strip())
                    else _dinheiro(d, "taxas_usd"))
            if taxa is None or taxa < 0:
                taxas = None
                problema_taxas = (
                    "a history fee at "
                    f"{d.get('quando') or 'a row with no timestamp'} is "
                    "not a finite, non-negative number, so no fee "
                    "total is printed")
                break
            taxas += taxa
        if taxas is not None and not math.isfinite(taxas):
            taxas, problema_taxas = None, (
                "the history fees add up past every finite number")
    problema_ordem = _problema_ultima_linha(evolucao) if evolucao else ""
    if problema_ordem:
        problemas.append(problema_ordem)
    ultima = evolucao[-1] if evolucao and not problema_ordem else None
    valor_final = _dinheiro(ultima, "valor_total_usd") if ultima else None
    caixa = _dinheiro(ultima, "caixa_usd") if ultima else None
    if ultima is not None and valor_final is None:
        problemas.append(
            "the last evolution row "
            f"({ultima.get('quando')}) records no finite total value")
    if ultima is not None and caixa is None:
        problemas.append(
            "the last evolution row "
            f"({ultima.get('quando')}) records no finite cash figure")
    retorno = (round((valor_final - capital_inicial)
                     / capital_inicial * 100, 2)
               if valor_final is not None and capital_ok else None)
    if retorno is not None and not math.isfinite(retorno):
        retorno = None
        problemas.append("the recorded total value is so large the "
                         "return is not a finite number")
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
    if caixa is None:
        linha_caixa, caixa_livre = (
            "Cash in USDC: not verified (see the evidence problems "
            "above) -- no cash figure is invented here", None)
    else:
        linha_caixa, caixa_livre = _resumo_caixa(
            caixa, historico, evolucao, estado)

    acertos: list[str] = []
    erros: list[str] = []
    # Only recorded idle decisions prove staying idle: an empty,
    # missing or ledger-only history proves nothing of the kind.
    if parado and not compras and not vendas and not shorts:
        acertos.append("The agent stayed idle with no strong signal — it did not buy just to buy.")
    if compras:
        acertos.append(f"{len(compras)} buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.")
    if shorts:
        acertos.append(f"{len(shorts)} short(s) opened only on a weak score with negative 7-day momentum, no leverage.")
    # A take-profit sale is a win, not a broken thesis; only the other
    # sales (score fell, stop) count as mistakes. The thresholds vary by
    # thesis and over time, so the history's reasons are the record.
    # One linear partition: ``v not in vendas_tp`` compared every
    # sale dict against every take-profit dict -- quadratic in a
    # history meant to grow for years, inside the live cycle
    # (measured 2026-12-18: 8,000 sales cost ~1.7 s of CPU, four
    # times the 4,000-sale cost).
    vendas_tp, vendas_outras = [], []
    for v in vendas:
        (vendas_tp if "take-profit" in (v.get("motivo") or "")
         else vendas_outras).append(v)
    if vendas_tp:
        acertos.append(f"{len(vendas_tp)} sell(s) by take-profit — the target gain was reached. See the reasons in the history.")
    if vendas_outras:
        erros.append(f"{len(vendas_outras)} sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.")
    if retorno is None:
        erros.append("Return NOT verified: the evidence problems above "
                     "mean no return can be read from these files, and "
                     "none is invented -- this cycle teaches nothing "
                     "about the thesis until the record is corrected.")
    elif retorno < 0:
        erros.append(f"Negative return so far: {retorno}%. The thesis is not paying for itself in this recorded sample. Consult a current, version-matched backtest; this report does not repeat a stale historical result.")
    else:
        acertos.append(f"Return so far: {retorno}%.")
    if taxas is not None and taxas > 0 and not vendas:
        erros.append("Fees were paid and no trade has closed yet — open positions still have to earn them back.")
    if caixa_livre is None or not capital_ok:
        erros.append("USDC reserve NOT verified: free cash could not be "
                     "verified (see the cash line and the evidence "
                     "problems above) -- gross cash is not a reserve.")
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

    linhas_problemas = "".join(
        f"- ⚠️ Evidence problem: {x}.\n" for x in problemas)
    capital_txt = (f"US$ {capital_inicial:,.2f}" if capital_ok
                   else "not a positive finite number")
    valor_txt = (f"US$ {valor_final:,.2f}" if valor_final is not None
                 else "not verified")
    retorno_txt = (f"{retorno}% | Gain/loss: "
                   f"US$ {valor_final - capital_inicial:,.2f}"
                   if retorno is not None
                   else "not verified | Gain/loss: not verified")
    taxas_txt = (f"US$ {taxas:,.2f}" if taxas is not None
                 else f"not verified ({problema_taxas})")
    texto = f"""# Agent self-assessment — a report to itself

Updated at: {datetime.now(timezone.utc).isoformat()}
Fictitious money. Not investment advice.

## The thesis I am testing

{TESE}

## Numbers so far

{linhas_problemas}- {_linha_ciclos(historico, evolucao, estado)}
- Decisions: {decisoes} (buys: {len(compras)}, sells: {len(vendas)}, shorts: {len(shorts)}, idle: {len(parado)})
{linha_livro}- Initial capital: {capital_txt} | Total value: {valor_txt}
- Return: {retorno_txt}
{linha_marca}- Accumulated fees (fictitious): {taxas_txt}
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
    # The cohort is a final, separate section: everything above is
    # byte-identical to the report without it (test-checked), so the
    # live wallet's own reading never moves because a second sample
    # exists.  Default state dir: the evolution file's folder, which
    # is where the live cycle keeps state/coorte_robo/ too.
    texto += _secao_coorte(Path(state_dir) if state_dir is not None
                           else Path(evolucao_path).parent)
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto, encoding="utf-8")
    return caminho
