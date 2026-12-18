"""Score for each coin, from 0 to 100 — version 2.

Weights (also documented in STRATEGY.md):
- Trend: 25 pts — current price vs. the average of the last 30 days.
- Momentum: 25 pts — change over the last 7 days, capped at ±20%
  so as not to reward an absurd pump.
- Volume: 15 pts — 24h volume (when provided). Without volume,
  it is worth 7.5 (neutral), so as not to punish coins with no volume data.
- Volatility: 20 pts — less volatility = more points.
- Stability: 15 pts — fewer sharp drops in the last 30 days.
- Liquidity: adjustment of -10 to +5 pts (when provided). Liquidity
  below US$ 10,000 takes 10 points off — an illiquid token is risky.

This does NOT predict the future. It is just a way to rank candidates and discuss
the rule in public. A high score in the past does not guarantee profit.
"""
from __future__ import annotations

import math
import statistics

from .data import SeriePrecos
from .portfolio import numero_finito, preco_valido

# Weights in points (they add up to 100, not counting the liquidity adjustment).
PESOS = {
    "tendencia": 25.0,
    "momentum": 25.0,
    "volume": 15.0,
    "volatilidade": 20.0,
    "estabilidade": 15.0,
}


def _retorno(precos: list[float], dias: int) -> float:
    if len(precos) <= dias:
        return 0.0
    antigo = precos[-dias - 1]
    return (precos[-1] - antigo) / antigo if antigo else 0.0


def _pontos_volume(volume_24h: float | None) -> float:
    if volume_24h is None:
        return PESOS["volume"] / 2  # neutral
    if volume_24h >= 1_000_000:
        return 15.0
    if volume_24h >= 100_000:
        return 12.0
    if volume_24h >= 10_000:
        return 9.0
    if volume_24h >= 1_000:
        return 6.0
    return 3.0


def _ajuste_liquidez(liquidez_usd: float | None) -> float:
    if liquidez_usd is None:
        return 0.0
    if liquidez_usd >= 1_000_000:
        return 5.0
    if liquidez_usd >= 100_000:
        return 3.0
    if liquidez_usd >= 10_000:
        return 0.0
    return -10.0


def pontuar(
    serie: SeriePrecos,  # precos = closed daily closes only (P0.2);
    # the open day's live price (preco_atual) is never scored
    volume_24h: float | None = None,
    liquidez_usd: float | None = None,
) -> dict:
    precos = serie.precos
    if not isinstance(precos, (list, tuple)) or len(precos) < 31:
        return {"moeda": serie.moeda, "score": 0.0, "motivo": "too little data (<31 days)"}
    # Corrupt history refuses by name (measured 2026-12-18): one
    # NaN/inf close crashed the whole cycle inside statistics, a
    # zero close raised ZeroDivisionError, and an all-negative or
    # all-True series scored 67.5 -- above several theses' buy
    # floors. Infinite volume/liquidity collected the maximum
    # bonus. Score 0.0 is the existing "not scored" sentinel the
    # agent already skips; valid series score exactly as before.
    if not all(preco_valido(p) for p in precos):
        return {"moeda": serie.moeda, "score": 0.0,
                "motivo": "corrupt price history (NaN/inf/zero/"
                          "negative/boolean/text close); not scored"}
    for _nome, _valor in (("volume_24h", volume_24h),
                          ("liquidez_usd", liquidez_usd)):
        if _valor is not None and not (numero_finito(_valor)
                                       and _valor >= 0):
            return {"moeda": serie.moeda, "score": 0.0,
                    "motivo": f"corrupt {_nome} ({_valor!r:.40}); "
                              "not scored"}

    media30 = statistics.mean(precos[-30:])
    tendencia = (precos[-1] - media30) / media30  # >0 = above the average
    momentum7 = _retorno(precos, 7)
    retornos = [(precos[i] - precos[i - 1]) / precos[i - 1] for i in range(1, len(precos))]
    if not (math.isfinite(tendencia) and math.isfinite(momentum7)
            and all(math.isfinite(r) for r in retornos)):
        # Each close finite, the ratio not (1e-308 -> 1e308 crashed
        # statistics): no market moved like that, it is bad data.
        return {"moeda": serie.moeda, "score": 0.0,
                "motivo": "corrupt price history (non-finite return "
                          "between closes); not scored"}
    vol = statistics.pstdev(retornos) if retornos else 0.0
    quedas_bruscas = sum(1 for r in retornos[-30:] if r < -0.08)

    pontos_tendencia = max(0.0, min(25.0, 12.5 + tendencia * 125.0))
    pontos_momentum = max(0.0, min(25.0, 12.5 + max(-0.20, min(0.20, momentum7)) * 62.5))
    pontos_volume = _pontos_volume(volume_24h)
    pontos_vol = max(0.0, min(20.0, 20.0 - vol * 200.0))
    pontos_estab = max(0.0, 15.0 - quedas_bruscas * 3.0)
    ajuste_liq = _ajuste_liquidez(liquidez_usd)

    score = round(
        max(0.0, min(100.0, pontos_tendencia + pontos_momentum + pontos_volume
                      + pontos_vol + pontos_estab + ajuste_liq)), 1)
    return {
        "moeda": serie.moeda,
        "score": score,
        "tendencia_pct": round(tendencia * 100, 2),
        "momentum_7d_pct": round(momentum7 * 100, 2),
        "volatilidade_diaria_pct": round(vol * 100, 2),
        "quedas_bruscas_30d": quedas_bruscas,
        "volume_24h_usd": volume_24h,
        "liquidez_usd": liquidez_usd,
        "componentes": {
            "tendencia": round(pontos_tendencia, 1),
            "momentum": round(pontos_momentum, 1),
            "volume": round(pontos_volume, 1),
            "volatilidade": round(pontos_vol, 1),
            "estabilidade": round(pontos_estab, 1),
            "ajuste_liquidez": round(ajuste_liq, 1),
        },
    }
