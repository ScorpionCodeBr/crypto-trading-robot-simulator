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

Closed-candle discipline (also P0.2): `SeriePrecos.precos` holds
CLOSED daily closes only — the in-progress UTC day is never scored
as if it were a finished day (its "close" moves every hour, so the
same score would mean different things at different hours and could
never be re-run). The live price of the open day travels separately
in `preco_atual` and is what execution, stops and valuation use
(`preco_execucao`); scoring reads `precos` only.

Never asks for a key, password or wallet.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .rede import decidir as _decidir_rede

# Third-party / supplied-file ceilings (2026-12-18, SPEED.md). Real
# shapes: 91 daily candles per coin, ~2,200 intraday fallback
# points, a 30 KB recorded snapshot (20 coins x 121 days; twenty
# years of daily closes for 20 coins is ~2 MB). The ceilings sit
# orders of magnitude above those and refuse explicitly, never
# truncate. Honest limit: requests has already downloaded and
# parsed the body when a list length can be checked, so these
# bound the WORK done on an absurd answer, not the download
# itself; streaming every call site is a separate, named slice.
MAX_PONTOS_API = 200_000
MAX_SNAPSHOT_BYTES = 64 * 1024 * 1024


@dataclass
class SeriePrecos:
    moeda: str
    precos: list[float]  # CLOSED daily closing prices, in USD (P0.2)
    # Provenance (gate P0.2): "binance", "coingecko", "sintetico" or
    # "desconhecida" when the caller does not know / did not record it.
    fonte: str = "desconhecida"
    # Live price of the still-open UTC day, when the source reported
    # one. Never part of `precos`: scoring must not see it, but a
    # stop/valuation that waited for the daily close would be up to
    # 24h late, so execution uses it via `preco_execucao`.
    preco_atual: float | None = None

    @property
    def preco_execucao(self) -> float | None:
        """Price to execute/value at now: the open day's live price
        when known, else the last closed close (recorded/hand-built
        series, backtest days), else None."""
        if self.preco_atual is not None:
            return self.preco_atual
        return self.precos[-1] if self.precos else None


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


def _preco_da_fonte(bruto, origem: str) -> float:
    """One third-party price, or a named refusal.

    Measured 2026-12-18: "NaN" closes, boolean prices (True == 1.0)
    and negative prices flowed straight into series, where a NaN
    poisons every score built on it. Valid prices parse exactly as
    before (float, rounded by the caller); only the invalid refuse.
    """
    if isinstance(bruto, bool):
        raise ValueError(f"{origem}: boolean price")
    try:
        preco = float(bruto)
    except (TypeError, ValueError, OverflowError) as e:
        # OverflowError: JSON parses a 400-digit integer happily and
        # float()/math.isfinite() then explode -- measured 2026-12-18
        # escaping the named refusal and killing the whole cycle.
        raise ValueError(f"{origem}: unparseable price {bruto!r}") from e
    if not math.isfinite(preco) or preco <= 0:
        raise ValueError(f"{origem}: non-positive/non-finite price {preco}")
    return preco


def _instante_ms(bruto, origem: str) -> float:
    """One third-party millisecond instant, or a named refusal.

    Booleans (True == 1 ms after the epoch), text, NaN/infinity and
    integers too large for a float are corrupt, never a time.
    """
    if isinstance(bruto, bool) or not isinstance(bruto, (int, float)):
        raise ValueError(f"{origem}: invalid timestamp {bruto!r}")
    try:
        valor = float(bruto)
    except OverflowError as e:
        raise ValueError(f"{origem}: invalid timestamp {bruto!r}") from e
    if not math.isfinite(valor):
        raise ValueError(f"{origem}: invalid timestamp {bruto!r}")
    return valor


# Clock margin for "this candle has not opened yet": a venue clock a
# few minutes ahead of ours is skew; a daily candle opening days
# from now is corrupt data pricing the coin from the future
# (measured 2026-12-18: a candle 30 days ahead became the live
# price, 999).
MARGEM_RELOGIO_MS = 10 * 60_000


