"""Risk and performance metrics for the backtest.

All take an equity curve (wallet value per day) and/or
the returns of closed trades. No metric predicts the future.
"""
from __future__ import annotations

import math
import statistics

DIAS_POR_ANO = 365.0  # crypto trades every day


def _exigir_finitos(valores, nome: str = "equity curve") -> None:
    # Measured 2026-12-18: one NaN crashed calcular_metricas with an
    # AttributeError inside statistics, and a NaN closed-trade return
    # counted silently as a loss in the win rate. Refuse by name.
    if any(isinstance(v, bool) or not isinstance(v, (int, float))
           or not math.isfinite(v) for v in valores):
        raise ValueError(f"non-finite/non-numeric value in {nome}")


def _retornos_diarios(valores: list[float]) -> list[float]:
    _exigir_finitos(valores)
    return [
        (valores[i] - valores[i - 1]) / valores[i - 1]
        for i in range(1, len(valores))
        if valores[i - 1]
    ]


def retorno_total_pct(valores: list[float]) -> float:
    _exigir_finitos(valores)
    if len(valores) < 2 or not valores[0]:
        return 0.0
    return round((valores[-1] - valores[0]) / valores[0] * 100, 2)


def drawdown_maximo_pct(valores: list[float]) -> float:
    _exigir_finitos(valores)
    pico = 0.0
    pior = 0.0
    for valor in valores:
        pico = max(pico, valor)
        if pico:
            pior = max(pior, (pico - valor) / pico)
    return round(pior * 100, 2)


def sharpe(valores: list[float]) -> float | None:
    """Return per unit of risk. >1 is good, <0 is bad. None when the
    ratio is undefined (a curve moving by the exact same fraction
    every day has zero measured risk -- 0.0 would read as "bad");
    0.0 only for a genuinely flat curve."""
    retornos = _retornos_diarios(valores)
    if len(retornos) < 2:
        return 0.0
    desvio = statistics.pstdev(retornos)
    if desvio == 0:
        return 0.0 if statistics.mean(retornos) == 0 else None
    return round(statistics.mean(retornos) / desvio * math.sqrt(DIAS_POR_ANO), 2)


def sortino(valores: list[float]) -> float | None:
    """Like Sharpe, but only penalises drops (negative returns).
    None when nothing ever dropped and the curve rose: downside risk
    was not measured, and the old 0.0 made the best possible curve
    indistinguishable from a bad one (measured 2026-12-18)."""
    retornos = _retornos_diarios(valores)
    if len(retornos) < 2:
        return 0.0
    negativos = [r for r in retornos if r < 0]
    if not negativos:
        return None if statistics.mean(retornos) > 0 else 0.0
    desvio_baixo = math.sqrt(sum(r * r for r in negativos) / len(retornos))
    if desvio_baixo == 0:
        return 0.0
    return round(statistics.mean(retornos) / desvio_baixo * math.sqrt(DIAS_POR_ANO), 2)


def win_rate_pct(retornos_trades: list[float]) -> float | None:
    """% of closed trades with profit. None if no trade was closed
    (0% would be a lie: it would mean all of them lost)."""
    _exigir_finitos(retornos_trades, "closed-trade returns")
    if not retornos_trades:
        return None
    vencedores = sum(1 for r in retornos_trades if r > 0)
    return round(vencedores / len(retornos_trades) * 100, 2)


def cagr_pct(valores: list[float], dias: int) -> float | None:
    """Compound annual growth. None if the period is shorter than 1 year:
    annualising 90 days of gains (e.g. 661%) would be misleading.
    None too for a negative final value: no real compound rate reaches
    it (the old code raised TypeError on a complex root)."""
    _exigir_finitos(valores)
    if len(valores) < 2 or not valores[0] or dias < 365 or valores[-1] < 0:
        return None
    anos = dias / DIAS_POR_ANO
    return round(((valores[-1] / valores[0]) ** (1 / anos) - 1) * 100, 2)


def calcular_metricas(valores: list[float], retornos_trades: list[float] | None = None) -> dict:
    """Calculates all metrics for an equity curve."""
    dias = max(len(valores) - 1, 0)
    return {
        "retorno_total_pct": retorno_total_pct(valores),
        "drawdown_maximo_pct": drawdown_maximo_pct(valores),
        "sharpe": sharpe(valores),
        "sortino": sortino(valores),
        "win_rate_pct": win_rate_pct(retornos_trades or []),
        "cagr_pct": cagr_pct(valores, dias),
        "dias": dias,
    }
