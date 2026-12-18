"""Adversarial hunt 2026-12-18 (front A): third-party collectors
beyond klines. Every defect test below was measured failing on the
base (9b89005); the equivalence guard passes on the base too, so
valid live input is value-identical. No network: every answer is a
mock. Fictitious money only.
"""
import csv
import json
import math
from unittest.mock import patch

import pytest

from simulador import coorte_livro, data, livro_sombra, rede
from simulador.antigolpe import avaliar_risco
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.dex import buscar_pares_por_token
from simulador.portfolio import Carteira

DIA = 86_400_000
AGORA = 100 * DIA + 12 * 3_600_000
NAN = float("nan")


class _Resp:
    def __init__(self, status=200, payload=None, headers=None):
        self.status_code, self._p = status, payload
        self.headers = headers or {}

    def json(self):
        return self._p

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


# --- funding: a ban is not a host-rotation hint, a rate is a number ---

def test_funding_418_429_stop_the_source_no_host_or_coin_hammering():
    # Base: 418 for 2 coins made 10 calls (4 hosts + OKX, per coin),
    # exactly the workaround rede.py forbids; a ban retried is a
    # longer ban. OKX is a different provider and may still answer
    # once -- until it limits us too, then it stops for the cycle.
    chamadas = []

    def get(url, params=None, timeout=None):
        chamadas.append(url)
        return _Resp(418, {}, {"Retry-After": "600"})

    with patch("requests.get", side_effect=get):
        rates, fontes = data.buscar_funding_rates_com_fonte(
            ["bitcoin", "ethereum", "solana"])
    assert rates == {} and fontes == {}
    assert len([u for u in chamadas if "binance" in u]) == 1
    assert len([u for u in chamadas if "okx" in u]) == 1


def test_funding_nan_bool_absurd_and_wrong_symbol_never_priced():
    # Base: "NaN" -> nan cash on any open short, True -> 1.0 (100%
    # per 8h), "5.0" and an ETH answer for a BTC request all flowed
    # in as the bitcoin rate.
    for payload in ({"symbol": "BTCUSDT", "lastFundingRate": "NaN"},
                    {"symbol": "BTCUSDT", "lastFundingRate": "Infinity"},
                    {"symbol": "BTCUSDT", "lastFundingRate": True},
                    {"symbol": "BTCUSDT", "lastFundingRate": "5.0"},
                    {"symbol": "ETHUSDT", "lastFundingRate": "0.0001"}):
        def get(url, params=None, timeout=None, p=payload):
            return _Resp(200, p) if "binance" in url else _Resp(451, {})
        with patch("requests.get", side_effect=get):
            assert data.buscar_funding_rates(["bitcoin"]) == {}, payload


def test_funding_okx_error_code_and_wrong_instrument_refused():
    def get(url, params=None, timeout=None):
        if "binance" in url:
            return _Resp(451, {})
        return _Resp(200, {"code": "50011", "data": [
            {"instId": "ETH-USDT-SWAP", "fundingRate": "0.0002"}]})
    with patch("requests.get", side_effect=get):
        assert data.buscar_funding_rates_com_fonte(["bitcoin"]) == ({}, {})


# --- price collectors: corrupt answers skip the coin, never the cycle ---

def test_huge_ints_and_infinite_close_time_are_named_refusals():
    # Base: OverflowError escaped the ValueError refusal and killed
    # the whole cycle (JSON happily parses a 400-digit integer).
    for fn in (lambda: data._fechamentos_velas([[0, 0, 0, 0, 10 ** 400]]),
               lambda: data._fechamentos_velas([[10 ** 400, 0, 0, 0, "1"]]),
               lambda: data._fechamentos_e_atual([[10 ** 400, 10.0]], AGORA),
               lambda: data._separar_candle_aberto(
                   [[99 * DIA, 0, 0, 0, "10", 0, float("inf")]], AGORA),
               lambda: data._separar_candle_aberto(
                   [[99 * DIA, 0, 0, 0, "10", 0, True]], AGORA)):
        with pytest.raises(ValueError):
            fn()


def test_future_candle_is_not_the_live_price():
    # Base: a candle opening 30 days from now priced the coin at 999.
    velas = [[99 * DIA, 0, 0, 0, "10", 0, 100 * DIA - 1],
             [130 * DIA, 0, 0, 0, "999", 0, 131 * DIA - 1]]
    with pytest.raises(ValueError):
        data._separar_candle_aberto(velas, AGORA)


