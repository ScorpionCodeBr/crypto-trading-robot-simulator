"""Price collection.

Source 1: Binance public API (no key).
Source 2: CoinGecko public API (no key) — whole-cycle fallback only.
Source 3: synthetic data, only for offline demonstration.

Gate P0.2 (PORTAO.md): every series carries its source (`fonte`), a
cycle never mixes sources (see main._carregar_series), and the
source is recorded per coin per cycle in historico.csv
(`fonte_preco`), so any number can be traced to where its prices
came from. A series built by hand (tests, recorded data without
provenance) is honestly labelled "desconhecida" (unknown) — never
silently attributed to a real source.

Never asks for a key, password or wallet.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass
class SeriePrecos:
    moeda: str
    precos: list[float]  # closing price per day, in USD
    # Provenance (gate P0.2): "binance", "coingecko", "sintetico" or
    # "desconhecida" when the caller does not know / did not record it.
    fonte: str = "desconhecida"


def gerar_dados_sinteticos(moedas: list[str], dias: int = 90, seed: int = 42) -> list[SeriePrecos]:
    """Generates fictitious series with trend + noise, only to test the simulator."""
    rng = random.Random(seed)
    series = []
    for moeda in moedas:
        preco = 100.0
        tendencia = rng.uniform(-0.002, 0.004)
        precos = []
        for _ in range(dias):
            preco *= math.exp(tendencia + rng.gauss(0, 0.03))
            precos.append(round(max(preco, 0.01), 2))
        series.append(SeriePrecos(moeda=moeda, precos=precos, fonte="sintetico"))
    return series


SIMBOLOS_BINANCE = {
    "bitcoin": "BTCUSDT",
    "ethereum": "ETHUSDT",
    "solana": "SOLUSDT",
    "cardano": "ADAUSDT",
    "chainlink": "LINKUSDT",
    "binancecoin": "BNBUSDT",
    # Added 2026-12-11 (6 -> 10 coins, PLANO_FUTURO.md expansion step):
    # liquid, large-cap, real Binance daily klines verified before adding.
    "ripple": "XRPUSDT",
    "dogecoin": "DOGEUSDT",
    "avalanche-2": "AVAXUSDT",
    "polkadot": "DOTUSDT",
    # Added 2026-12-11 (10 -> 20 coins, same verification; TON excluded:
    # its last Binance spot candle was 2026-06-30, stale feed).
    "tron": "TRXUSDT",
    "litecoin": "LTCUSDT",
    "near": "NEARUSDT",
    "sui": "SUIUSDT",
    "uniswap": "UNIUSDT",
    "aptos": "APTUSDT",
    "arbitrum": "ARBUSDT",
    "stellar": "XLMUSDT",
    "hedera-hashgraph": "HBARUSDT",
    "cosmos": "ATOMUSDT",
}


def buscar_precos_binance(moedas: list[str], dias: int = 90) -> list[SeriePrecos]:
    """Fetches real prices via Binance's public API (no login, no key).

    Binance's price IS real market price: it is the price traded
    on the largest exchange in the world. CoinGecko, in fact, computes
    an average across several exchanges — including Binance. For
    trend and momentum, the difference between the two is minimal.
    It uses the public data endpoint (data-api.binance.vision),
    which handles far more calls than free CoinGecko.
    """
    import time

    import requests

    series = []
    for moeda in moedas:
        simbolo = SIMBOLOS_BINANCE.get(moeda)
        if not simbolo:
            continue
        url = "https://data-api.binance.vision/api/v3/klines"
        dados = None
        for tentativa in range(3):
            resp = requests.get(
                url, params={"symbol": simbolo, "interval": "1d", "limit": dias}, timeout=20
            )
            if resp.status_code in (429, 418):
                espera = int(resp.headers.get("Retry-After", 10 * (tentativa + 1)))
                print(f"Binance rate-limited {moeda}, waiting {espera}s (attempt {tentativa + 1}/3)...")
                time.sleep(min(espera, 60))
                continue
            resp.raise_for_status()
            dados = resp.json()
            break
        if dados is None:
            print(f"Warning: no prices for {moeda} on Binance this cycle, skipping the coin.")
            continue
        precos = [round(float(v[4]), 4) for v in dados]  # v[4] = closing price
        series.append(SeriePrecos(moeda=moeda, precos=precos, fonte="binance"))
        time.sleep(0.5)
    return series


def buscar_funding_rates(moedas: list[str]) -> dict[str, float]:
    """Fetches the current funding rate (per 8h period) of Binance futures.

    Source: public endpoint /fapi/v1/premiumIndex (no login, no key),
    which returns `lastFundingRate` — the rate of the last 8h period.
    Positive rate: whoever is long pays whoever is short
    — that is, the short RECEIVES. Negative rate: the short PAYS.

    Real limitation: Binance blocks this endpoint by region. If the
    server where the agent runs cannot reach Binance
    (as happens on this machine), it returns {} and the cycle records
    "Funding not calculated" in the history — it never invents a rate and
    never fails the cycle because of it.
    """
    import requests

    hosts = ["fapi.binance.com", "api1.binance.com", "api2.binance.com",
             "api3.binance.com"]
    rates: dict[str, float] = {}
    for moeda in moedas:
        simbolo = SIMBOLOS_BINANCE.get(moeda)
        if not simbolo:
            continue
        for host in hosts:
            try:
                resp = requests.get(
                    f"https://{host}/fapi/v1/premiumIndex",
                    params={"symbol": simbolo}, timeout=10)
                if resp.status_code != 200:
                    continue
                dados = resp.json()
                if "lastFundingRate" in dados:
                    rates[moeda] = float(dados["lastFundingRate"])
                    break
            except Exception:
                continue
        if moeda not in rates:
            print(f"Warning: funding rate for {moeda} unavailable this cycle.")
    return rates


def _fechamentos_diarios(pontos: list) -> list[float]:
    """Resamples [timestamp_ms, price] points to one close per UTC day.

    The fallback source changes granularity with the requested window
    (intraday points for short windows, daily only for long ones),
    while scoring and the backtest assume `SeriePrecos.precos` are
    DAILY closes. Feeding intraday points through as if they were
    days silently corrupts every score: "7-day momentum" becomes
    7 hours, the 30-day average becomes 30 hours (adversarial review
    2026-12-09). The last point of each UTC day is that day's close;
    already-daily input passes through unchanged.
    """
    por_dia: dict[int, float] = {}
    for ts_ms, preco in pontos:
        por_dia[int(ts_ms) // 86_400_000] = round(float(preco), 4)
    return [por_dia[dia] for dia in sorted(por_dia)]


def buscar_precos_coingecko(moedas: list[str], dias: int = 90) -> list[SeriePrecos]:
    """Fetches real prices via CoinGecko. Requires internet and the `requests` package.

    The free API limits calls (429). That is why each coin gets
    3 attempts with growing waits, and a coin that stays
    blocked is skipped instead of bringing down the whole cycle.
    Points are resampled to daily closes (see _fechamentos_diarios),
    so a fallback series is directly comparable to a primary-source
    daily series.
    """
    import time

    import requests

    series = []
    for moeda in moedas:
        url = f"https://api.coingecko.com/api/v3/coins/{moeda}/market_chart"
        dados = None
        for tentativa in range(3):
            resp = requests.get(url, params={"vs_currency": "usd", "days": dias}, timeout=20)
            if resp.status_code == 429:
                espera = int(resp.headers.get("Retry-After", 10 * (tentativa + 1)))
                print(f"CoinGecko rate-limited {moeda} (429), waiting {espera}s (attempt {tentativa + 1}/3)...")
                time.sleep(min(espera, 60))
                continue
            resp.raise_for_status()
            dados = resp.json()["prices"]
            break
        if dados is None:
            print(f"Warning: no prices for {moeda} this cycle (CoinGecko limit), skipping the coin.")
            continue
        precos = _fechamentos_diarios(dados)
        series.append(SeriePrecos(moeda=moeda, precos=precos, fonte="coingecko"))
        time.sleep(2)  # spaces the calls to avoid hitting the limit
    return series