def _fechamentos_velas(velas: list) -> list[float]:
    """Closed-price column of daily klines, shape and order checked.

    Measured 2026-12-18: out-of-order or duplicated candles were
    taken in list order (a duplicate day at 999 became the last
    close) and a short candle crashed the cycle with IndexError.
    Open times must strictly increase; a gap between days is NOT
    refused here -- dropping a coin for 90 days over one historical
    outage changes the running sample and is a dated decision.
    """
    fechamentos = []
    anterior = None
    for v in velas:
        if not isinstance(v, (list, tuple)) or len(v) < 5:
            raise ValueError("kline without a close field")
        _instante_ms(v[0], "kline open time")
        if anterior is not None and v[0] <= anterior:
            raise ValueError("klines out of order or duplicated")
        anterior = v[0]
        fechamentos.append(round(_preco_da_fonte(v[4], "kline"), 4))
    return fechamentos


def _separar_candle_aberto(velas: list, agora_ms: int) -> tuple[list[float], float | None]:
    """Splits Binance daily klines into (closed closes, live price).

    Kline layout: [open_time, open, high, low, close, volume,
    close_time, ...]. Only the LAST candle can still be open; it is
    open while its close_time has not passed. Its close field is
    then the current price — returned separately, never scored.
    """
    if not velas:
        return [], None
    fechamentos = _fechamentos_velas(velas)
    ultima = velas[-1]
    if ultima[0] > agora_ms + MARGEM_RELOGIO_MS:
        raise ValueError("kline opening in the future; no price is "
                         "taken from a day that has not started")
    fecha_em = None
    if len(ultima) > 6 and ultima[6] is not None:
        bruto = ultima[6]
        if isinstance(bruto, str):      # recorded data may carry text
            try:
                bruto = float(bruto)
            except ValueError as e:
                raise ValueError(
                    f"kline close time: invalid timestamp {bruto!r}") from e
        fecha_em = int(_instante_ms(bruto, "kline close time"))
    if fecha_em is not None and fecha_em >= agora_ms:
        return fechamentos[:-1], fechamentos[-1]
    return fechamentos, fechamentos[-1]


def buscar_precos_binance(moedas: list[str], dias: int = 90,
                          agora_ms: int | None = None,
                          ate_ms: int | None = None) -> list[SeriePrecos]:
    """Fetches real prices via Binance's public API (no login, no key).

    Binance's price IS real market price: it is the price traded
    on the largest exchange in the world. CoinGecko, in fact, computes
    an average across several exchanges — including Binance. For
    trend and momentum, the difference between the two is minimal.
    It uses the public data endpoint (data-api.binance.vision),
    which handles far more calls than free CoinGecko.

    Closed-candle discipline (P0.2): one extra candle is requested
    because the last daily candle is normally still open — its
    close field is the current traded price, not a daily close. An
    open candle (close_time in the future) is kept out of `precos`
    and reported as `preco_atual`; `precos` ends at the last
    finished UTC day. A candle without a close_time (recorded data)
    is treated as closed, as before.

    Historical window (gate P1.2, PORTAO.md): with `ate_ms` set, the
    `dias` closed daily closes ENDING at that instant are fetched
    (Binance `endTime`), so a disjoint earlier regime can be recorded
    as a snapshot and re-run exactly. Every candle in such a window
    is already closed, so there is no live price (`preco_atual` is
    None) and any candle closing after `ate_ms` is refused rather
    than silently extending the window.
    """
    import time

    if agora_ms is None:
        agora_ms = int(time.time() * 1000)

    import requests

    series = []
    for moeda in moedas:
        simbolo = SIMBOLOS_BINANCE.get(moeda)
        if not simbolo:
            continue
        url = "https://data-api.binance.vision/api/v3/klines"
        dados = None
        for tentativa in range(3):
            params = {"symbol": simbolo, "interval": "1d",
                      "limit": dias if ate_ms is not None else dias + 1}
            if ate_ms is not None:
                params["endTime"] = ate_ms
            try:
                resp = requests.get(url, params=params, timeout=20)
                # Rate-limit/ban policy (rede.py, 2026-12-17):
                # Retry-After is a floor, never capped; 418 stops this
                # source for the cycle with no retry and no workaround
                # (the old code retried a ban after at most 60s).
                decisao = _decidir_rede(resp.status_code, resp.headers,
                                        tentativa)
                if decisao.acao == "parar_fonte":
                    print(f"ALERT: {decisao.motivo}")
                    return series
                if decisao.acao == "tentar_de_novo":
                    print(f"Rate-limited on {moeda}: {decisao.motivo} "
                          f"(attempt {tentativa + 1}/3)...")
                    time.sleep(decisao.espera_s)
                    continue
                resp.raise_for_status()
                dados = resp.json()
            except Exception as e:  # noqa: BLE001 -- one coin, not the cycle
                # Measured 2026-12-18: a 500 or a connection error on
                # the first coin crashed the cycle before the
                # whole-cycle fallback could ever run. The coin is
                # absent this cycle; no price is invented, and if no
                # coin answers the caller falls back whole (P0.2).
                print(f"Warning: {moeda} fetch failed "
                      f"({type(e).__name__}: {e}); skipping the coin.")
                dados = None
            break
        if dados is None:
            print(f"Warning: no prices for {moeda} on Binance this cycle, skipping the coin.")
            continue
        if not isinstance(dados, list) or len(dados) > MAX_PONTOS_API:
            print(f"Warning: {moeda} answered "
                  f"{len(dados) if isinstance(dados, list) else type(dados).__name__} "
                  f"candles for a {dias + 1}-candle request, above the "
                  f"declared ceiling ({MAX_PONTOS_API}); skipping the "
                  f"coin whole, nothing truncated.")
            continue
        if ate_ms is not None:
            # Historical window: all candles must have closed by
            # ate_ms; one closing later would extend the window past
            # the recorded end and break disjointness (P1.2). The
            # OPEN time is checked too: measured 2026-12-18, a candle
            # opening 9 days past the end with no close_time sailed
            # through a check that only read close_time.
            try:
                precos = _fechamentos_velas(dados)
                fora = any(
                    v[0] > ate_ms
                    or (len(v) > 6 and v[6] is not None
                        and _instante_ms(
                            float(v[6]) if isinstance(v[6], str) else v[6],
                            "kline close time") > ate_ms)
                    for v in dados)
            except (ValueError, OverflowError) as e:
                print(f"Warning: {moeda} refused whole ({e}); skipping "
                      f"the coin, no price guessed.")
                continue
            if fora:
                print(f"Warning: {moeda} returned a candle past "
                      "the requested window end, skipping the coin.")
                continue
            series.append(SeriePrecos(moeda=moeda, precos=precos[-dias:],
                                      fonte="binance", preco_atual=None))
        else:
            try:
                precos, preco_atual = _separar_candle_aberto(dados, agora_ms)
            except ValueError as e:
                print(f"Warning: {moeda} refused whole ({e}); skipping "
                      f"the coin, no price guessed.")
                continue
            series.append(SeriePrecos(moeda=moeda, precos=precos[-dias:],
                                      fonte="binance", preco_atual=preco_atual))
        time.sleep(0.5)
    return series


