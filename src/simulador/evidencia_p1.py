"""Live-evidence collector for gate P1 (see PORTAO.md).

`portao.avaliar_p1` judges evidence; this module collects that evidence
mechanically from the committed state files, so the P1 verdict in 30+
days is computed from the record, never asserted from memory.

Sample clock: P1.1 requires live days "with the corrected engine".
P0 closed on 2026-12-15 (commit 3c03322, 19:16 UTC); cycles and
closed trades before that instant ran under the uncorrected engine
and do not count toward the sample. They stay in the history — they
are simply not P1 evidence.

Definitions (fixed here, before the sample completes):
- live days: whole 24h periods between the sample start and the
  latest recorded cycle in `evolucao.csv`. If the agent stops, the
  latest cycle stops advancing, so silence cannot inflate the count.
  The largest gap between consecutive recorded cycles is reported
  alongside, so a broken sample is visible, not averaged away.
- closed trades: `historico.csv` rows with acao="venda" at or after
  the sample start (a venda closes the whole position: signal sell,
  take-profit, stop, or short close).
- live return / drawdown / worst day: from the first recorded cycle
  at or after the sample start (the baseline) to the latest. Worst
  day is the worst change versus the highest value in the preceding
  24h of recorded cycles. The buy-and-hold and DCA rulers are read
  over the same window from their sleeves.
- governor acted: for P1.3 a pause must belong to the loss it is
  meant to answer — every recorded cycle more than 10% below its
  preceding-24h peak needs a "buy paused by the risk governor" row
  between 24h before and 4h after it (the governor judges the
  previous snapshots, so its pause lands in the same or the next
  cycles). A pause in some other week no longer covers a crash.
  Alerts alone do not pause anything. Uncovered losses are listed.
- a wallet that started after the sample start (the regime-exit
  candidate sleeve) also reports its first recorded cycle and whole
  days since it: the candidate's registered clock starts at its own
  first live cycle, not at the P0 closure.
- the diagnostic rally block is reported but never fed to the gate:
  PORTAO.md registered it as unable to rescue P1.2, and a diagnostic
  must not block a thesis either.

Missing files yield missing evidence (None), which the gate counts
as failure. Malformed rows raise: corrupt evidence must fail loudly,
never silently shrink the sample. Paper trading only.
"""
from __future__ import annotations

import bisect
import csv
import math
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

from simulador.portao import MARCA_PNL_SHORT_PROVISORIO, avaliar_p1

# P0 closure instant (commit 3c03322). The first cycle under the
# fully corrected engine ran at 19:47 UTC that day.
INICIO_AMOSTRA_P1 = datetime(2026, 12, 15, 19, 16, 22,
                             tzinfo=timezone.utc)

# P1.2 periods as recorded in PORTAO.md on 2026-12-15 (controle-v2,
# unified engine, no short P&L). Transcribed, not recomputed here:
# the snapshots under data/recorded/ re-run them exactly. The second
# period fails the positive-return and Sharpe conditions, so P1.2
# is NOT met; adding windows until one passes would be cherry-picking.
# The third period is the pre-registered diagnostic regime sweep
# (regime_p1.py): the first non-falling block walking backwards,
# chosen by the buy-and-hold ruler alone before the thesis ran. It
# cannot rescue P1.2 — and it fails the ruler conditions anyway
# (+5.34% vs buy-and-hold +19.59% / DCA +22.80% in a rally).
PERIODOS_P1_2_REGISTRADOS = [
    {"janela": "2026-08-16..2026-12-14", "retorno_pct": 5.82,
     "buy_and_hold_pct": -28.77, "dca_pct": -32.29,
     "drawdown_max_pct": 7.88, "sharpe": 1.48,
     "walk_forward_diferenca_pp": -7.49},
    {"janela": "2026-04-17..2026-08-15", "retorno_pct": -3.66,
     "buy_and_hold_pct": -16.57, "dca_pct": -7.81,
     "drawdown_max_pct": 6.0, "sharpe": -1.27,
     "walk_forward_diferenca_pp": -2.85},
]
# Diagnostic only (see above): reported alongside, never gate input.
PERIODO_DIAGNOSTICO_REGISTRADO = {
    "janela": "2025-04-19..2025-08-17", "retorno_pct": 5.34,
    "buy_and_hold_pct": 19.59, "dca_pct": 22.80,
    "drawdown_max_pct": 14.05, "sharpe": 0.87,
    "walk_forward_diferenca_pp": 11.81,
    "nota": "pre-registered diagnostic regime sweep; cannot rescue "
            "P1.2 and does not block it (PORTAO.md)"}