def test_historical_window_candle_after_end_without_close_time():
    # Base: the after-end check only read close_time, so a candle
    # opening 9 days past the window (no close_time) extended it.
    velas = [[0, 0, 0, 0, "100"], [10 * DIA, 0, 0, 0, "999"]]
    with patch("requests.get", return_value=_Resp(200, velas)), \
            patch("time.sleep"):
        assert data.buscar_precos_binance(
            ["bitcoin"], dias=2, ate_ms=DIA) == []


def test_http_500_connection_and_malformed_200_skip_coin_not_cycle():
    # Base: Binance 500 / connection error crashed the cycle before
    # the whole-cycle fallback could ever run; CoinGecko 200 {}
    # crashed with KeyError. A dead coin is absent, never invented.
    velas = [[0, 0, 0, 0, "100", 0, DIA - 1]]

    def get(url, params=None, timeout=None):
        if params["symbol"] == "BTCUSDT":
            return _Resp(500, {})
        return _Resp(200, velas)

    with patch("requests.get", side_effect=get), patch("time.sleep"):
        series = data.buscar_precos_binance(["bitcoin", "ethereum"],
                                            dias=1, agora_ms=AGORA)
    assert [s.moeda for s in series] == ["ethereum"]
    with patch("requests.get", side_effect=ConnectionError("down")), \
            patch("time.sleep"):
        assert data.buscar_precos_binance(["bitcoin"], dias=1) == []
    with patch("requests.get", return_value=_Resp(200, {})), \
            patch("time.sleep"):
        assert data.buscar_precos_coingecko(["bitcoin"], dias=2) == []


def test_snapshot_huge_int_price_named_refusal(tmp_path):
    caminho = tmp_path / "s.json"
    caminho.write_text(json.dumps({"series": [
        {"moeda": "bitcoin", "fonte": "x", "precos": [10 ** 400]}]}))
    with pytest.raises(ValueError):
        data.carregar_snapshot(caminho)


def test_retry_after_zero_or_past_never_retries_immediately():
    # Base: 429 + Retry-After 0/-5/a past date waited 0s, three
    # immediate requests into a per-IP limit. Retry-After is a
    # floor; our own backoff is the other floor.
    for cabecalho in ("0", "-5", "1", "Wed, 01 Jan 2020 00:00:00 GMT"):
        d = rede.decidir(429, {"Retry-After": cabecalho}, tentativa=1)
        assert d.acao == "tentar_de_novo" and d.espera_s >= 20.0, cabecalho
    assert rede.decidir(429, {"Retry-After": "90"}, 0).espera_s == 90.0


# --- DEX + anti-scam: an approved pair must have a price ---

_BOM = {"preco_usd": 1.5, "liquidez_usd": 500_000, "volume_24h": 100_000,
        "idade_par_dias": 30, "variacao_24h_pct": 5.0,
        "market_cap": 10_000_000, "fdv": 10_000_000, "tx_24h": 500}


def test_antiscam_corrupt_price_and_negative_fields_reject_by_name():
    # Base: preco_usd was not gated at all -- NaN/0/-3 approved, as
    # were -500 transactions and a negative market cap; a 400-digit
    # liquidity crashed math.isfinite with OverflowError.
    for campo, valor in (("preco_usd", NAN), ("preco_usd", 0.0),
                         ("preco_usd", -3.0), ("preco_usd", True),
                         ("tx_24h", -500), ("market_cap", -10_000_000),
                         ("fdv", -1), ("liquidez_usd", 10 ** 400)):
        r = avaliar_risco({**_BOM, campo: valor})
        assert r["aprovado"] is False and r["motivos_reprovacao"], campo


def _par_json(**kw):
    item = {"chainId": "solana", "dexId": "raydium",
            "baseToken": {"address": "TOK", "symbol": "X"},
            "quoteToken": {"address": "Q", "symbol": "SOL"},
            "priceUsd": "1.5", "liquidity": {"usd": 500_000},
            "volume": {"h24": 100_000}, "marketCap": 10_000_000,
            "fdv": 10_000_000, "pairCreatedAt": 1_700_000_000_000,
            "txns": {"h24": {"buys": 100, "sells": 80}},
            "priceChange": {"h24": 5}}
    item.update(kw)
    return item