# OKX perpetual-swap ids for the shortable coins (funding fallback).
SIMBOLOS_OKX = {
    "bitcoin": "BTC-USDT-SWAP",
    "ethereum": "ETH-USDT-SWAP",
    "binancecoin": "BNB-USDT-SWAP",
    "solana": "SOL-USDT-SWAP",
}


def _taxa_funding(bruto) -> float | None:
    """One third-party funding rate, or None (absent, never invented).

    Measured 2026-12-18: "NaN" became NaN cash on any open short,
    true became 1.0 (100% per 8h) and "5.0" flowed in whole. Real
    venue caps sit orders of magnitude below 100% per 8h, so that
    is the declared ceiling; a valid rate parses exactly as before.
    """
    if isinstance(bruto, bool):
        return None
    try:
        taxa = float(bruto)
    except (TypeError, ValueError, OverflowError):
        return None
    return taxa if math.isfinite(taxa) and abs(taxa) <= 1.0 else None


def buscar_funding_rates_com_fonte(
        moedas: list[str]) -> tuple[dict[str, float], dict[str, str]]:
    """Fetches the current funding rate (per 8h period) for each coin.

    Primary source: Binance futures public endpoint
    /fapi/v1/premiumIndex (no login, no key), `lastFundingRate`.
    Positive rate: whoever is long pays whoever is short
    — that is, the short RECEIVES. Negative rate: the short PAYS.

    Real limitation: Binance blocks that endpoint by region (HTTP 451
    from the cloud runner and from the owner's machine, verified
    2026-12-16), so funding was never measured. Fallback (gate P0.3
    measurement, 2026-12-16): OKX public /api/v5/public/funding-rate,
    same 8h period and same sign convention, reachable for all four
    shortable coins when probed, and cross-checked the same day
    against Gate.io/MEXC (BTC +0.0089%/8h OKX vs +0.0088% Gate,
    +0.0082% MEXC). The OKX rate is a PROXY for the Binance rate the
    future robot would pay — labelled as such in every history row —
    never presented as the Binance rate itself. New shorts stay
    suspended (`config.funding_verificado = False`) until a source
    is verified applied every cycle for >= 7 consecutive days.

    Returns (rates, fontes): fontes[coin] is "binance" or "okx".
    A coin no source answers for is absent from both — the cycle
    records "Funding not calculated" for it; a rate is never invented
    and the fetch never fails the cycle.
    """
    import requests

    hosts = ["fapi.binance.com", "api1.binance.com", "api2.binance.com",
             "api3.binance.com"]
    rates: dict[str, float] = {}
    fontes: dict[str, str] = {}
    # rede.py applies here too. Measured 2026-12-18: a 418 ban was
    # answered by trying the other three hosts and then every next
    # coin (10 calls for 2 coins) -- the workaround that turns a
    # short ban into a long one. 429/418 stop that provider for the
    # rest of the cycle, with no retry; the other provider, a
    # different venue, may still answer until it limits us too.
    paradas: set[str] = set()
    for moeda in moedas:
        simbolo = SIMBOLOS_BINANCE.get(moeda)
        if simbolo and "binance" not in paradas:
            for host in hosts:
                try:
                    resp = requests.get(
                        f"https://{host}/fapi/v1/premiumIndex",
                        params={"symbol": simbolo}, timeout=10)
                    decisao = _decidir_rede(resp.status_code,
                                            getattr(resp, "headers", {}), 0)
                    if decisao.acao != "seguir":
                        print(f"ALERT: funding {decisao.motivo}")
                        paradas.add("binance")
                        break
                    if resp.status_code != 200:
                        continue
                    dados = resp.json()
                    if not isinstance(dados, dict):
                        continue
                    # An answer naming another symbol is not this
                    # coin's rate, however well-formed.
                    if dados.get("symbol") not in (None, simbolo):
                        continue
                    taxa = _taxa_funding(dados.get("lastFundingRate"))
                    if taxa is not None:
                        rates[moeda] = taxa
                        fontes[moeda] = "binance"
                        break
                except Exception:
                    continue
        if moeda not in rates and moeda in SIMBOLOS_OKX \
                and "okx" not in paradas:
            try:
                resp = requests.get(
                    "https://www.okx.com/api/v5/public/funding-rate",
                    params={"instId": SIMBOLOS_OKX[moeda]}, timeout=10)
                decisao = _decidir_rede(resp.status_code,
                                        getattr(resp, "headers", {}), 0)
                if decisao.acao != "seguir":
                    print(f"ALERT: funding {decisao.motivo}")
                    paradas.add("okx")
                elif resp.status_code == 200:
                    corpo = resp.json()
                    corpo = corpo if isinstance(corpo, dict) else {}
                    # This venue reports errors in a 200 body ("code"
                    # other than "0"); that body prices nothing.
                    dados = corpo.get("data") or []
                    if str(corpo.get("code", "0")) == "0" \
                            and isinstance(dados, list):
                        for item in dados:
                            if isinstance(item, dict) and item.get(
                                    "instId") in (None, SIMBOLOS_OKX[moeda]):
                                taxa = _taxa_funding(item.get("fundingRate"))
                                if taxa is not None:
                                    rates[moeda] = taxa
                                    fontes[moeda] = "okx"
                                break
            except Exception:
                pass
        if moeda not in rates:
            print(f"Warning: funding rate for {moeda} unavailable this cycle.")
    return rates, fontes


