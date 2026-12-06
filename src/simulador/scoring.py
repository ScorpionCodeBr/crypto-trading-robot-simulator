"""Pontuação de cada moeda, de 0 a 100 — versão 2.

Pesos (documentados também em STRATEGY.md):
- Tendência: 25 pts — preço atual vs. média dos últimos 30 dias.
- Momentum: 25 pts — variação nos últimos 7 dias, limitada a ±20%
  para não premiar pump absurdo.
- Volume: 15 pts — volume em 24h (quando informado). Sem volume,
  vale 7,5 (neutro), para não punir moedas sem dado de volume.
- Volatilidade: 20 pts — menos volatilidade = mais pontos.
- Estabilidade: 15 pts — menos quedas bruscas nos últimos 30 dias.
- Liquidez: ajuste de -10 a +5 pts (quando informada). Liquidez
  abaixo de US$ 10.000 tira 10 pontos — token ilíquido é arriscado.

Isto NÃO prevê o futuro. É só um jeito de ordenar candidatas e discutir
a regra em público. Um score alto no passado não garante lucro.
"""
from __future__ import annotations

import statistics

from .data import SeriePrecos

# Pesos em pontos (somam 100, sem contar o ajuste de liquidez).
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
        return PESOS["volume"] / 2  # neutro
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
    serie: SeriePrecos,
    volume_24h: float | None = None,
    liquidez_usd: float | None = None,
) -> dict:
    precos = serie.precos
    if len(precos) < 31:
        return {"moeda": serie.moeda, "score": 0.0, "motivo": "poucos dados (<31 dias)"}

    media30 = statistics.mean(precos[-30:])
    tendencia = (precos[-1] - media30) / media30  # >0 = acima da média
    momentum7 = _retorno(precos, 7)
    retornos = [(precos[i] - precos[i - 1]) / precos[i - 1] for i in range(1, len(precos))]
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
