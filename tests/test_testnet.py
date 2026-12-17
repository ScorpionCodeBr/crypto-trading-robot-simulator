"""Offline testnet guard tests (gate P2 preparation, 2026-12-16).

Hand-written literal expectations against the registered numbers:
capital US$ 10,000; per-coin cap 4% = US$ 400; reserve floor 20% =
US$ 2,000; short cap 8% = US$ 800; daily loss limit 10% = US$ 1,000.
No network, no key, no account — the module under test has none.
"""
import math
import re

import pytest

from simulador.config import Config
from simulador.testnet import (
    GuardContext,
    OrderIntent,
    build_unsigned_order_payload,
    build_unsigned_quantity_payload,
    build_unsigned_quantity_payload_from_exchange_info,
    build_unsigned_quantity_payload_from_exchange_info_document,
    client_order_id,
    extract_lot_filters,
    extract_market_lot_filters,
    extract_price_filter,
    select_symbol_entry,
    validate_market_order_allowed,
    validate_price_against_filter,
    validate_symbol_assets,
    validate_spot_permission,
    validate_spot_trading_allowed,
    validate_endpoint,
    validate_order_intent,
    validate_request_timing,
)

CASH = 10_000.0


def buy(notional=400.0, **kw):
    base = dict(side="buy", symbol="BTCUSDT", notional_usd=notional,
                reference="ciclo-1-controle-btc")
    base.update(kw)
    return OrderIntent(**base)


def ctx(**kw):
    base = dict(cash_usd=CASH)
    base.update(kw)
    return GuardContext(**base)


# --- endpoint allowlist -------------------------------------------------

def test_spot_and_futures_testnet_hosts_accepted():
    spot = validate_endpoint("https://testnet.binance.vision")
    assert spot.ok and spot.environment == "spot_testnet" and spot.reasons == ()
    fut = validate_endpoint("https://testnet.binancefuture.com/fapi/v1/order")
    assert fut.ok and fut.environment == "futures_testnet"
    assert validate_endpoint("https://testnet.binance.vision:443/api/v3/order").ok


@pytest.mark.parametrize("url", [
    "https://api.binance.com",                       # mainnet spot
    "https://fapi.binance.com",                      # mainnet futures
    "https://demo-api.binance.com",                  # demo: not allowlisted
    "https://demo-fapi.binance.com",                 # demo: not allowlisted
    "https://testnet.binance.vision.evil.example",   # suffix spoof
    "https://evil-testnet.binance.vision",           # prefix spoof
    "https://testnet.binance.vision.",               # trailing dot
    "https://testnet.binancefuture.com.evil.example",
    "https://127.0.0.1",
    "https://[::1]",
    "https://xn--testnet-9ua.binance.vision",        # punycode lookalike
])
def test_mainnet_and_lookalike_hosts_refused(url):
    result = validate_endpoint(url)
    assert not result.ok
    assert "endpoint_not_allowlisted" in result.codes


@pytest.mark.parametrize("url,codes", [
    ("http://testnet.binance.vision", {"endpoint_not_https"}),
    ("https://user:pass@testnet.binance.vision", {"endpoint_credentials"}),
    ("https://testnet.binance.vision?x=1", {"endpoint_query"}),
    ("https://testnet.binance.vision#frag", {"endpoint_fragment"}),
    ("https://testnet.binance.vision:8443", {"endpoint_port"}),
    ("https://testnet.binance.vision/api/../secret", {"endpoint_path"}),
    ("https://testnet.binance.vision//api", {"endpoint_path"}),
    ("https://testnet.binance.vision\\@evil.example", {"endpoint_backslash"}),
    (" https://testnet.binance.vision", {"endpoint_whitespace"}),
    ("", {"endpoint_not_a_url"}),
    (None, {"endpoint_not_a_url"}),
    (12345, {"endpoint_not_a_url"}),
])
def test_malformed_endpoints_refused(url, codes):
    result = validate_endpoint(url)
    assert not result.ok
    assert codes <= set(result.codes)


# --- opening long: cap and reserve boundaries ---------------------------

def test_buy_at_exact_per_coin_cap_accepted_one_cent_over_refused():
    assert validate_order_intent(buy(400.0), ctx()).ok
    over = validate_order_intent(buy(400.01), ctx())
    assert not over.ok and "per_coin_cap_exceeded" in over.codes


def test_existing_position_counts_toward_cap():
    # US$ 250 already held + US$ 150 = US$ 400 cap exactly: ok.
    assert validate_order_intent(buy(150.0), ctx(existing_position_usd=250.0)).ok
    over = validate_order_intent(buy(150.01), ctx(existing_position_usd=250.0))
    assert not over.ok and "per_coin_cap_exceeded" in over.codes


def test_reserve_floor_boundary():
    # Cash US$ 2,400 - buy US$ 400 = US$ 2,000 floor exactly: ok.
    assert validate_order_intent(buy(400.0), ctx(cash_usd=2_400.0)).ok
    # One cent less cash breaches the US$ 2,000 floor.
    under = validate_order_intent(buy(400.0), ctx(cash_usd=2_399.99))
    assert not under.ok and "reserve_floor_breached" in under.codes


# --- kill switch and daily loss limit -----------------------------------

def test_kill_switch_blocks_opening_but_never_closing():
    blocked = validate_order_intent(buy(), ctx(kill_switch_active=True))
    assert not blocked.ok and "kill_switch_active" in blocked.codes
    close = OrderIntent(side="sell", symbol="BTCUSDT", notional_usd=400.0,
                        reference="ciclo-2-fecha-btc", reduce_only=True)
    assert validate_order_intent(
        close, ctx(kill_switch_active=True, existing_position_usd=400.0)).ok


def test_daily_loss_limit_boundary():
    # Limit is US$ 1,000 (10% of US$ 10,000): 999.99 still opens...
    assert validate_order_intent(buy(), ctx(loss_today_usd=999.99)).ok
    # ...exactly at the limit, opening stops; closing still works.
    blocked = validate_order_intent(buy(), ctx(loss_today_usd=1_000.0))
    assert not blocked.ok and "daily_loss_limit_reached" in blocked.codes
    close = OrderIntent(side="sell", symbol="BTCUSDT", notional_usd=400.0,
                        reference="ciclo-3-fecha-btc", reduce_only=True)
    assert validate_order_intent(
        close, ctx(loss_today_usd=5_000.0, existing_position_usd=400.0)).ok


# --- shorts: suspension, shortable set, cap -----------------------------

def open_short(notional=800.0, symbol="BTCUSDT"):
    return OrderIntent(side="sell", symbol=symbol, notional_usd=notional,
                       reference="ciclo-4-short", short=True)


def test_new_shorts_suspended_while_funding_unverified():
    # Default Config: funding_verificado is False (gate P0.3).
    result = validate_order_intent(open_short(), ctx())
    assert not result.ok
    assert "shorts_suspended_funding_unverified" in result.codes