def buscar_funding_rates(moedas: list[str]) -> dict[str, float]:
    """Rates only; see buscar_funding_rates_com_fonte for the sources."""
    rates, _fontes = buscar_funding_rates_com_fonte(moedas)
    return rates


def _fechamentos_e_atual(pontos: list,
                         agora_ms: int | None = None) -> tuple[list[float], float | None]:
    """Resamples [timestamp_ms, price] points to (closed closes, live).

    The fallback source changes granularity with the requested window
    (intraday points for short windows, daily only for long ones),
    while scoring and the backtest assume `SeriePrecos.precos` are
    DAILY closes. Feeding intraday points through as if they were
    days silently corrupts every score: "7-day momentum" becomes
    7 hours, the 30-day average becomes 30 hours (adversarial review
    2026-12-09). The last point of each finished UTC day is that
    day's close; points from the still-open UTC day are NOT a close
    (closed-candle discipline, P0.2) — their last price is the live
    price, returned separately. Already-daily input from finished
    days passes through unchanged.
    """
    import time

    if agora_ms is None:
        agora_ms = int(time.time() * 1000)
    hoje = agora_ms // 86_400_000
    # The day's close is its LATEST point, not the last one in list
    # order: measured 2026-12-18, an unsorted answer made an 11.0
    # morning point the close of a day that ended at 20.0. Sorted
    # input (the normal answer) produces exactly the old result.
    ultimo: dict[int, tuple[float, float]] = {}
    for ponto in pontos:
        if not isinstance(ponto, (list, tuple)) or len(ponto) < 2:
            raise ValueError("fallback point without [timestamp, price]")
        ts_ms, bruto = ponto[0], ponto[1]
        _instante_ms(ts_ms, "fallback point")
        preco = round(_preco_da_fonte(bruto, "fallback point"), 4)
        dia = int(ts_ms) // 86_400_000
        visto = ultimo.get(dia)
        if visto is not None and visto[0] == ts_ms and visto[1] != preco:
            raise ValueError("fallback points disagree at one timestamp")
        if visto is None or ts_ms >= visto[0]:
            ultimo[dia] = (ts_ms, preco)
    por_dia = {dia: preco for dia, (_ts, preco) in ultimo.items()}
    fechados = [por_dia[dia] for dia in sorted(por_dia) if dia < hoje]
    atual = por_dia.get(hoje, fechados[-1] if fechados else None)
    return fechados, atual