REGUAS = ("buy_and_hold", "dca")


def _parse_quando(texto: str) -> datetime:
    quando = datetime.fromisoformat(texto)
    if quando.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {texto!r}")
    return quando


def _finito(texto, campo, caminho):
    try:
        valor = float(texto)
    except (TypeError, ValueError):
        raise ValueError(f"corrupt {campo} in {caminho}: {texto!r}") from None
    if not math.isfinite(valor):
        # float("nan")/("inf") parse fine and then win every gate
        # comparison by losing it (2026-12-18 hunt).
        raise ValueError(f"non-finite {campo} in {caminho}: {texto!r}")
    return valor


def _ler_evolucao(caminho: Path) -> list[tuple[datetime, float]]:
    if not caminho.exists():
        return []
    por_instante = {}
    with caminho.open(newline="", encoding="utf-8") as arquivo:
        for linha in csv.DictReader(arquivo):
            if not linha.get("quando"):
                raise ValueError(f"truncated evolution row in {caminho}")
            quando = _parse_quando(linha["quando"])
            valor = _finito(linha.get("valor_total_usd"),
                            "valor_total_usd", caminho)
            if por_instante.setdefault(quando, valor) != valor:
                # Two values at one instant: sorting used to keep the
                # larger one last, so a duplicated final cycle could
                # pick its own return. Exact retries dedupe.
                raise ValueError(
                    f"conflicting evolution values at {quando} in {caminho}")
    return sorted(por_instante.items())