def test_short_cap_boundary_when_funding_verified():
    # Fixture only: the real config stays unverified; this proves the
    # cap arithmetic the guard will apply once funding is verified.
    config = Config(funding_verificado=True)
    assert validate_order_intent(open_short(800.0), ctx(config=config)).ok
    over = validate_order_intent(open_short(800.01), ctx(config=config))
    assert not over.ok and "short_cap_exceeded" in over.codes


@pytest.mark.parametrize("symbol", ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"])
def test_four_shortable_symbols(symbol):
    config = Config(funding_verificado=True)
    assert validate_order_intent(open_short(100.0, symbol), ctx(config=config)).ok


@pytest.mark.parametrize("symbol", ["ADAUSDT", "DOGEUSDT", "XRPUSDT"])
def test_non_shortable_symbol_refused_for_short(symbol):
    config = Config(funding_verificado=True)
    result = validate_order_intent(open_short(100.0, symbol), ctx(config=config))
    assert not result.ok and "short_not_shortable" in result.codes


def test_closing_a_short_allowed_even_while_suspended():
    close = OrderIntent(side="buy", symbol="BTCUSDT", notional_usd=800.0,
                        reference="ciclo-5-fecha-short",
                        reduce_only=True, short=True)
    assert validate_order_intent(
        close, ctx(existing_position_usd=800.0, kill_switch_active=True)).ok


# --- adversarial intent fields ------------------------------------------

@pytest.mark.parametrize("notional", [0.0, -1.0, math.nan, math.inf, -math.inf,
                                      "400", True, None])
def test_bad_notional_refused_without_raising(notional):
    result = validate_order_intent(buy(notional), ctx())
    assert not result.ok and "notional_invalid" in result.codes


@pytest.mark.parametrize("leverage", [2.0, 1.5, 0.0, -1.0, math.nan, "1"])
def test_any_leverage_but_exactly_1x_refused(leverage):
    result = validate_order_intent(buy(leverage=leverage), ctx())
    assert not result.ok and "leverage_refused" in result.codes


@pytest.mark.parametrize("symbol", ["btcusdt", "BTC", "BTC/USDT", "BTCUSDT ",
                                    "USDCUSDT", "", None, 42])
def test_bad_symbol_refused(symbol):
    result = validate_order_intent(buy(symbol=symbol), ctx())
    assert not result.ok


@pytest.mark.parametrize("side", ["hold", "", None, 1])
def test_bad_side_refused(side):
    result = validate_order_intent(buy(side=side), ctx())
    assert not result.ok and "side_invalid" in result.codes


def test_incoherent_combinations_refused():
    # Buy flagged short but not closing; sell flagged short AND closing.
    for intent in (buy(short=True),
                   OrderIntent(side="sell", symbol="BTCUSDT", notional_usd=10.0,
                               reference="r-1", short=True, reduce_only=True),
                   OrderIntent(side="sell", symbol="BTCUSDT", notional_usd=10.0,
                               reference="r-2")):  # sell, neither close nor short
        result = validate_order_intent(intent, ctx(existing_position_usd=400.0))
        assert not result.ok and "intent_incoherent" in result.codes


def test_reduce_only_cannot_exceed_or_invent_a_position():
    close = OrderIntent(side="sell", symbol="BTCUSDT", notional_usd=400.01,
                        reference="ciclo-6-fecha", reduce_only=True)
    over = validate_order_intent(close, ctx(existing_position_usd=400.0))
    assert not over.ok and "reduce_only_exceeds_position" in over.codes
    nothing = validate_order_intent(close, ctx(existing_position_usd=0.0))
    assert not nothing.ok and "reduce_only_exceeds_position" in nothing.codes


def test_dict_intent_and_typo_field_refused():
    ok = validate_order_intent(
        {"side": "buy", "symbol": "ETHUSDT", "notional_usd": 400.0,
         "reference": "ciclo-7-eth"}, ctx())
    assert ok.ok
    typo = validate_order_intent(
        {"side": "buy", "symbol": "ETHUSDT", "notional_usd": 400.0,
         "reference": "ciclo-7-eth", "reduceonly": True}, ctx())
    assert not typo.ok and "intent_unknown_fields" in typo.codes
    missing = validate_order_intent({"side": "buy"}, ctx())
    assert not missing.ok and "intent_missing_fields" in missing.codes


def test_bad_context_fails_closed():
    for context in (ctx(cash_usd=math.nan), ctx(cash_usd=-5.0),
                    ctx(loss_today_usd=-1.0), ctx(kill_switch_active="yes"),
                    "not-a-context", None):
        assert not validate_order_intent(buy(), context).ok


def test_multiple_reasons_reported_together():
    result = validate_order_intent(
        buy(999.0), ctx(cash_usd=2_100.0, kill_switch_active=True,
                        loss_today_usd=2_000.0))
    assert {"kill_switch_active", "daily_loss_limit_reached",
            "per_coin_cap_exceeded", "reserve_floor_breached"} <= set(result.codes)


# --- idempotency ----------------------------------------------------------

def test_client_order_id_stable_and_exchange_safe():
    first = client_order_id(buy())
    assert first == client_order_id(buy())
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,36}", first)
    assert first.startswith("simtn-") and len(first) == 30


def test_client_order_id_changes_with_any_field():
    base = client_order_id(buy())
    variants = [
        buy(399.99),
        buy(symbol="ETHUSDT"),
        buy(reference="ciclo-2-controle-btc"),   # new decision, new id
        buy(side="sell", reduce_only=True),
        buy(side="sell", short=True),
    ]
    assert all(client_order_id(v) != base for v in variants)
    assert len({client_order_id(v) for v in variants}) == len(variants)


def test_client_order_id_refuses_malformed_intent():
    with pytest.raises(ValueError):
        client_order_id(buy(notional_usd=math.nan))
    with pytest.raises(ValueError):
        client_order_id({"side": "buy"})


# --- unsigned order payload (rehearsal only) ------------------------------
# Literal expectations: a US$ 400 spot buy is the registered 4% cap on
# US$ 10,000; payloads carry no timestamp/signature/credential fields.

SPOT = "https://testnet.binance.vision/api/v3/order"
FUTURES = "https://testnet.binancefuture.com/fapi/v1/order"


def test_payload_for_approved_spot_buy_is_unsigned_and_exact():
    payload = build_unsigned_order_payload(buy(), ctx(), SPOT)
    client_id = payload.pop("newClientOrderId")
    assert payload == {
        "environment": "spot_testnet",
        "symbol": "BTCUSDT",
        "side": "BUY",
        "type": "MARKET",
        "notionalUsd": "400.00",
        "reduceOnly": False,
        "unsigned": True,
    }
    assert re.fullmatch(r"simtn-[0-9a-f]{24}", client_id)
    # Same decision rehearsed twice -> same id (retry-safe).
    again = build_unsigned_order_payload(buy(), ctx(), SPOT)
    assert again["newClientOrderId"] == client_id