def _fechamentos_diarios(pontos: list, agora_ms: int | None = None) -> list[float]:
    """Closed daily closes only (see _fechamentos_e_atual)."""
    return _fechamentos_e_atual(pontos, agora_ms)[0]


def buscar_precos_coingecko(moedas: list[str], dias: int = 90,
                            agora_ms: int | None = None) -> list[SeriePrecos]:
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
            try:
                resp = requests.get(url, params={"vs_currency": "usd", "days": dias + 1}, timeout=20)
                decisao = _decidir_rede(resp.status_code, resp.headers, tentativa)
                if decisao.acao == "parar_fonte":
                    print(f"ALERT: {decisao.motivo}")
                    return series
                if decisao.acao == "tentar_de_novo":
                    print(f"Fallback rate-limited on {moeda}: {decisao.motivo} "
                          f"(attempt {tentativa + 1}/3)...")
                    time.sleep(decisao.espera_s)
                    continue
                resp.raise_for_status()
                corpo = resp.json()
                # A 200 without "prices" (or not even a map) crashed
                # the cycle with KeyError (measured 2026-12-18).
                dados = corpo.get("prices") if isinstance(corpo, dict) else None
            except Exception as e:  # noqa: BLE001 -- one coin, not the cycle
                print(f"Warning: {moeda} fallback fetch failed "
                      f"({type(e).__name__}: {e}); skipping the coin.")
                dados = None
            break
        if dados is None:
            print(f"Warning: no prices for {moeda} this cycle (CoinGecko limit), skipping the coin.")
            continue
        if not isinstance(dados, list) or len(dados) > MAX_PONTOS_API:
            print(f"Warning: {moeda} answered an absurd point list "
                  f"above the declared ceiling ({MAX_PONTOS_API}); "
                  f"skipping the coin whole, nothing truncated.")
            continue
        # One extra day requested: today is still open and must not
        # be scored as a close (P0.2); it becomes preco_atual.
        try:
            precos, preco_atual = _fechamentos_e_atual(dados, agora_ms)
        except ValueError as e:
            print(f"Warning: {moeda} refused whole ({e}); skipping "
                  f"the coin, no price guessed.")
            continue
        series.append(SeriePrecos(moeda=moeda, precos=precos[-dias:],
                                  fonte="coingecko", preco_atual=preco_atual))
        time.sleep(2)  # spaces the calls to avoid hitting the limit
    return series


# --- Recorded price snapshots (gate P0.1) -------------------------------
# A headline backtest number is only reproducible if the exact closes it
# ran on are in the repository: fetching "the last 90 days" again next
# week is a different window and can never re-run the published number.
# A snapshot records the closed daily closes (P0.2: never the open day),
# each coin's source, and when it was recorded; the closes end at the
# last finished UTC day before `registrado_em`. Loading validates the
# shape and refuses anything that would silently change the measurement
# (mixed lengths, non-positive or non-finite prices, missing source).

