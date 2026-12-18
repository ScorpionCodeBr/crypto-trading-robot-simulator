"""Anti-scam filter for DEX pairs.

Explicit and testable rules. The filter does NOT say a token is safe:
a token can pass every filter and still be a scam.
"approved" only means "passed the filters below".

Rejections (any one rejects):
- liquidity below the minimum (default: US$ 10,000)
- 24h volume below the minimum (default: US$ 1,000)
- pair too new (default: less than 1 day)
- absurd 24h change (default: more than 500% up or down)
- any supplied field that is not a finite number (NaN, infinity, a
  boolean or text): every comparison with NaN is False, so before
  2026-12-18 a pair with NaN liquidity, volume and age passed this
  filter approved -- corrupt third-party data must reject by name,
  never sail through the thresholds it cannot be compared with

Warnings (do not reject on their own, but must be shown):
- unknown liquidity, volume or age
- market cap far below FDV
- few transactions in 24h
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .dex import ParDEX


@dataclass
class RegrasAntiGolpe:
    liquidez_minima_usd: float = 10_000.0
    volume_minimo_24h_usd: float = 1_000.0
    idade_minima_dias: float = 1.0
    variacao_maxima_24h_pct: float = 500.0
    tx_minimas_24h: int = 10


def _campo(par, nome: str):
    """Reads a field from a ParDEX or a dictionary, by the same name."""
    if isinstance(par, dict):
        return par.get(nome)
    return getattr(par, nome, None)


def avaliar_risco(par, regras: RegrasAntiGolpe | None = None) -> dict:
    """Evaluates a pair. Returns approved, reasons and risk level.

    Example:
        avaliar_risco({"liquidez_usd": 500, "volume_24h": 0, ...})
        # {"aprovado": False, "motivos_reprovacao": ["liquidity ..."], ...}
    """
    regras = regras or RegrasAntiGolpe()
    liquidez = _campo(par, "liquidez_usd")
    volume = _campo(par, "volume_24h")
    idade = _campo(par, "idade_par_dias")
    variacao = _campo(par, "variacao_24h_pct")
    market_cap = _campo(par, "market_cap")
    fdv = _campo(par, "fdv")
    tx = _campo(par, "tx_24h")
    preco = _campo(par, "preco_usd")

    motivos: list[str] = []
    alertas: list[str] = []

    # Finite-number gate first (see module docstring): a supplied
    # field that is NaN/inf/bool/text rejects by name and is then
    # treated as absent, so no later comparison can crash or pass.
    _campos = {}
    for _nome, _valor in (("liquidez_usd", liquidez),
                          ("volume_24h", volume),
                          ("idade_par_dias", idade),
                          ("variacao_24h_pct", variacao),
                          ("market_cap", market_cap), ("fdv", fdv),
                          ("tx_24h", tx), ("preco_usd", preco)):
        try:
            _finito = isinstance(_valor, (int, float)) \
                and math.isfinite(_valor)
        except OverflowError:      # a 400-digit JSON integer
            _finito = False
        if _valor is not None and (isinstance(_valor, bool)
                                   or not _finito):
            motivos.append(
                f"{_nome} is not a finite number ({_valor!r:.40}); "
                "corrupt data cannot pass a filter it cannot be "
                "compared with")
            _valor = None
        _campos[_nome] = _valor
    (liquidez, volume, idade, variacao, market_cap, fdv, tx, preco) = (
        _campos["liquidez_usd"], _campos["volume_24h"],
        _campos["idade_par_dias"], _campos["variacao_24h_pct"],
        _campos["market_cap"], _campos["fdv"], _campos["tx_24h"],
        _campos["preco_usd"])

    # The price itself was not gated at all until 2026-12-18: a pair
    # priced NaN, zero or negative passed approved, as did negative
    # transaction counts and a negative market cap. A pair with no
    # positive price is not a market, whatever its liquidity claims.
    if preco is None:
        if not any(m.startswith("preco_usd") for m in motivos):
            alertas.append("unknown price — cannot assess the pair")
    elif preco <= 0:
        motivos.append(f"non-positive price: US$ {preco}")
    for _nome, _valor in (("market_cap", market_cap), ("fdv", fdv),
                          ("tx_24h", tx)):
        if _valor is not None and _valor < 0:
            motivos.append(f"{_nome} is negative ({_valor}); corrupt data")

    if liquidez is None:
        alertas.append("unknown liquidity — cannot assess the risk")
    elif liquidez < regras.liquidez_minima_usd:
        motivos.append(
            f"low liquidity: US$ {liquidez:,.0f} "
            f"(minimum US$ {regras.liquidez_minima_usd:,.0f})"
        )

    if volume is None:
        alertas.append("24h volume unknown")
    elif volume < regras.volume_minimo_24h_usd:
        motivos.append(
            f"low 24h volume: US$ {volume:,.0f} "
            f"(minimum US$ {regras.volume_minimo_24h_usd:,.0f})"
        )

    if idade is None:
        alertas.append("unknown pair age — pair may be very new")
    elif idade < regras.idade_minima_dias:
        motivos.append(
            f"pair too new: {idade} day(s) "
            f"(minimum {regras.idade_minima_dias} day(s))"
        )

    if variacao is not None and abs(variacao) > regras.variacao_maxima_24h_pct:
        motivos.append(f"absurd 24h change: {variacao:.0f}% (limit ±{regras.variacao_maxima_24h_pct:.0f}%)")

    if market_cap and fdv and fdv > 0 and market_cap / fdv < 0.1:
        alertas.append("market cap much lower than FDV — a lot of supply still to enter")

    if tx is not None and tx < regras.tx_minimas_24h:
        alertas.append(f"few transactions in 24h: {tx} (expected minimum {regras.tx_minimas_24h})")

    aprovado = not motivos
    if motivos:
        nivel = "high"
    elif alertas:
        nivel = "medium"
    else:
        nivel = "low"

    return {
        "aprovado": aprovado,
        "risco": nivel,
        "motivos_reprovacao": motivos,
        "alertas": alertas,
        "aviso": "Passing the filters does NOT mean the token is safe.",
    }