def test_payload_refuses_mainnet_and_guard_rejections():
    with pytest.raises(ValueError, match="endpoint_not_allowlisted"):
        build_unsigned_order_payload(buy(), ctx(), "https://api.binance.com")
    with pytest.raises(ValueError, match="kill_switch_active"):
        build_unsigned_order_payload(
            buy(), ctx(kill_switch_active=True), SPOT)
    with pytest.raises(ValueError, match="per_coin_cap_exceeded"):
        build_unsigned_order_payload(buy(400.01), ctx(), SPOT)


def test_payload_book_must_match_endpoint():
    close_long = buy(side="sell", reduce_only=True)
    with pytest.raises(ValueError, match="endpoint_book_mismatch"):
        build_unsigned_order_payload(
            close_long, ctx(existing_position_usd=400.0), FUTURES)
    close_short = OrderIntent(
        side="buy", symbol="ETHUSDT", notional_usd=300.0,
        reference="ciclo-9-fecha-short-eth", reduce_only=True, short=True)
    with pytest.raises(ValueError, match="endpoint_book_mismatch"):
        build_unsigned_order_payload(
            close_short, ctx(existing_position_usd=300.0), SPOT)


def test_payload_close_short_on_futures_and_new_short_still_suspended():
    close_short = OrderIntent(
        side="buy", symbol="ETHUSDT", notional_usd=300.0,
        reference="ciclo-9-fecha-short-eth", reduce_only=True, short=True)
    # Kill switch on: closing must still rehearse (never trap a position).
    payload = build_unsigned_order_payload(
        close_short,
        ctx(existing_position_usd=300.0, kill_switch_active=True), FUTURES)
    assert payload["environment"] == "futures_testnet"
    assert payload["side"] == "BUY" and payload["reduceOnly"] is True
    assert payload["leverage"] == 1 and payload["notionalUsd"] == "300.00"
    open_short = OrderIntent(
        side="sell", symbol="ETHUSDT", notional_usd=300.0,
        reference="ciclo-9-abre-short-eth", short=True)
    with pytest.raises(
            ValueError, match="shorts_suspended_funding_unverified"):
        build_unsigned_order_payload(open_short, ctx(), FUTURES)


# --- notional -> quantity conversion (rehearsal only) ---------------------
# Hand-computed literals: 400/30000 = 0.013333..., floored to step
# 0.00001 -> 0.01333, worth 0.01333*30000 = 399.90, remainder 0.10.
# 300/1378.47 = 0.21764..., floored to step 0.001 -> 0.217, worth
# 0.217*1378.47 = 299.12799, remainder 0.87201.

from decimal import Decimal

from simulador.testnet import convert_notional_to_quantity


def test_quantity_conversion_floors_and_never_exceeds_notional():
    conv = convert_notional_to_quantity("400", "30000", "0.00001")
    assert conv.quantity == "0.01333"
    assert conv.effective_notional_usd == "399.9"
    assert conv.remainder_usd == "0.1"
    conv = convert_notional_to_quantity("300", "1378.47", "0.001")
    assert conv.quantity == "0.217"
    assert conv.effective_notional_usd == "299.12799"
    assert conv.remainder_usd == "0.87201"
    # Invariant oracle (not the implementation's formula): effective
    # notional never exceeds the approved notional, remainder is
    # non-negative and smaller than one step's worth, and the
    # quantity is a whole multiple of the step.
    for notional, price, step in [
            ("400", "44038.21", "0.00001"), ("800", "54.2", "0.01"),
            ("40", "0.2802", "1"), ("400", "430.45", "0.001")]:
        conv = convert_notional_to_quantity(notional, price, step)
        assert Decimal(conv.effective_notional_usd) <= Decimal(notional)
        assert Decimal(0) <= Decimal(conv.remainder_usd) \
            < Decimal(step) * Decimal(price)
        assert Decimal(conv.quantity) % Decimal(step) == 0


def test_quantity_conversion_refuses_below_minimums_and_bad_inputs():
    # Step 0.01 at 30000: floored qty 0.01 is worth 300 < 350 minimum.
    with pytest.raises(ValueError, match="quantity_below_min_notional"):
        convert_notional_to_quantity(
            "400", "30000", "0.01", min_notional_usd="350")
    with pytest.raises(ValueError, match="quantity_below_min_qty"):
        convert_notional_to_quantity("400", "30000", "0.00001",
                                     min_qty="0.02")
    # Notional smaller than one step's worth floors to zero: refused.
    with pytest.raises(ValueError, match="quantity_below_min_qty"):
        convert_notional_to_quantity("10", "30000", "0.001")
    for args in [("400", "0", "0.001"), ("400", "30000", "0"),
                 ("-400", "30000", "0.001"), ("400", "nan", "0.001"),
                 (True, "30000", "0.001"), ("400", "30000", "inf")]:
        with pytest.raises(ValueError, match="_invalid"):
            convert_notional_to_quantity(*args)


def test_quantity_payload_joins_guard_and_floored_conversion():
    # Hand literal: US$ 400 at 30000, step 0.00001 -> 0.01333 BTC,
    # effective 399.9, remainder 0.1 (never above the approved 400).
    payload = build_unsigned_quantity_payload(
        buy(), GuardContext(cash_usd=CASH),
        "https://testnet.binance.vision", "30000", "0.00001")
    assert payload["quantity"] == "0.01333"
    assert payload["effectiveNotionalUsd"] == "399.9"
    assert payload["remainderUsd"] == "0.1"
    assert payload["notionalUsd"] == "400.00"
    assert payload["unsigned"] is True
    assert Decimal(payload["effectiveNotionalUsd"]) \
        + Decimal(payload["remainderUsd"]) == Decimal("400")


def test_quantity_payload_refuses_guard_or_conversion_failure():
    ctx = GuardContext(cash_usd=CASH)
    # Guard refusal (over the US$ 400 per-coin cap): no payload shaped.
    with pytest.raises(ValueError, match="per_coin_cap_exceeded"):
        build_unsigned_quantity_payload(
            buy(401.0), ctx, "https://testnet.binance.vision",
            "30000", "0.00001")
    # Mainnet refused even with valid conversion inputs.
    with pytest.raises(ValueError, match="endpoint_not_allowlisted"):
        build_unsigned_quantity_payload(
            buy(), ctx, "https://api.binance.com", "30000", "0.00001")
    # Conversion refusal (below min notional): never rounded up.
    with pytest.raises(ValueError, match="quantity_below_min_notional"):
        build_unsigned_quantity_payload(
            buy(), ctx, "https://testnet.binance.vision",
            "30000", "0.01", min_notional_usd="350")
    # Opening a new short still refused while funding is unverified.
    short = OrderIntent(side="sell", symbol="ETHUSDT", notional_usd=300.0,
                        reference="ciclo-1-short-eth", short=True)
    with pytest.raises(ValueError,
                       match="shorts_suspended_funding_unverified"):
        build_unsigned_quantity_payload(
            short, ctx, "https://testnet.binancefuture.com",
            "1378.47", "0.001")