def salvar_snapshot(series: list[SeriePrecos], caminho,
                    registrado_em: str, janela: str = "") -> None:
    """Writes `series` as a recorded snapshot JSON (closed closes only).

    `janela` optionally names the recorded window (e.g. the UTC dates
    the closes span) so disjoint P1.2 periods are identifiable from
    the file itself, not from memory."""
    import json
    from pathlib import Path

    if not series:
        raise ValueError("snapshot with no series")
    tamanhos = {len(s.precos) for s in series}
    if len(tamanhos) != 1 or tamanhos == {0}:
        raise ValueError(f"series with different/empty lengths: {tamanhos}")
    for s in series:
        if any(not (p > 0) or p != p or p in (float("inf"),) for p in s.precos):
            raise ValueError(f"non-positive/non-finite price in {s.moeda}")
        if not s.fonte:
            raise ValueError(f"series {s.moeda} without a recorded source")
    dados = {
        "registrado_em": registrado_em,
        **({"janela": janela} if janela else {}),
        "descricao": ("Closed daily closes (USD), ending at the last "
                      "finished UTC day before registrado_em. Recorded "
                      "so headline backtest numbers can be re-run "
                      "exactly (gate P0.1, PORTAO.md)."),
        "series": [
            {"moeda": s.moeda, "fonte": s.fonte, "precos": list(s.precos)}
            for s in series
        ],
    }
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    Path(caminho).write_text(
        json.dumps(dados, indent=1) + "\n", encoding="utf-8")


def carregar_snapshot(caminho) -> list[SeriePrecos]:
    """Loads a recorded snapshot, refusing malformed measurements."""
    import json
    from pathlib import Path

    if Path(caminho).stat().st_size > MAX_SNAPSHOT_BYTES:
        raise ValueError(
            f"{caminho}: {Path(caminho).stat().st_size} bytes, above "
            f"the declared snapshot ceiling ({MAX_SNAPSHOT_BYTES}); "
            f"twenty years of daily closes for 20 coins is ~2 MB -- "
            f"refusing whole, nothing truncated")
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except RecursionError as e:
        raise ValueError(f"{caminho}: JSON nested past the decoder's "
                         f"recursion; not a snapshot") from e
    brutas = dados.get("series") if isinstance(dados, dict) else None
    if not brutas:
        raise ValueError(f"{caminho}: snapshot without series")
    if not isinstance(brutas, list):
        raise ValueError(f"{caminho}: 'series' is not a list")
    series = []
    for item in brutas:
        # Named refusals, never a raw TypeError/KeyError traceback
        # for whoever typed the path (hidden clients, 2026-12-18):
        # a string item, a missing coin, a numeric coin name and a
        # boolean price (True == 1.0) all used to crash or pass.
        if not isinstance(item, dict):
            raise ValueError(f"{caminho}: a series entry is not a map")
        moeda = item.get("moeda")
        if not isinstance(moeda, str) or not moeda.strip():
            raise ValueError(f"{caminho}: a series has no coin name")
        brutos = item.get("precos")
        if not isinstance(brutos, list) or any(
                isinstance(p, bool) or not isinstance(p, (int, float))
                for p in brutos):
            raise ValueError(
                f"{caminho}: {moeda} prices are not a list of numbers")
        try:
            precos = [float(p) for p in brutos]
        except OverflowError as e:      # a 400-digit integer price
            raise ValueError(
                f"{caminho}: non-positive/non-finite price in {moeda}") from e
        if any(not (p > 0) or p != p or p == float("inf") for p in precos):
            raise ValueError(
                f"{caminho}: non-positive/non-finite price in {moeda}")
        if not isinstance(item.get("fonte"), str) or not item["fonte"]:
            raise ValueError(f"{caminho}: {moeda} without source")
        series.append(SeriePrecos(moeda=moeda, precos=precos,
                                  fonte=item["fonte"]))
    tamanhos = {len(s.precos) for s in series}
    if len(tamanhos) != 1 or tamanhos == {0}:
        raise ValueError(f"{caminho}: different/empty lengths {tamanhos}")
    moedas = [s.moeda for s in series]
    if len(set(moedas)) != len(moedas):
        raise ValueError(f"{caminho}: duplicate coin in snapshot")
    return series