def test_dex_bool_price_and_creation_do_not_become_old_and_priced():
    # Base: priceUsd=true -> US$ 1.0 and pairCreatedAt=true -> a
    # 20,805-day-old pair; the pair passed the anti-scam filter.
    item = _par_json(priceUsd=True, pairCreatedAt=True)
    with patch("requests.get", return_value=_Resp(200, {"pairs": [item]})):
        pares = buscar_pares_por_token("TOK")
    assert len(pares) == 1
    assert avaliar_risco(pares[0].como_dicionario())["aprovado"] is False


def test_dex_token_search_refuses_another_tokens_pairs():
    # Base: an answer about a different token was shown as the
    # requested token's pairs. The token may sit on either side.
    errado = _par_json(baseToken={"address": "OTHER", "symbol": "Y"})
    certo_quote = _par_json(baseToken={"address": "Z", "symbol": "Z"},
                            quoteToken={"address": "TOK", "symbol": "X"})
    with patch("requests.get",
               return_value=_Resp(200, {"pairs": [errado, certo_quote]})):
        pares = buscar_pares_por_token("TOK")
    assert [p.par for p in pares] == ["Z/X"]


# --- shadow book: it feeds the live cohort's mid/spread ---

def _livro(tmp_path, dados, status=200):
    caminho = tmp_path / "l.csv"
    r = livro_sombra.registrar_livro_sombra(
        [SeriePrecos("bitcoin", [100.0], fonte="binance", preco_atual=100.0)],
        caminho, "2026-12-18T01:00:00+00:00",
        http_get=lambda *a, **k: _Resp(status, dados))
    linhas = list(csv.DictReader(caminho.open())) if caminho.exists() else []
    return r, linhas


def test_book_bool_zero_quantity_duplicate_and_huge_int_refused(tmp_path):
    # Base, all estado=ok (and the cohort reads ok rows as its mid):
    # bidPrice=true -> mid 1.5; zero quantity both sides -> a phantom
    # book with US$ 0 depth; a duplicated symbol -> the LAST row won
    # (mid 10,000); a 400-digit bid crashed with OverflowError.
    casos = [
        [{"symbol": "BTCUSDT", "bidPrice": True, "bidQty": "1",
          "askPrice": "2", "askQty": "1"}],
        [{"symbol": "BTCUSDT", "bidPrice": "99", "bidQty": "0",
          "askPrice": "101", "askQty": "0"}],
        [{"symbol": "BTCUSDT", "bidPrice": "99", "bidQty": "1",
          "askPrice": "101", "askQty": "1"},
         {"symbol": "BTCUSDT", "bidPrice": "9999", "bidQty": "1",
          "askPrice": "10001", "askQty": "1"}],
        [{"symbol": "BTCUSDT", "bidPrice": 10 ** 400, "bidQty": "1",
          "askPrice": "2", "askQty": "1"}],
    ]
    for i, dados in enumerate(casos):
        r, linhas = _livro(tmp_path / str(i), dados)
        assert r["ok"] == 0 and linhas[0]["estado"] == "recusado", i
        assert linhas[0]["mid"] == ""


def test_book_http_failure_is_a_gap_row_not_a_crash(tmp_path):
    # The module promises "a timeout ... records the gap"; base let
    # raise_for_status escape, so no row was written at all.
    r, linhas = _livro(tmp_path, {}, status=500)
    assert r["ok"] == 0 and linhas[0]["estado"] == "ausente"
    assert linhas[0]["motivo"]


def test_book_absurd_row_count_refused_whole(tmp_path):
    dados = [{"symbol": f"S{i}USDT", "bidPrice": "1", "bidQty": "1",
              "askPrice": "2", "askQty": "1"} for i in range(10_001)]
    r, linhas = _livro(tmp_path, dados)
    assert r["ok"] == 0 and "ceiling" in linhas[0]["motivo"]


def test_book_summary_corrupt_spread_is_a_gap_never_nan(tmp_path):
    caminho = tmp_path / "l.csv"
    caminho.write_text(
        "quando,moeda,estado,spread_pct\n"
        "t1,bitcoin,ok,0.0002\nt2,bitcoin,ok,NaN\n"
        "t3,bitcoin,ok,lixo\nt4,bitcoin,ok,-0.5\n")
    m = livro_sombra.resumo_livro(caminho)["moedas"]["bitcoin"]
    assert m["ok"] == 1 and m["lacunas"] == 3
    assert m["spread_mediano_bps"] == 2.0


# --- cohort ledger: NaN must not reconcile (live sample; valid same) ---