# --- exchangeInfo lot filters (hand-written entries, no network) --------

def spot_entry(**over):
    entry = {
        "symbol": "BTCUSDT",
        "status": "TRADING",
        "baseAsset": "BTC",
        "quoteAsset": "USDT",
        "orderTypes": ["LIMIT", "LIMIT_MAKER", "MARKET"],
        "isSpotTradingAllowed": True,
        "permissions": ["SPOT", "MARGIN"],
        "filters": [
            {"filterType": "PRICE_FILTER", "minPrice": "0.01000000",
             "maxPrice": "1000000.00000000", "tickSize": "0.01000000"},
            {"filterType": "LOT_SIZE", "minQty": "0.00001000",
             "maxQty": "9000.00000000", "stepSize": "0.00001000"},
            {"filterType": "MARKET_LOT_SIZE", "minQty": "0.00001000",
             "maxQty": "9000.00000000", "stepSize": "0.00001000"},
            {"filterType": "NOTIONAL", "minNotional": "5.00000000",
             "maxNotional": "9000000.00000000"},
        ],
    }
    entry.update(over)
    return entry


def test_extract_lot_filters_spot_and_futures_shapes():
    # Spot shape (NOTIONAL/minNotional), values normalized by hand.
    f = extract_lot_filters(spot_entry())
    assert (f.symbol, f.step_size, f.min_qty, f.max_qty,
            f.min_notional_usd) == ("BTCUSDT", "0.00001", "0.00001",
                                    "9000", "5")
    # Futures shape (MIN_NOTIONAL/notional), no maxQty carried.
    fut = spot_entry(filters=[
        {"filterType": "LOT_SIZE", "minQty": "0.001",
         "stepSize": "0.001"},
        {"filterType": "MIN_NOTIONAL", "notional": "5"},
    ])
    f = extract_lot_filters(fut)
    assert (f.step_size, f.min_qty, f.max_qty,
            f.min_notional_usd) == ("0.001", "0.001", None, "5")


def test_extract_lot_filters_refuses_missing_or_contradictory():
    with pytest.raises(ValueError, match="exchange_info_not_trading"):
        extract_lot_filters(spot_entry(status="HALT"))
    with pytest.raises(ValueError, match="exchange_info_lot_size_missing"):
        extract_lot_filters(spot_entry(filters=[
            {"filterType": "NOTIONAL", "minNotional": "5"}]))
    with pytest.raises(ValueError,
                       match="exchange_info_min_notional_missing"):
        extract_lot_filters(spot_entry(filters=[
            {"filterType": "LOT_SIZE", "minQty": "0.00001",
             "stepSize": "0.00001"}]))
    with pytest.raises(ValueError, match="exchange_info_filter_duplicated"):
        extract_lot_filters(spot_entry(filters=[
            {"filterType": "LOT_SIZE", "minQty": "0.00001",
             "stepSize": "0.00001"},
            {"filterType": "LOT_SIZE", "minQty": "0.001",
             "stepSize": "0.001"},
            {"filterType": "NOTIONAL", "minNotional": "5"}]))
    with pytest.raises(ValueError,
                       match="exchange_info_min_notional_disagrees"):
        extract_lot_filters(spot_entry(filters=[
            {"filterType": "LOT_SIZE", "minQty": "0.00001",
             "stepSize": "0.00001"},
            {"filterType": "MIN_NOTIONAL", "minNotional": "10"},
            {"filterType": "NOTIONAL", "minNotional": "5"}]))
    with pytest.raises(ValueError, match="step_size_invalid"):
        extract_lot_filters(spot_entry(filters=[
            {"filterType": "LOT_SIZE", "minQty": "0", "stepSize": "0"},
            {"filterType": "NOTIONAL", "minNotional": "5"}]))


def test_quantity_payload_from_exchange_info_joins_all_three():
    ctx = GuardContext(cash_usd=CASH)
    # Same hand literal as the converter test, now via entry filters:
    # US$ 400 at 30000, step 0.00001 -> 0.01333, effective 399.9.
    payload = build_unsigned_quantity_payload_from_exchange_info(
        buy(), ctx, "https://testnet.binance.vision", "30000",
        spot_entry())
    assert payload["quantity"] == "0.01333"
    assert payload["effectiveNotionalUsd"] == "399.9"
    assert payload["remainderUsd"] == "0.1"
    assert payload["unsigned"] is True
    # Filters for another symbol are refused, never applied.
    with pytest.raises(ValueError, match="exchange_info_symbol_mismatch"):
        build_unsigned_quantity_payload_from_exchange_info(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            spot_entry(symbol="ETHUSDT"))
    # Floored quantity above MARKET_LOT_SIZE maxQty is refused.
    tiny_max = spot_entry(filters=[
        {"filterType": "PRICE_FILTER", "minPrice": "0.01",
         "maxPrice": "1000000", "tickSize": "0.01"},
        {"filterType": "LOT_SIZE", "minQty": "0.00001",
         "maxQty": "9000", "stepSize": "0.00001"},
        {"filterType": "MARKET_LOT_SIZE", "minQty": "0.00001",
         "maxQty": "0.001", "stepSize": "0.00001"},
        {"filterType": "NOTIONAL", "minNotional": "5"}])
    with pytest.raises(ValueError, match="quantity_above_max_qty"):
        build_unsigned_quantity_payload_from_exchange_info(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            tiny_max)
    # Guard refusal still wins before any filter is read.
    with pytest.raises(ValueError, match="per_coin_cap_exceeded"):
        build_unsigned_quantity_payload_from_exchange_info(
            buy(401.0), ctx, "https://testnet.binance.vision",
            "30000", spot_entry())


# --- whole exchangeInfo document (hand-written, no network) -------------

def exchange_info_doc(*entries):
    return {"timezone": "UTC", "symbols": list(entries)}


def test_select_symbol_entry_picks_the_named_entry_only():
    eth = spot_entry(symbol="ETHUSDT")
    doc = exchange_info_doc(eth, spot_entry())
    assert select_symbol_entry(doc, "BTCUSDT")["symbol"] == "BTCUSDT"
    assert select_symbol_entry(doc, "ETHUSDT") is eth


