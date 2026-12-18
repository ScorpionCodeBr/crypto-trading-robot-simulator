"""Risk governor (gate P0.5, portao.py / PORTAO.md) — paper trading only.

The governor watches the wallet's total value over time (the
`state/evolucao.csv` snapshots, one per hourly cycle) and, before each
cycle's decisions:

- **Pauses new buys** when the total value has fallen more than 10%
  from its peak inside the last 24 hours. Selling, stops and
  take-profit are never paused — the governor only stops adding risk
  into a crash, it never traps a position.
- **Alerts** when the fall from the peak inside the last 72 hours
  exceeds 15%.
- **Alerts** when the total value has stayed below 85% of the initial
  capital continuously for 5 days or more.

The ruler sleeves (buy-and-hold, DCA) are exempt by design: they are
benchmarks, and pausing them would corrupt the comparison. The
exemption lives in `agente.rodar_ciclo`, which returns the ruler cycle
before any governor check.

Missing history is not invented evidence: with no snapshots inside a
window, that window reports `None` and triggers nothing. The gate
(P0) still counts missing evidence as failure — the governor simply
refuses to fabricate a drawdown it cannot measure.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from math import isfinite

from .config import Config
from .portfolio import numero_finito


def _parse_quando(texto: str) -> datetime | None:
    try:
        quando = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    if quando.tzinfo is None:
        quando = quando.replace(tzinfo=timezone.utc)
    return quando


def _drawdown_pct(pontos: list[tuple[datetime, float]], agora: datetime,
                  janela: timedelta, valor_atual: float) -> float | None:
    """Fall from the window's peak to now, in % (negative = loss).

    Returns None when the window holds no snapshot — no evidence, no
    invented number.
    """
    inicio = agora - janela
    valores = [v for q, v in pontos if inicio <= q <= agora]
    if not valores:
        return None
    pico = max(max(valores), valor_atual)
    if pico <= 0 or not isfinite(pico) or not isfinite(valor_atual):
        return None
    # NOT rounded here (2026-12-18): -10.004% rounded to -10.0
    # and the >10% pause never fired. Rounding is for the report.
    return (valor_atual - pico) / pico * 100


def _dias_abaixo_do_piso(pontos: list[tuple[datetime, float]],
                         agora: datetime, valor_atual: float,
                         piso: float) -> float:
    """Days the value has stayed continuously below `piso` up to now.

    Walks the snapshots backwards from the newest; the run breaks at
    the first snapshot at or above the floor. 0.0 when the current
    value is at or above the floor.
    """
    if valor_atual >= piso or not isfinite(valor_atual):
        return 0.0
    inicio = agora
    for quando, valor in sorted(pontos, reverse=True):
        if quando > agora:
            continue
        if valor >= piso:
            break
        inicio = quando
    return round((agora - inicio).total_seconds() / 86400, 2)


def avaliar_governador(pontos: list[tuple[datetime, float]],
                       valor_atual: float, agora: datetime,
                       config: Config) -> dict:
    """Evaluates the governor for one wallet before a cycle.

    `pontos` are (when, total value) snapshots from evolucao.csv,
    oldest first or any order. Returns a dict with `pausar_compras`,
    human-readable `alertas` and the measured numbers behind them.
    """
    # Corrupt snapshots are dropped, never compared (2026-12-18):
    # max() with a NaN is order-dependent, so one NaN snapshot
    # first in the window blinded the governor to a real -20%
    # fall, and an infinite snapshot blinded it in any order.
    # pontos_da_evolucao already filters; direct callers get the
    # same honesty here.
    pontos = [(q, v) for q, v in pontos
              if isinstance(q, datetime) and numero_finito(v)]
    if numero_finito(valor_atual):
        dd_24h = _drawdown_pct(pontos, agora, timedelta(hours=24), valor_atual)
        dd_72h = _drawdown_pct(pontos, agora, timedelta(hours=72), valor_atual)
        piso = config.capital_inicial * config.governador_capital_minimo_pct
        dias_abaixo = _dias_abaixo_do_piso(pontos, agora, valor_atual, piso)
    else:
        dd_24h = dd_72h = None
        dias_abaixo = 0.0

    pausar = (dd_24h is not None
              and dd_24h < -config.governador_drawdown_dia_pct * 100)
    alertas: list[str] = []
    if not numero_finito(valor_atual):
        # A NaN/inf wallet value compared False against every
        # limit and bought on (2026-12-18). Unknown value pauses
        # new buys, loudly; sells and stops still run.
        pausar = True
        alertas.append("risk governor: total value is not a finite number "
                       f"({valor_atual!r}) -- new buys paused this "
                       "cycle; sells/stops still run")
    if pausar and dd_24h is not None:
        alertas.append(
            f"risk governor: total value fell {dd_24h:.1f}% from its 24h "
            f"peak (limit -{config.governador_drawdown_dia_pct:.0%}) — "
            f"new buys paused this cycle; sells/stops still run")
    if dd_72h is not None and dd_72h < -config.governador_drawdown_3dias_pct * 100:
        alertas.append(
            f"risk governor alert: total value fell {dd_72h:.1f}% from its "
            f"72h peak (alert limit -{config.governador_drawdown_3dias_pct:.0%})")
    if dias_abaixo >= config.governador_dias_capital_baixo:
        alertas.append(
            f"risk governor alert: total value below "
            f"{config.governador_capital_minimo_pct:.0%} of the initial "
            f"capital for {dias_abaixo:.1f} days "
            f"(alert at {config.governador_dias_capital_baixo} days)")
    return {
        "pausar_compras": pausar,
        "alertas": alertas,
        "drawdown_24h_pct": (round(dd_24h, 2)
                             if dd_24h is not None else None),
        "drawdown_72h_pct": (round(dd_72h, 2)
                             if dd_72h is not None else None),
        "dias_abaixo_do_piso": dias_abaixo,
    }


def pontos_da_evolucao(linhas: list[dict]) -> list[tuple[datetime, float]]:
    """Extracts (when, total value) points from evolucao.csv rows."""
    pontos: list[tuple[datetime, float]] = []
    for linha in linhas:
        quando = _parse_quando(str(linha.get("quando", "")))
        if isinstance(linha.get("valor_total_usd"), bool):
            continue   # true is not a US$ 1.00 wallet
        try:
            valor = float(linha.get("valor_total_usd"))
        except (TypeError, ValueError, OverflowError):
            continue
        if quando is not None and isfinite(valor):
            pontos.append((quando, valor))
    return sorted(pontos)