def test_cohort_reconciliation_refuses_nan_position_and_average_price():
    # Base: every comparison with NaN is False, so a NaN quantity
    # (and a NaN preco_medio, which stops read) PASSED the gate that
    # says "the cycle adds up or it is not written".
    for pos in ({"qtd": NAN, "preco_medio": 100.0},
                {"qtd": 1.0, "preco_medio": NAN},
                {"qtd": True, "preco_medio": 100.0}):
        carteira = Carteira(config=Config())
        carteira.posicoes = {"bitcoin": pos}
        with pytest.raises(coorte_livro.ErroReconciliacao):
            coorte_livro.reconciliar_ciclo(
                caixa_antes=carteira.caixa_usd,
                posicoes_antes={"bitcoin": {"qtd": 1.0}},
                carteira=carteira, eventos=[])


# --- equivalence: valid input value-identical (passes on the base) ---

def test_valid_collector_inputs_unchanged(tmp_path):
    def get(url, params=None, timeout=None):
        if "binance" in url:
            return _Resp(200, {"symbol": "BTCUSDT",
                               "lastFundingRate": "0.00010000"})
        raise AssertionError("primary answered")
    with patch("requests.get", side_effect=get):
        assert data.buscar_funding_rates_com_fonte(["bitcoin"]) == (
            {"bitcoin": 0.0001}, {"bitcoin": "binance"})

    def get_okx(url, params=None, timeout=None):
        if "binance" in url:
            return _Resp(451, {})
        return _Resp(200, {"code": "0", "data": [
            {"instId": "BTC-USDT-SWAP",
             "fundingRate": "0.0000888841863933"}]})
    with patch("requests.get", side_effect=get_okx):
        assert data.buscar_funding_rates_com_fonte(["bitcoin"]) == (
            {"bitcoin": 0.0000888841863933}, {"bitcoin": "okx"})

    v = lambda d, c: [d * DIA, 0, 0, 0, str(c), 0, (d + 1) * DIA - 1]  # noqa: E731
    assert data._separar_candle_aberto(
        [v(98, 100.12345), v(99, 101.0), v(100, 102.5)], AGORA) == (
        [100.1235, 101.0], 102.5)
    assert rede.decidir(429, {"Retry-After": "90"}, 0).espera_s == 90.0
    assert rede.decidir(429, {}, 1).espera_s == 20.0
    assert rede.decidir(418, {"Retry-After": "600"}, 0).acao == "parar_fonte"

    r = avaliar_risco(_BOM)
    assert r["aprovado"] is True and r["risco"] == "low" \
        and r["motivos_reprovacao"] == [] and r["alertas"] == []
    with patch("requests.get",
               return_value=_Resp(200, {"pairs": [_par_json()]})):
        par = buscar_pares_por_token("TOK")[0]
    assert (par.par, par.preco_usd, par.liquidez_usd, par.tx_24h) == \
        ("X/SOL", 1.5, 500_000.0, 180)

    r, linhas = _livro(tmp_path, [{"symbol": "BTCUSDT", "bidPrice": "99.99",
                                   "bidQty": "2", "askPrice": "100.01",
                                   "askQty": "3"}])
    assert r["ok"] == 1 and float(linhas[0]["mid"]) == 100.0
    assert float(linhas[0]["spread_bps"]) == 2.0
    assert float(linhas[0]["profundidade_topo_usd"]) == 199.98

    carteira = Carteira(config=Config())
    carteira.posicoes = {"bitcoin": {"qtd": 1.5, "preco_medio": 100.0}}
    coorte_livro.reconciliar_ciclo(          # valid: must not raise
        caixa_antes=carteira.caixa_usd,
        posicoes_antes={"bitcoin": {"qtd": 1.5, "preco_medio": 100.0}},
        carteira=carteira, eventos=[])
    assert math.isfinite(carteira.caixa_usd)


def test_cohort_replay_never_certifies_a_nan_wallet():
    # Measured: a tape whose last wallet holds a NaN quantity
    # replayed ok=True (abs(NaN) > 1e-6 is False).
    linhas = [{"eventos": [], "carteira_depois": {
        "caixa_usd": 10_000.0,
        "posicoes": {"bitcoin": {"qtd": NAN, "preco_medio": 100.0}}}}]
    r = coorte_livro.replay(linhas, 10_000.0)
    assert r["ok"] is False and r["divergencias"]