def test_select_symbol_entry_refuses_absent_duplicate_or_malformed():
    with pytest.raises(ValueError, match="exchange_info_symbol_absent"):
        select_symbol_entry(
            exchange_info_doc(spot_entry(symbol="ETHUSDT")), "BTCUSDT")
    # Present twice: never guess which entry's filters win.
    with pytest.raises(ValueError, match="exchange_info_symbol_duplicated"):
        select_symbol_entry(
            exchange_info_doc(spot_entry(), spot_entry()), "BTCUSDT")
    with pytest.raises(ValueError,
                       match="exchange_info_document_not_a_dict"):
        select_symbol_entry([spot_entry()], "BTCUSDT")
    with pytest.raises(ValueError, match="exchange_info_symbols_invalid"):
        select_symbol_entry({"symbols": {"BTCUSDT": spot_entry()}},
                            "BTCUSDT")
    with pytest.raises(ValueError, match="exchange_info_entry_invalid"):
        select_symbol_entry(exchange_info_doc(spot_entry(), "BTCUSDT"),
                            "BTCUSDT")
    with pytest.raises(ValueError, match="exchange_info_symbol_invalid"):
        select_symbol_entry(exchange_info_doc(spot_entry()), "btcusdt")


def test_quantity_payload_from_exchange_info_document_joins_all():
    ctx = GuardContext(cash_usd=CASH)
    doc = exchange_info_doc(spot_entry(symbol="ETHUSDT"), spot_entry())
    # Same hand literal: US$ 400 at 30000, step 0.00001 -> 0.01333.
    payload = build_unsigned_quantity_payload_from_exchange_info_document(
        buy(), ctx, "https://testnet.binance.vision", "30000", doc)
    assert payload["quantity"] == "0.01333"
    assert payload["effectiveNotionalUsd"] == "399.9"
    assert payload["remainderUsd"] == "0.1"
    assert payload["unsigned"] is True
    # Symbol absent from the document: refused, filters never assumed.
    with pytest.raises(ValueError, match="exchange_info_symbol_absent"):
        build_unsigned_quantity_payload_from_exchange_info_document(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            exchange_info_doc(spot_entry(symbol="ETHUSDT")))
    # Guard refusal still wins before the document is read.
    with pytest.raises(ValueError, match="per_coin_cap_exceeded"):
        build_unsigned_quantity_payload_from_exchange_info_document(
            buy(401.0), ctx, "https://testnet.binance.vision", "30000",
            exchange_info_doc())


# --- exchangeInfo PRICE_FILTER (hand-written entries, no network) -------

def test_extract_price_filter_literals_and_refusals():
    # Spot fixture by hand: tick 0.01, min 0.01, max 1000000.
    pf = extract_price_filter(spot_entry())
    assert (pf.symbol, pf.tick_size, pf.min_price, pf.max_price) == (
        "BTCUSDT", "0.01", "0.01", "1000000")
    # Missing PRICE_FILTER: the tick is never assumed.
    with pytest.raises(ValueError,
                       match="exchange_info_price_filter_missing"):
        extract_price_filter(spot_entry(filters=[
            {"filterType": "LOT_SIZE", "minQty": "0.00001",
             "stepSize": "0.00001"},
            {"filterType": "NOTIONAL", "minNotional": "5"}]))
    with pytest.raises(ValueError, match="tick_size_invalid"):
        extract_price_filter(spot_entry(filters=[
            {"filterType": "PRICE_FILTER", "minPrice": "0.01",
             "maxPrice": "100", "tickSize": "0"}]))
    with pytest.raises(ValueError, match="max_price_invalid"):
        extract_price_filter(spot_entry(filters=[
            {"filterType": "PRICE_FILTER", "minPrice": "10",
             "maxPrice": "5", "tickSize": "0.01"}]))


def test_validate_price_against_filter_tick_and_range():
    pf = extract_price_filter(spot_entry())
    # 30000 is a whole multiple of tick 0.01, inside [0.01, 1000000].
    assert validate_price_against_filter("30000", pf) == "30000"
    assert validate_price_against_filter("30000.01", pf) == "30000.01"
    # Half a tick off: refused, never rounded to the tick.
    with pytest.raises(ValueError, match="price_off_tick"):
        validate_price_against_filter("30000.005", pf)
    with pytest.raises(ValueError, match="price_below_min_price"):
        validate_price_against_filter("0.001", pf)
    with pytest.raises(ValueError, match="price_above_max_price"):
        validate_price_against_filter("1000000.01", pf)


def test_quantity_payload_refuses_off_tick_or_unfiltered_price():
    ctx = GuardContext(cash_usd=CASH)
    # Off-tick supplied price: no payload is shaped.
    with pytest.raises(ValueError, match="price_off_tick"):
        build_unsigned_quantity_payload_from_exchange_info(
            buy(), ctx, "https://testnet.binance.vision", "30000.005",
            spot_entry())
    # Entry without PRICE_FILTER: refused, tick never assumed.
    no_price_filter = spot_entry(filters=[
        {"filterType": "LOT_SIZE", "minQty": "0.00001",
         "maxQty": "9000", "stepSize": "0.00001"},
        {"filterType": "NOTIONAL", "minNotional": "5"}])
    with pytest.raises(ValueError,
                       match="exchange_info_price_filter_missing"):
        build_unsigned_quantity_payload_from_exchange_info(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            no_price_filter)


# --- exchangeInfo NOTIONAL maxNotional ceiling (hand-written) ----------

def test_extract_lot_filters_max_notional_ceiling():
    # Spot fixture by hand: maxNotional 9000000.00000000 -> "9000000".
    assert extract_lot_filters(spot_entry()).max_notional_usd == "9000000"
    # Futures shape carries no ceiling: None, never assumed.
    fut = spot_entry(filters=[
        {"filterType": "LOT_SIZE", "minQty": "0.001", "stepSize": "0.001"},
        {"filterType": "MIN_NOTIONAL", "notional": "5"},
    ])
    assert extract_lot_filters(fut).max_notional_usd is None
    # Ceilings disagreeing across filters: refuse, never guess.
    with pytest.raises(ValueError,
                       match="exchange_info_max_notional_disagrees"):
        extract_lot_filters(spot_entry(filters=[
            {"filterType": "LOT_SIZE", "minQty": "0.00001",
             "stepSize": "0.00001"},
            {"filterType": "MIN_NOTIONAL", "minNotional": "5",
             "maxNotional": "1000"},
            {"filterType": "NOTIONAL", "minNotional": "5",
             "maxNotional": "2000"}]))
    # Ceiling below the minimum is incoherent: refuse.
    with pytest.raises(ValueError, match="max_notional_usd_invalid"):
        extract_lot_filters(spot_entry(filters=[
            {"filterType": "LOT_SIZE", "minQty": "0.00001",
             "stepSize": "0.00001"},
            {"filterType": "NOTIONAL", "minNotional": "5",
             "maxNotional": "4"}]))


