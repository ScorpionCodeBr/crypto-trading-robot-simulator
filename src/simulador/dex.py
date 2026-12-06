"""Dados de pares em exchanges descentralizadas (DEX), via DexScreener.

API pública e gratuita, sem chave: https://api.dexscreener.com
- Busca:  /latest/dex/search?q=<texto>
- Token:  /latest/dex/tokens/<endereco>

Só leitura de dados públicos. Nunca conecta carteira, nunca assina
transação, nunca pede chave. Se a rede falhar, retorna lista vazia.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

BASE_URL = "https://api.dexscreener.com/latest/dex"
TIMEOUT_SEGUNDOS = 10


@dataclass
class ParDEX:
    """Um par negociado numa DEX (ex.: SOL/USDC na Raydium)."""
    chain: str = ""
    dex: str = ""
    par: str = ""  # ex.: "SOL/USDC"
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
    """Converte o timestamp (ms) de criação do par em idade, em dias."""
    if not pair_created_at_ms:
        return None
    try:
        return round((time.time() * 1000 - float(pair_created_at_ms)) / 86_400_000, 1)
    except (TypeError, ValueError):
        return None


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
        preco_usd=float(item.get("priceUsd") or 0.0),
        liquidez_usd=float(liquidez.get("usd") or 0.0),
        volume_24h=float(volume.get("h24") or 0.0),
        market_cap=float(item.get("marketCap") or 0.0),
        fdv=float(item.get("fdv") or 0.0),
        idade_par_dias=_idade_dias(item.get("pairCreatedAt")),
        tx_24h=int((h24.get("buys") or 0) + (h24.get("sells") or 0)),
        variacao_24h_pct=float((item.get("priceChange") or {}).get("h24") or 0.0),
    )


def _buscar(url: str, limite: int) -> list[ParDEX]:
    """GET com timeout; qualquer erro de rede retorna lista vazia."""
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
    return [_par_de_json(p) for p in pares[:limite]]


def buscar_pares_por_busca(consulta: str, limite: int = 5) -> list[ParDEX]:
    """Busca pares por nome, símbolo ou endereço. Ex.: 'SOL', 'PEPE'."""
    if not consulta or not consulta.strip():
        return []
    return _buscar(f"{BASE_URL}/search?q={consulta.strip()}", limite)


def buscar_pares_por_token(endereco: str, limite: int = 5) -> list[ParDEX]:
    """Busca pares de um endereço de token. Ex.: endereço do token na Solana."""
    if not endereco or not endereco.strip():
        return []
    return _buscar(f"{BASE_URL}/tokens/{endereco.strip()}", limite)
