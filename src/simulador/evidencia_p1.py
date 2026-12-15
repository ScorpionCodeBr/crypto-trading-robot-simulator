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
- governor acted: a recorded "buy paused by the risk governor" row
  in the window (alerts alone do not pause anything).

Missing files yield missing evidence (None), which the gate counts
as failure. Malformed rows raise: corrupt evidence must fail loudly,
never silently shrink the sample. Paper trading only.
"""
from __future__ import annotations

import csv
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
    {"janela": "2025-04-19..2025-08-17", "retorno_pct": 5.34,
     "buy_and_hold_pct": 19.59, "dca_pct": 22.80,
     "drawdown_max_pct": 14.05, "sharpe": 0.87,
     "walk_forward_diferenca_pp": 11.81},
]

REGUAS = ("buy_and_hold", "dca")


def _parse_quando(texto: str) -> datetime:
    quando = datetime.fromisoformat(texto)
    if quando.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {texto!r}")
    return quando


def _ler_evolucao(caminho: Path) -> list[tuple[datetime, float]]:
    if not caminho.exists():
        return []
    pontos = []
    with caminho.open(newline="", encoding="utf-8") as arquivo:
        for linha in csv.DictReader(arquivo):
            pontos.append((_parse_quando(linha["quando"]),
                           float(linha["valor_total_usd"])))
    pontos.sort()
    return pontos


def _ler_historico(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    with caminho.open(newline="", encoding="utf-8") as arquivo:
        linhas = list(csv.DictReader(arquivo))
    for linha in linhas:
        linha["_quando"] = _parse_quando(linha["quando"])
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


def _pior_dia(pontos: list[tuple[datetime, float]]):
    pior = None
    for indice, (quando, valor) in enumerate(pontos):
        janela = [v for t, v in pontos[:indice]
                  if quando - timedelta(hours=24) <= t < quando]
        if janela and max(janela) > 0:
            mudanca = (valor / max(janela) - 1) * 100
            pior = mudanca if pior is None else min(pior, mudanca)
    return None if pior is None else round(pior, 4)


def coletar_tese(evolucao: Path, historico: Path,
                 inicio: datetime = INICIO_AMOSTRA_P1) -> dict:
    """P1 live evidence for one wallet (main state or one sleeve)."""
    pontos = [(t, v) for t, v in _ler_evolucao(evolucao) if t >= inicio]
    linhas = [l for l in _ler_historico(historico)
              if l["_quando"] >= inicio]
    retorno, drawdown = _retorno_e_drawdown(pontos)
    lacunas = [(b[0] - a[0]).total_seconds() / 3600
               for a, b in zip(pontos, pontos[1:])]
    tem_short = any(l["acao"] in ("short", "funding") for l in linhas)
    return {
        "inicio_amostra": inicio.isoformat(),
        "ultimo_ciclo": pontos[-1][0].isoformat() if pontos else None,
        "ciclos_na_amostra": len(pontos),
        "dias_ao_vivo": ((pontos[-1][0] - inicio).days if pontos else 0),
        "maior_lacuna_horas": round(max(lacunas), 2) if lacunas else None,
        "trades_fechados": sum(1 for l in linhas if l["acao"] == "venda"),
        "retorno_pct": retorno,
        "drawdown_max_pct": drawdown,
        "pior_dia_pct": _pior_dia(pontos),
        "governador_atuou": any(
            l["motivo"].startswith("buy paused by the risk governor")
            for l in linhas),
        "marca_pnl_short": MARCA_PNL_SHORT_PROVISORIO if tem_short else None,
    }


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
            "buy_and_hold_pct": reguas["buy_and_hold"]["retorno_pct"],
            "dca_pct": reguas["dca"]["retorno_pct"],
            "drawdown_max_pct": controle["drawdown_max_pct"],
            "pior_dia_pct": controle["pior_dia_pct"],
            "governador_atuou": controle["governador_atuou"],
        },
    }
    return {"teses": teses, "reguas": reguas,
            "avaliacao_controle": avaliar_p1(evidencias, p0_aprovado=True)
            .como_dicionario()}
