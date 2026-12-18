"""Data for pairs on decentralized exchanges (DEX), via DexScreener.

Free public API, no key: https://api.dexscreener.com
- Search:  /latest/dex/search?q=<text>
- Token:  /latest/dex/tokens/<address>

Read-only access to public data. Never connects a wallet, never signs
a transaction, never asks for a key. If the network fails, it returns an empty list.
"""
from __future__ import annotations

import math
import time
from urllib.parse import quote
from dataclasses import dataclass, field

BASE_URL = "https://api.dexscreener.com/latest/dex"
TIMEOUT_SEGUNDOS = 10


@dataclass
class ParDEX:
    """A pair traded on a DEX (e.g. SOL/USDC on Raydium)."""
    chain: str = ""
    dex: str = ""
    par: str = ""  # e.g. "SOL/USDC"
    endereco_par: str = ""
    endereco_token: str = ""
    preco_usd: float = 0.0
    liquidez_usd: float = 0.0
    volume_24h: float = 0.0
    market_cap: float = 0.0
    fdv: float = 0.0
    idade_par_dias: float | None = None
    tx_24h: int = 0
    variacao_24h_pct: float = 0.0

    def como_dicionario(self) -> dict:
        return {
            "chain": self.chain,
            "dex": self.dex,
            "par": self.par,
            "endereco_par": self.endereco_par,
            "endereco_token": self.endereco_token,
            "preco_usd": self.preco_usd,
            "liquidez_usd": self.liquidez_usd,
            "volume_24h": self.volume_24h,
            "market_cap": self.market_cap,
            "fdv": self.fdv,
            "idade_par_dias": self.idade_par_dias,
            "tx_24h": self.tx_24h,
            "variacao_24h_pct": self.variacao_24h_pct,
        }


def _idade_dias(pair_created_at_ms) -> float | None:
    """Converts the pair's creation timestamp (ms) into age, in days."""
    if isinstance(pair_created_at_ms, bool):
        return float("nan")   # true was a 20,805-day-old pair (2026-12-18)
    if not pair_created_at_ms:
        return None
    try:
        criado = float(pair_created_at_ms)
    except (TypeError, ValueError, OverflowError):
        return None
    if criado <= 0:
        return None
    return round((time.time() * 1000 - criado) / 86_400_000, 1)


def _numero(bruto) -> float:
    """A third-party number; a boolean stays visibly corrupt (NaN, so
    the anti-scam filter rejects it by name) instead of becoming 1.0
    -- priceUsd=true was a US$ 1.00 pair until 2026-12-18."""
    if isinstance(bruto, bool):
        return float("nan")
    return float(bruto or 0.0)


def _contagem(bruto) -> int:
    if isinstance(bruto, bool) or not isinstance(bruto or 0, (int, float)):
        raise ValueError("transaction count is not a number")
    valor = float(bruto or 0)
    if not math.isfinite(valor) or valor < 0:
        raise ValueError("transaction count cannot be negative")
    return int(valor)


def _par_de_json(item: dict) -> ParDEX:
    liquidez = item.get("liquidity") or {}
    volume = item.get("volume") or {}
    tx = item.get("txns") or {}
    h24 = tx.get("h24") or {}
    return ParDEX(
        chain=item.get("chainId", ""),
        dex=item.get("dexId", ""),
        par=f"{(item.get('baseToken') or {}).get('symbol', '')}/"
            f"{(item.get('quoteToken') or {}).get('symbol', '')}",
        endereco_par=item.get("pairAddress", ""),
        endereco_token=(item.get("baseToken") or {}).get("address", ""),
        preco_usd=_numero(item.get("priceUsd")),
        liquidez_usd=_numero(liquidez.get("usd")),
        volume_24h=_numero(volume.get("h24")),
        market_cap=_numero(item.get("marketCap")),
        fdv=_numero(item.get("fdv")),
        idade_par_dias=_idade_dias(item.get("pairCreatedAt")),
        tx_24h=_contagem(h24.get("buys")) + _contagem(h24.get("sells")),
        variacao_24h_pct=_numero((item.get("priceChange") or {}).get("h24")),
    )


# The venue answers a token/search query with a few dozen pairs; this
# bounds the work done on an absurd answer, never truncates a real one.
MAX_PARES = 10_000


def _mesmo_endereco(a, b: str) -> bool:
    if not isinstance(a, str):
        return False
    if a.lower().startswith("0x") and b.lower().startswith("0x"):
        return a.lower() == b.lower()     # hex addresses fold case
    return a == b                          # base58 does not


def _buscar(url: str, limite: int, token: str = "") -> list[ParDEX]:
    """GET with timeout; any network error returns an empty list."""
    try:
        import requests
    except ImportError:
        return []
    try:
        resp = requests.get(url, timeout=TIMEOUT_SEGUNDOS)
        resp.raise_for_status()
        pares = resp.json().get("pairs") or []
    except Exception:
        return []
    if not isinstance(pares, list) or limite < 1:
        return []
    # One malformed pair (text where a number belongs, a string
    # where a map belongs) must not kill the whole search with a
    # traceback: it is skipped, the readable pairs still answer.
    # Non-finite numbers that DO parse (NaN/Infinity) are kept, so
    # the anti-scam filter can reject them by name instead of the
    # pair silently vanishing.
    lidos = []
    for item in pares[:MAX_PARES]:
        if len(lidos) >= limite:
            break
        if token:
            # An answer about a different token is not this token's
            # market (measured 2026-12-18: shown as if it were). The
            # requested token may sit on either side of the pair.
            lados = [(item.get(lado) or {}).get("address")
                     for lado in ("baseToken", "quoteToken")] \
                if isinstance(item, dict) else []
            if not any(_mesmo_endereco(e, token) for e in lados):
                continue
        try:
            lidos.append(_par_de_json(item))
        except (AttributeError, TypeError, ValueError, OverflowError):
            continue
    return lidos


def buscar_pares_por_busca(consulta: str, limite: int = 5) -> list[ParDEX]:
    """Searches pairs by name, symbol or address. E.g. 'SOL', 'PEPE'."""
    if not consulta or not consulta.strip():
        return []
    return _buscar(f"{BASE_URL}/search?q={quote(consulta.strip())}", limite)


def buscar_pares_por_token(endereco: str, limite: int = 5) -> list[ParDEX]:
    """Searches pairs for a token address. E.g. the token's address on Solana."""
    if not endereco or not endereco.strip():
        return []
    return _buscar(f"{BASE_URL}/tokens/{quote(endereco.strip(), safe='')}",
                   limite, token=endereco.strip())
