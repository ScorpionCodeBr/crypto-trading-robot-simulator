"""Mechanical regime sweep for gate P1.2 (see PORTAO.md).

Pre-registered 2026-12-15, before any new data was fetched. Both
recorded P1.2 periods turned out to be falling regimes, so the long
leg has never been tested outside a fall. This sweep is diagnostic
only: a third window cannot rescue P1.2 for the current thesis (the
second period already failed and stays recorded). Its value is to
test the long leg in a non-falling regime and inform the next thesis
version — it is not gate progress.

The rule, fixed in advance so the choice of window cannot be
cherry-picking:

- Candidate blocks are disjoint blocks of 121 closed daily closes
  immediately preceding the second recorded P1.2 period
  (2026-04-17..2026-08-15), walking backwards.
- Sweep at most 6 blocks, in that order, and no others.
- A block's regime is classified ONLY by the buy-and-hold ruler's
  net return over the traded period (same engine, same fees,
  `buy_and_hold` variant). The thesis is not run during the sweep,
  so its result cannot influence the choice.
- Select the FIRST swept block with buy-and-hold >= 0%
  (non-falling: rally/sideways); report every swept block,
  including rejected ones.
- An incomplete block (a coin missing, or a series with other than
  121 closes — a newer coin may not exist in 2024) counts as swept,
  is not selectable, and the sweep continues within the cap.
  Nothing is invented, filled, substituted or dropped to complete
  it.
- If none of the 6 is selectable, that is the result: the thesis
  is run on none of them.

This module is pure selection logic: fetching prices and running
the ruler stay with the caller, which must classify before it ever
looks at a thesis result. Paper trading only.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

# The second recorded P1.2 period starts 2026-04-17; the sweep
# walks backwards from the day before it.
FIM_PRIMEIRO_BLOCO = date(2026, 4, 16)
FECHAMENTOS_POR_BLOCO = 121
MAX_BLOCOS_VARREDOS = 6
# Non-falling means the ruler did not lose money over the period.
LIMIAR_NAO_QUEDA_PCT = 0.0


@dataclass(frozen=True)
class BlocoRegime:
    """One candidate block: 121 closed daily closes, UTC dates."""

    inicio: date
    fim: date

    @property
    def janela(self) -> str:
        return f"{self.inicio.isoformat()}..{self.fim.isoformat()}"

    @property
    def fechamentos(self) -> int:
        return (self.fim - self.inicio).days + 1


def blocos_candidatos(
        fim_primeiro: date = FIM_PRIMEIRO_BLOCO,
        fechamentos: int = FECHAMENTOS_POR_BLOCO,
        max_blocos: int = MAX_BLOCOS_VARREDOS) -> list[BlocoRegime]:
    """The candidate blocks in sweep order: disjoint, walking back.

    Each block ends the day before the previous block starts, so no
    close is shared between blocks (or with the recorded periods
    after `fim_primeiro`)."""
    if any(isinstance(v, bool) or not isinstance(v, int) or v <= 0
           for v in (fechamentos, max_blocos)):
        raise ValueError("fechamentos and max_blocos must be positive ints")
    blocos = []
    fim = fim_primeiro
    for _ in range(max_blocos):
        inicio = fim - timedelta(days=fechamentos - 1)
        blocos.append(BlocoRegime(inicio=inicio, fim=fim))
        fim = inicio - timedelta(days=1)
    return blocos


def classificar_regime(buy_and_hold_pct: float | None) -> str:
    """Regime from the ruler alone: "incompleto" (no ruler return),
    "nao_queda" (buy-and-hold >= 0%) or "queda" (below 0%)."""
    if (isinstance(buy_and_hold_pct, bool)
            or not isinstance(buy_and_hold_pct, (int, float))
            or not math.isfinite(buy_and_hold_pct)):
        # NaN read as "queda", Inf/True as a selectable non-falling
        # regime (2026-12-18 hunt): corrupt ruler = incomplete.
        return "incompleto"
    if buy_and_hold_pct >= LIMIAR_NAO_QUEDA_PCT:
        return "nao_queda"
    return "queda"


def selecionar_bloco(
        varridos: list[tuple[BlocoRegime, float | None]],
        max_blocos: int = MAX_BLOCOS_VARREDOS) -> BlocoRegime | None:
    """First non-falling block among the swept ones, or None.

    `varridos` is (block, buy-and-hold return %) in sweep order;
    None marks an incomplete block (swept, never selectable). Only
    the first `max_blocos` entries are considered — the sweep cap is
    part of the pre-registered rule, not a suggestion."""
    if isinstance(max_blocos, bool) or not isinstance(max_blocos, int) \
            or max_blocos < 0:
        # varridos[:-1] silently re-opened the pre-registered cap.
        raise ValueError("max_blocos must be a non-negative int")
    for bloco, buy_and_hold_pct in varridos[:max_blocos]:
        if classificar_regime(buy_and_hold_pct) == "nao_queda":
            return bloco
    return None