def test_quantity_payload_refuses_above_max_notional():
    ctx = GuardContext(cash_usd=CASH)
    # Hand literal: US$ 400 at 30000, step 0.00001 -> effective 399.9.
    # A 399 ceiling is below that effective notional: refused.
    capped = spot_entry(filters=[
        {"filterType": "PRICE_FILTER", "minPrice": "0.01",
         "maxPrice": "1000000", "tickSize": "0.01"},
        {"filterType": "LOT_SIZE", "minQty": "0.00001",
         "maxQty": "9000", "stepSize": "0.00001"},
        {"filterType": "MARKET_LOT_SIZE", "minQty": "0.00001",
         "maxQty": "9000", "stepSize": "0.00001"},
        {"filterType": "NOTIONAL", "minNotional": "5",
         "maxNotional": "399"}])
    with pytest.raises(ValueError, match="notional_above_max_notional"):
        build_unsigned_quantity_payload_from_exchange_info(
            buy(), ctx, "https://testnet.binance.vision", "30000", capped)
    # Ceiling exactly at the effective notional (399.9) is accepted.
    capped["filters"][3]["maxNotional"] = "399.9"
    payload = build_unsigned_quantity_payload_from_exchange_info(
        buy(), ctx, "https://testnet.binance.vision", "30000", capped)
    assert payload["quantity"] == "0.01333"
    assert payload["effectiveNotionalUsd"] == "399.9"


# --- exchangeInfo MARKET_LOT_SIZE (hand-written entries, no network) ----

def test_extract_market_lot_filters_literals_and_refusals():
    # Spot fixture by hand: market step/min 0.00001, max 9000.
    mf = extract_market_lot_filters(spot_entry())
    assert (mf.symbol, mf.step_size, mf.min_qty, mf.max_qty) == (
        "BTCUSDT", "0.00001", "0.00001", "9000")
    # Missing MARKET_LOT_SIZE: never assumed from LOT_SIZE.
    with pytest.raises(
            ValueError, match="exchange_info_market_lot_size_missing"):
        extract_market_lot_filters(spot_entry(filters=[
            {"filterType": "LOT_SIZE", "minQty": "0.00001",
             "stepSize": "0.00001"},
            {"filterType": "NOTIONAL", "minNotional": "5"}]))
    with pytest.raises(ValueError, match="market_step_size_invalid"):
        extract_market_lot_filters(spot_entry(filters=[
            {"filterType": "MARKET_LOT_SIZE", "minQty": "0",
             "stepSize": "0"}]))
    with pytest.raises(ValueError, match="market_max_qty_invalid"):
        extract_market_lot_filters(spot_entry(filters=[
            {"filterType": "MARKET_LOT_SIZE", "minQty": "0.01",
             "maxQty": "0.001", "stepSize": "0.001"}]))


def test_quantity_payload_sized_by_market_lot_size_not_lot_size():
    ctx = GuardContext(cash_usd=CASH)
    # LOT_SIZE step is fine (0.00001) but the MARKET step is coarser
    # (0.001): the payload is a MARKET order, so by hand US$ 400 at
    # 30000 floors to 0.013 (not 0.01333), effective 390, rest 10.
    coarse_market = spot_entry(filters=[
        {"filterType": "PRICE_FILTER", "minPrice": "0.01",
         "maxPrice": "1000000", "tickSize": "0.01"},
        {"filterType": "LOT_SIZE", "minQty": "0.00001",
         "maxQty": "9000", "stepSize": "0.00001"},
        {"filterType": "MARKET_LOT_SIZE", "minQty": "0.001",
         "maxQty": "9000", "stepSize": "0.001"},
        {"filterType": "NOTIONAL", "minNotional": "5"}])
    payload = build_unsigned_quantity_payload_from_exchange_info(
        buy(), ctx, "https://testnet.binance.vision", "30000",
        coarse_market)
    assert payload["quantity"] == "0.013"
    assert payload["effectiveNotionalUsd"] == "390"
    assert payload["remainderUsd"] == "10"
    # Entry without MARKET_LOT_SIZE: refused, step never assumed.
    no_market = spot_entry(filters=[
        {"filterType": "PRICE_FILTER", "minPrice": "0.01",
         "maxPrice": "1000000", "tickSize": "0.01"},
        {"filterType": "LOT_SIZE", "minQty": "0.00001",
         "maxQty": "9000", "stepSize": "0.00001"},
        {"filterType": "NOTIONAL", "minNotional": "5"}])
    with pytest.raises(
            ValueError, match="exchange_info_market_lot_size_missing"):
        build_unsigned_quantity_payload_from_exchange_info(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            no_market)


# --- exchangeInfo orderTypes / MARKET allowance (hand-written) ---------

def test_validate_market_order_allowed_literals_and_refusals():
    # Spot fixture by hand: LIMIT, LIMIT_MAKER, MARKET allowed.
    assert validate_market_order_allowed(spot_entry()) == (
        "LIMIT", "LIMIT_MAKER", "MARKET")
    # LIMIT-only entry: the MARKET payload would be rejected.
    with pytest.raises(
            ValueError, match="exchange_info_market_order_not_allowed"):
        validate_market_order_allowed(
            spot_entry(orderTypes=["LIMIT", "LIMIT_MAKER"]))
    # Missing orderTypes: allowed types are never assumed.
    entry = spot_entry()
    del entry["orderTypes"]
    with pytest.raises(
            ValueError, match="exchange_info_order_types_invalid"):
        validate_market_order_allowed(entry)
    # Malformed: not a list, empty, non-string member.
    for bad in ("MARKET", [], ["MARKET", 1], [""]):
        with pytest.raises(
                ValueError, match="exchange_info_order_types_invalid"):
            validate_market_order_allowed(spot_entry(orderTypes=bad))
    # Duplicated type: refuse rather than guess.
    with pytest.raises(
            ValueError, match="exchange_info_order_types_duplicated"):
        validate_market_order_allowed(
            spot_entry(orderTypes=["LIMIT", "MARKET", "MARKET"]))


def test_quantity_payload_refuses_entry_without_market_orders():
    ctx = GuardContext(cash_usd=CASH)
    # Same hand literal as before (US$ 400 at 30000 -> 0.01333), but
    # the entry allows only LIMIT orders: no payload is shaped.
    with pytest.raises(
            ValueError, match="exchange_info_market_order_not_allowed"):
        build_unsigned_quantity_payload_from_exchange_info(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            spot_entry(orderTypes=["LIMIT"]))
    # Whole-document path enforces it too.
    with pytest.raises(
            ValueError, match="exchange_info_market_order_not_allowed"):
        build_unsigned_quantity_payload_from_exchange_info_document(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            exchange_info_doc(spot_entry(orderTypes=["LIMIT"])))


# --- exchangeInfo baseAsset/quoteAsset coherence (hand-written) ------

