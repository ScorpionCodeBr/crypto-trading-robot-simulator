"""Métricas de risco e desempenho do backtest.

Todas recebem uma curva de patrimônio (valor da carteira por dia) e/ou
os retornos dos trades fechados. Nenhuma métrica prevê o futuro.
"""
from __future__ import annotations

import math
import statistics

DIAS_POR_ANO = 365.0  # cripto negocia todos os dias


def _retornos_diarios(valores: list[float]) -> list[float]:
    return [
        (valores[i] - valores[i - 1]) / valores[i - 1]
        for i in range(1, len(valores))
        if valores[i - 1]
    ]


def retorno_total_pct(valores: list[float]) -> float:
    if len(valores) < 2 or not valores[0]:
        return 0.0
    return round((valores[-1] - valores[0]) / valores[0] * 100, 2)


def drawdown_maximo_pct(valores: list[float]) -> float:
    pico = 0.0
    pior = 0.0
    for valor in valores:
        pico = max(pico, valor)
        if pico:
            pior = max(pior, (pico - valor) / pico)
    return round(pior * 100, 2)


def sharpe(valores: list[float]) -> float:
    """Retorno por unidade de risco. >1 é bom, <0 é ruim. 0 se sem variação."""
    retornos = _retornos_diarios(valores)
    if len(retornos) < 2:
        return 0.0
    desvio = statistics.pstdev(retornos)
    if desvio == 0:
        return 0.0
    return round(statistics.mean(retornos) / desvio * math.sqrt(DIAS_POR_ANO), 2)


def sortino(valores: list[float]) -> float:
    """Como o Sharpe, mas só pune quedas (retornos negativos)."""
    retornos = _retornos_diarios(valores)
    if len(retornos) < 2:
        return 0.0
    negativos = [r for r in retornos if r < 0]
    if not negativos:
        return 0.0
    desvio_baixo = math.sqrt(sum(r * r for r in negativos) / len(retornos))
    if desvio_baixo == 0:
        return 0.0
    return round(statistics.mean(retornos) / desvio_baixo * math.sqrt(DIAS_POR_ANO), 2)


def win_rate_pct(retornos_trades: list[float]) -> float | None:
    """% de trades fechados com lucro. None se nenhum trade foi fechado
    (0% seria mentiroso: significaria que todos perderam)."""
    if not retornos_trades:
        return None
    vencedores = sum(1 for r in retornos_trades if r > 0)
    return round(vencedores / len(retornos_trades) * 100, 2)


def cagr_pct(valores: list[float], dias: int) -> float | None:
    """Crescimento anual composto. None se o período for menor que 1 ano:
    anualizar 90 dias de alta (ex.: 661%) seria enganoso."""
    if len(valores) < 2 or not valores[0] or dias < 365:
        return None
    anos = dias / DIAS_POR_ANO
    return round(((valores[-1] / valores[0]) ** (1 / anos) - 1) * 100, 2)


def calcular_metricas(valores: list[float], retornos_trades: list[float] | None = None) -> dict:
    """Calcula todas as métricas de uma curva de patrimônio."""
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