def _ler_historico(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    with caminho.open(newline="", encoding="utf-8") as arquivo:
        brutas = list(csv.DictReader(arquivo))
    linhas, vistas = [], set()
    for linha in brutas:
        # An exact retry of a "venda" row used to count as another
        # closed trade toward the 30-trade floor.
        chave = tuple(sorted((k, v) for k, v in linha.items() if k))
        if chave in vistas:
            continue
        vistas.add(chave)
        if not linha.get("quando") or linha.get("acao") is None \
                or linha.get("motivo") is None:
            raise ValueError(f"truncated history row in {caminho}: {linha!r}")
        for campo in ("preco", "taxas_usd", "valor_usd"):
            if linha.get(campo) not in (None, ""):
                _finito(linha[campo], campo, caminho)
        linha["_quando"] = _parse_quando(linha["quando"])
        linhas.append(linha)
    return linhas


def _retorno_e_drawdown(pontos: list[tuple[datetime, float]]):
    if len(pontos) < 2 or pontos[0][1] <= 0:
        return None, None
    retorno = (pontos[-1][1] / pontos[0][1] - 1) * 100
    pico = pontos[0][1]
    drawdown = 0.0
    for _, valor in pontos:
        pico = max(pico, valor)
        if pico > 0:
            drawdown = max(drawdown, (1 - valor / pico) * 100)
    return round(retorno, 4), round(drawdown, 4)


def _picos_24h_anteriores(pontos):
    """For each point, the max value among EARLIER points in
    [t-24h, t) -- or None. One sliding pass, not one rescan per point.

    Speed is quality (2026-12-18, SPEED.md): the previous version
    rebuilt that window from ``pontos[:indice]`` for every point,
    in both callers, for every wallet in the panel -- quadratic in
    the sample. Measured on a shared VM (a ceiling): 720 hourly
    points 1.2s + 1.9s, 2,160 points 10.4s + 13.3s, 4,380 points
    46.4s + 32.3s, per wallet; a one-year hourly sample would have
    made the panel take hours. A monotone deque keeps the window
    maximum in amortised O(1) per point.

    Exact equivalence, test-checked against the brute-force window
    (tests/test_rapidez_2026_12_18.py), including duplicate
    timestamps (a point never sees its own instant: earlier points
    are admitted only while strictly before ``t``), gaps, unsorted
    input (which keeps the original brute force, because index
    order is part of its meaning) and non-positive values. The
    only live caller passes ``_ler_evolucao`` output, which is
    sorted. No decision, fee or state reads this: it is evidence
    arithmetic over the committed record, and the numbers are the
    same numbers.
    """
    if any(pontos[i][0] > pontos[i + 1][0]
           for i in range(len(pontos) - 1)):
        return [max((v for t, v in pontos[:i]
                     if q - timedelta(hours=24) <= t < q), default=None)
                for i, (q, _v) in enumerate(pontos)]
    picos, janela, admitidos = [], deque(), 0
    for indice, (quando, _valor) in enumerate(pontos):
        while admitidos < indice and pontos[admitidos][0] < quando:
            t, v = pontos[admitidos]
            while janela and janela[-1][1] <= v:
                janela.pop()
            janela.append((t, v))
            admitidos += 1
        inicio = quando - timedelta(hours=24)
        while janela and janela[0][0] < inicio:
            janela.popleft()
        picos.append(janela[0][1] if janela else None)
    return picos


def _pior_dia(pontos: list[tuple[datetime, float]]):
    pior = None
    for (quando, valor), pico in zip(pontos, _picos_24h_anteriores(pontos), strict=True):
        if pico is not None and pico > 0:
            mudanca = (valor / pico - 1) * 100
            pior = mudanca if pior is None else min(pior, mudanca)
    return None if pior is None else round(pior, 4)


def _perdas_sem_pausa(pontos, pausas, limite_pct=10.0):
    """Recorded cycles >limite below the preceding-24h peak with no
    governor pause in [t-24h, t+4h]."""
    ordenadas = sorted(pausas)  # existence in an interval: order-free
    descobertas = []
    for (quando, valor), pico in zip(pontos, _picos_24h_anteriores(pontos), strict=True):
        if pico is None or pico <= 0:
            continue
        mudanca = (valor / pico - 1) * 100
        if mudanca >= -limite_pct:
            continue
        i = bisect.bisect_left(ordenadas, quando - timedelta(hours=24))
        if i < len(ordenadas) and ordenadas[i] <= quando + timedelta(hours=4):
            continue
        descobertas.append({"quando": quando.isoformat(),
                            "mudanca_24h_pct": round(mudanca, 4)})
    return descobertas


def coletar_tese(evolucao: Path, historico: Path,
                 inicio: datetime = INICIO_AMOSTRA_P1) -> dict:
    """P1 live evidence for one wallet (main state or one sleeve)."""
    pontos = [(t, v) for t, v in _ler_evolucao(evolucao) if t >= inicio]
    linhas = [l for l in _ler_historico(historico)
              if l["_quando"] >= inicio]
    retorno, drawdown = _retorno_e_drawdown(pontos)
    lacunas = [(b[0] - a[0]).total_seconds() / 3600
               for a, b in zip(pontos, pontos[1:], strict=False)]
    tem_short = any(l["acao"] in ("short", "funding") for l in linhas)
    pausas = [l["_quando"] for l in linhas
              if l["motivo"].startswith("buy paused by the risk governor")]
    descobertas = _perdas_sem_pausa(pontos, pausas)
    pior = _pior_dia(pontos)
    return {
        "inicio_amostra": inicio.isoformat(),
        "ultimo_ciclo": pontos[-1][0].isoformat() if pontos else None,
        "ciclos_na_amostra": len(pontos),
        "dias_ao_vivo": ((pontos[-1][0] - inicio).days if pontos else 0),
        "maior_lacuna_horas": round(max(lacunas), 2) if lacunas else None,
        "trades_fechados": sum(1 for l in linhas if l["acao"] == "venda"),
        "retorno_pct": retorno,
        "drawdown_max_pct": drawdown,
        "pior_dia_pct": pior,
        # P1.3 sense: every >10% recorded loss was answered by a pause
        # belonging to it. With no such loss this reports whether the
        # governor ever paused (the gate does not need it then).
        "governador_atuou": ((not descobertas)
                             if (pior is not None and pior < -10.0)
                             else bool(pausas)),
        "pausas_governador": len(pausas),
        "perdas_acima_10_sem_pausa": descobertas,
        "primeiro_ciclo": pontos[0][0].isoformat() if pontos else None,
        "dias_desde_primeiro_ciclo": (
            (pontos[-1][0] - pontos[0][0]).days if pontos else 0),
        "marca_pnl_short": MARCA_PNL_SHORT_PROVISORIO if tem_short else None,
    }


def _mesma_janela(a: dict, b: dict) -> bool:
    """Same first AND last recorded cycle. Each wallet used to be
    measured from its own first cycle to its own last, so a ruler
    missing the early/late cycles was compared over another window
    while the gate called it the same period (2026-12-18 hunt)."""
    return (a["primeiro_ciclo"] is not None
            and a["primeiro_ciclo"] == b["primeiro_ciclo"]
            and a["ultimo_ciclo"] == b["ultimo_ciclo"])


def coletar_evidencia_p1(state_dir: Path = Path("state"),
                         inicio: datetime = INICIO_AMOSTRA_P1) -> dict:
    """Evidence for every thesis wallet plus the two rulers, and the
    gate verdict for the control thesis (main wallet). P0 is closed
    (PORTAO.md, 2026-12-15); P1 stays open until the sample, the
    two-regime backtest and live consistency all pass."""
    teses = {"controle": coletar_tese(state_dir / "evolucao.csv",
                                      state_dir / "historico.csv", inicio)}
    sleeves = state_dir / "sleeves"
    if sleeves.is_dir():
        for pasta in sorted(p for p in sleeves.iterdir() if p.is_dir()):
            if pasta.name not in REGUAS:
                teses[pasta.name] = coletar_tese(
                    pasta / "evolucao.csv", pasta / "historico.csv", inicio)
    reguas = {nome: coletar_tese(sleeves / nome / "evolucao.csv",
                                 sleeves / nome / "historico.csv", inicio)
              for nome in REGUAS}
    controle = teses["controle"]
    evidencias = {
        "dias_ao_vivo": controle["dias_ao_vivo"],
        "trades_fechados": controle["trades_fechados"],
        "periodos_backtest": PERIODOS_P1_2_REGISTRADOS,
        "ao_vivo": {
            "retorno_pct": controle["retorno_pct"],
            # A ruler on another window is missing evidence to the
            # gate (its own numbers stay reported in "reguas").
            "buy_and_hold_pct": (reguas["buy_and_hold"]["retorno_pct"]
                                 if _mesma_janela(controle, reguas["buy_and_hold"])
                                 else None),
            "dca_pct": (reguas["dca"]["retorno_pct"]
                        if _mesma_janela(controle, reguas["dca"]) else None),
            "drawdown_max_pct": controle["drawdown_max_pct"],
            "pior_dia_pct": controle["pior_dia_pct"],
            "governador_atuou": controle["governador_atuou"],
        },
    }
    return {"teses": teses, "reguas": reguas,
            "diagnostico_fora_do_portao": PERIODO_DIAGNOSTICO_REGISTRADO,
            "comparacao_candidato": _comparacao_candidato(state_dir),
            "avaliacao_controle": avaliar_p1(evidencias, p0_aprovado=True)
            .como_dicionario()}


CANDIDATO = "controle_saida_regime_candidato"


def _comparacao_candidato(state_dir: Path):
    """Registered live comparison (PORTAO.md, 2026-12-15), mechanically.

    Clock from the candidate sleeve's OWN first live cycle; judged only
    after >= 30 live days AND >= 30 closed trades — before that floor
    no success or failure is declared, whatever the interim numbers.
    Candidate, both rulers and the current thesis are measured over the
    identical window (the candidate's). Meeting all three only makes it
    eligible to be considered under the swap rule; it adopts nothing.
    """
    pasta = state_dir / "sleeves" / CANDIDATO
    pontos = _ler_evolucao(pasta / "evolucao.csv")
    if not pontos:
        return None
    inicio = pontos[0][0]
    candidato = coletar_tese(pasta / "evolucao.csv",
                             pasta / "historico.csv", inicio)
    outros = {
        "controle": coletar_tese(state_dir / "evolucao.csv",
                                 state_dir / "historico.csv", inicio),
        **{nome: coletar_tese(state_dir / "sleeves" / nome / "evolucao.csv",
                              state_dir / "sleeves" / nome / "historico.csv",
                              inicio) for nome in REGUAS}}
    dias = candidato["dias_desde_primeiro_ciclo"]
    piso = dias >= 30 and candidato["trades_fechados"] >= 30
    retornos = {nome: (t["retorno_pct"] if _mesma_janela(candidato, t)
                       else None)
                for nome, t in outros.items()}
    veredito = None
    if piso and candidato["retorno_pct"] is not None \
            and all(r is not None for r in retornos.values()):
        # Missing/misaligned ruler = no verdict, never a declared
        # success or failure.
        veredito = all(candidato["retorno_pct"] > r
                       for r in retornos.values())
    return {
        "primeiro_ciclo": candidato["primeiro_ciclo"],
        "dias_ao_vivo": dias,
        "trades_fechados": candidato["trades_fechados"],
        "piso_atingido": piso,
        "retorno_candidato_pct": candidato["retorno_pct"],
        "retornos_mesma_janela_pct": retornos,
        "sucesso_registrado": veredito,
        "nota": ("before >=30 days and >=30 closed trades no success or "
                 "failure is declared" if not piso else
                 "all three beaten = eligible to be considered under the "
                 "swap rule, never adopted by this collector"),
    }