def test_validate_symbol_assets_literals_and_refusals():
    # Spot fixture by hand: BTC + USDT composes BTCUSDT.
    assert validate_symbol_assets(spot_entry()) == ("BTC", "USDT")
    # Assets naming another pair: filters are not BTCUSDT's.
    with pytest.raises(
            ValueError, match="exchange_info_assets_mismatch"):
        validate_symbol_assets(
            spot_entry(baseAsset="ETH", quoteAsset="BTC"))
    # Quote asset is not the symbol's stablecoin suffix.
    with pytest.raises(
            ValueError, match="exchange_info_assets_mismatch"):
        validate_symbol_assets(spot_entry(quoteAsset="USDC"))
    # Missing assets: never assumed from the symbol alone.
    entry = spot_entry()
    del entry["baseAsset"]
    with pytest.raises(
            ValueError, match="exchange_info_assets_invalid"):
        validate_symbol_assets(entry)
    # Malformed assets: lowercase, empty, non-string.
    for bad in ("btc", "", 1, None):
        with pytest.raises(
                ValueError, match="exchange_info_assets_invalid"):
            validate_symbol_assets(spot_entry(baseAsset=bad))


def test_quantity_payload_refuses_entry_with_mismatched_assets():
    ctx = GuardContext(cash_usd=CASH)
    # Same hand literal as before (US$ 400 at 30000), but the entry's
    # assets name ETH/BTC under a BTCUSDT label: no payload is shaped.
    with pytest.raises(
            ValueError, match="exchange_info_assets_mismatch"):
        build_unsigned_quantity_payload_from_exchange_info(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            spot_entry(baseAsset="ETH", quoteAsset="BTC"))
    # Whole-document path enforces it too.
    with pytest.raises(
            ValueError, match="exchange_info_assets_mismatch"):
        build_unsigned_quantity_payload_from_exchange_info_document(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            exchange_info_doc(
                spot_entry(baseAsset="ETH", quoteAsset="BTC")))


# --- exchangeInfo isSpotTradingAllowed (hand-written) -----------------

def test_validate_spot_trading_allowed_literals_and_refusals():
    assert validate_spot_trading_allowed(spot_entry()) is True
    # TRADING but spot-disallowed: no spot rehearsal.
    with pytest.raises(
            ValueError, match="exchange_info_spot_trading_not_allowed"):
        validate_spot_trading_allowed(
            spot_entry(isSpotTradingAllowed=False))
    # Absent flag: spot permission is never assumed.
    entry = spot_entry()
    del entry["isSpotTradingAllowed"]
    with pytest.raises(
            ValueError, match="exchange_info_spot_trading_not_allowed"):
        validate_spot_trading_allowed(entry)
    # Non-bool lookalikes are not evidence.
    for bad in (1, "true", None):
        with pytest.raises(
                ValueError,
                match="exchange_info_spot_trading_not_allowed"):
            validate_spot_trading_allowed(
                spot_entry(isSpotTradingAllowed=bad))


def test_quantity_payload_refuses_spot_disallowed_entry():
    ctx = GuardContext(cash_usd=CASH)
    # Same hand literal (US$ 400 at 30000), spot-disallowed entry.
    with pytest.raises(
            ValueError, match="exchange_info_spot_trading_not_allowed"):
        build_unsigned_quantity_payload_from_exchange_info(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            spot_entry(isSpotTradingAllowed=False))
    # Whole-document path enforces it too.
    with pytest.raises(
            ValueError, match="exchange_info_spot_trading_not_allowed"):
        build_unsigned_quantity_payload_from_exchange_info_document(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            exchange_info_doc(spot_entry(isSpotTradingAllowed=False)))
    # Futures book is not judged by the spot flag: closing a short
    # rehearses from an entry carrying no such flag at all.
    # Hand literal: US$ 300 at 3000, market step 0.00001 -> 0.1.
    close_short = OrderIntent(
        side="buy", symbol="ETHUSDT", notional_usd=300.0,
        reference="ciclo-9-fecha-short-eth", reduce_only=True,
        short=True)
    eth = spot_entry(symbol="ETHUSDT", baseAsset="ETH")
    del eth["isSpotTradingAllowed"]
    payload = build_unsigned_quantity_payload_from_exchange_info(
        close_short,
        GuardContext(cash_usd=CASH, existing_position_usd=300.0),
        "https://testnet.binancefuture.com", "3000", eth)
    assert payload["environment"] == "futures_testnet"
    assert payload["quantity"] == "0.1"
    assert payload["effectiveNotionalUsd"] == "300"


# --- exchangeInfo permissions/permissionSets (hand-written) -----------

def test_validate_spot_permission_literals_and_refusals():
    # Older shape: permissions list affirming SPOT.
    assert validate_spot_permission(spot_entry()) is True
    # Newer shape alone: permissionSets affirming SPOT.
    entry = spot_entry(permissionSets=[["SPOT", "MARGIN"]])
    del entry["permissions"]
    assert validate_spot_permission(entry) is True
    # Margin-only permissions: no spot rehearsal.
    with pytest.raises(
            ValueError, match="exchange_info_spot_permission_missing"):
        validate_spot_permission(spot_entry(permissions=["MARGIN"]))
    # Neither field present: spot permission is never assumed.
    entry = spot_entry()
    del entry["permissions"]
    with pytest.raises(
            ValueError, match="exchange_info_spot_permission_missing"):
        validate_spot_permission(entry)
    # Fields disagreeing: refused, never the permissive one.
    with pytest.raises(
            ValueError, match="exchange_info_spot_permission_missing"):
        validate_spot_permission(spot_entry(
            permissionSets=[["MARGIN"]]))
    # Malformed shapes are not evidence.
    for bad in ("SPOT", [], ["SPOT", "SPOT"], [1], None):
        with pytest.raises(
                ValueError, match="exchange_info_permissions_invalid"):
            validate_spot_permission(spot_entry(permissions=bad))
    for bad in ("SPOT", [], [[]], [["SPOT", "SPOT"]], [1]):
        entry = spot_entry(permissionSets=bad)
        del entry["permissions"]
        with pytest.raises(
                ValueError,
                match="exchange_info_permission_sets_invalid"):
            validate_spot_permission(entry)


def test_quantity_payload_refuses_margin_only_entry():
    ctx = GuardContext(cash_usd=CASH)
    # Same hand literal (US$ 400 at 30000), margin-only entry.
    with pytest.raises(
            ValueError, match="exchange_info_spot_permission_missing"):
        build_unsigned_quantity_payload_from_exchange_info(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            spot_entry(permissions=["MARGIN"]))
    # Whole-document path enforces it too.
    with pytest.raises(
            ValueError, match="exchange_info_spot_permission_missing"):
        build_unsigned_quantity_payload_from_exchange_info_document(
            buy(), ctx, "https://testnet.binance.vision", "30000",
            exchange_info_doc(spot_entry(permissions=["MARGIN"])))


# --- Request timing: clock skew / validity window (hand literals) ------
# Documented exchange rule: timestamp < serverTime + 1000 ms AND
# serverTime - timestamp <= recvWindow (default 5000, recommended
# 5000 or less). Server clock fixed at 10,000,000 ms for every literal.

def test_request_timing_boundaries():
    server = 10_000_000
    assert validate_request_timing(server, server).ok
    # Exactly 5000 ms behind: accepted. 1 ms older: stale.
    assert validate_request_timing(9_995_000, server).ok
    r = validate_request_timing(9_994_999, server)
    assert not r.ok and r.codes == ("timing_timestamp_stale",)
    # 999 ms ahead: accepted. 1000 ms ahead: refused, any window.
    assert validate_request_timing(10_000_999, server).ok
    r = validate_request_timing(10_001_000, server)
    assert not r.ok and r.codes == ("timing_timestamp_ahead",)
    # A narrower window is honoured exactly: 1000 behind ok, 1001 not.
    assert validate_request_timing(9_999_000, server, 1000).ok
    assert not validate_request_timing(9_998_999, server, 1000).ok


def test_request_timing_refuses_masking_and_coercion():
    server = 10_000_000
    # Exchange allows up to 60000; the guard refuses above 5000 so a
    # drifting clock cannot be masked by widening the replay window.
    for window in (5001, 60000, 0, -1):
        r = validate_request_timing(server, server, window)
        assert not r.ok and "timing_recv_window_invalid" in r.codes
    # No coercion: bool, float and string clocks are not evidence.
    for bad in (True, 10_000_000.0, "10000000", None):
        assert not validate_request_timing(bad, server).ok
        assert not validate_request_timing(server, bad).ok
    for bad in (0, -5):
        r = validate_request_timing(bad, server)
        assert not r.ok and "timing_clock_invalid" in r.codes


# --- Execution-response reconciliation (2026-12-17) ---------------------
# Hand literals only: approved quantity 2 at a decision price of
# US$ 100. A buy spending 201 for 2 filled at 100.5, i.e. 0.5%
# adverse; a sell receiving 201 filled 0.5% BETTER than decision.
from simulador.testnet import reconcile_execution_response  # noqa: E402

_PAYLOAD = {"symbol": "ETHUSDT", "side": "BUY", "quantity": "2.000",
            "newClientOrderId": "sim-305-eth"}


def _response(**over):
    base = {"symbol": "ETHUSDT", "side": "BUY",
            "clientOrderId": "sim-305-eth", "status": "FILLED",
            "origQty": "2.000", "executedQty": "2.000",
            "cummulativeQuoteQty": "200.10"}
    base.update(over)
    return base


def test_reconcile_clean_fill_within_tolerance():
    r = reconcile_execution_response(_PAYLOAD, _response(), "100", "0.001")
    assert (r.classification, r.terminal, r.needs_investigation) == \
        ("filled", True, False)
    assert r.average_price == "100.05"  # 200.10 / 2, by hand
    assert r.adverse_slippage_fraction == "0.0005"


def test_reconcile_buy_beyond_tolerance_is_investigated_not_clean():
    r = reconcile_execution_response(
        _PAYLOAD, _response(cummulativeQuoteQty="201.00"), "100", "0.001")
    assert r.classification == "filled" and r.needs_investigation
    assert r.codes == ("execution_slippage_beyond_tolerance",)
    assert r.adverse_slippage_fraction == "0.005"


def test_reconcile_sell_direction_same_money_is_favourable():
    payload = {**_PAYLOAD, "side": "SELL"}
    r = reconcile_execution_response(
        payload, _response(side="SELL", cummulativeQuoteQty="201.00"),
        "100", "0.001")
    assert r.classification == "filled" and not r.needs_investigation
    assert r.adverse_slippage_fraction == "-0.005"


def test_reconcile_partial_open_and_terminal_partial():
    open_r = reconcile_execution_response(
        _PAYLOAD, _response(status="PARTIALLY_FILLED",
                            executedQty="0.500",
                            cummulativeQuoteQty="50.00"), "100", "0.001")
    assert (open_r.classification, open_r.terminal) == \
        ("partially_filled", False)
    dead = reconcile_execution_response(
        _PAYLOAD, _response(status="CANCELED", executedQty="0.500",
                            cummulativeQuoteQty="50.00"), "100", "0.001")
    # Real exposure exists despite the cancel: never "unfilled".
    assert (dead.classification, dead.terminal, dead.executed_qty) == \
        ("terminal_partial", True, "0.500")


def test_reconcile_rejected_and_new():
    rej = reconcile_execution_response(
        _PAYLOAD, _response(status="REJECTED", executedQty="0",
                            cummulativeQuoteQty="0"), "100", "0.001")
    assert rej.classification == "rejected" and rej.needs_investigation
    assert rej.average_price is None
    new = reconcile_execution_response(
        _PAYLOAD, _response(status="NEW", executedQty="0",
                            cummulativeQuoteQty="0"), "100", "0.001")
    assert (new.classification, new.terminal) == ("open", False)


def test_reconcile_futures_quote_spelling():
    resp = _response()
    del resp["cummulativeQuoteQty"]
    resp["cumQuote"] = "200.10"
    assert reconcile_execution_response(
        _PAYLOAD, resp, "100", "0.001").classification == "filled"
    resp["cummulativeQuoteQty"] = "199.00"  # both, disagreeing
    r = reconcile_execution_response(_PAYLOAD, resp, "100", "0.001")
    assert r.classification == "unexplained"
    assert "execution_quote_contradictory" in r.codes


@pytest.mark.parametrize("over,code", [
    ({"clientOrderId": "someone-else"}, "execution_client_id_mismatch"),
    ({"symbol": "BTCUSDT"}, "execution_symbol_mismatch"),
    ({"side": "SELL"}, "execution_side_mismatch"),
    ({"origQty": "3.000"}, "execution_orig_qty_mismatch"),
    ({"executedQty": "2.001", "cummulativeQuoteQty": "200.10"},
     "execution_executed_out_of_range"),
    ({"executedQty": "1.000", "cummulativeQuoteQty": "100.00"},
     "execution_status_incoherent"),          # FILLED but half done
    ({"status": "REJECTED"}, "execution_status_incoherent"),
    ({"executedQty": "0", "cummulativeQuoteQty": "5.00",
      "status": "CANCELED"}, "execution_quote_incoherent"),
    ({"status": "SETTLED"}, "execution_status_unknown"),
    ({"executedQty": 2.0}, "execution_amounts_invalid"),  # float refused
])
def test_reconcile_incoherent_responses_are_unexplained(over, code):
    r = reconcile_execution_response(_PAYLOAD, _response(**over),
                                     "100", "0.001")
    assert r.classification == "unexplained" and r.needs_investigation
    assert code in r.codes


def test_reconcile_bad_caller_input_never_raises_or_invents_tolerance():
    for args in [(None, _response(), "100", "0.001"),
                 (_PAYLOAD, _response(), "0", "0.001"),
                 (_PAYLOAD, _response(), "100", "-0.1"),
                 ({**_PAYLOAD, "quantity": "0"}, _response(), "100", "0.001"),
                 (_PAYLOAD, _response(), "100", 0.001)]:  # float tolerance
        r = reconcile_execution_response(*args)
        assert r.classification == "unexplained" and r.needs_investigation
