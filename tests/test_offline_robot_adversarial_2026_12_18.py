"""Adversarial hunt, offline robot safety (2026-12-18, front B).

Every case here was a proven fail-open / crash / leak on the base
tree: truthy strings bypassing the kill switch, a dangling flag
symlink reading as "off", the same decision reference sending a
second order at a different size, a restart losing a possibly-sent
order, corrupt exchange data crashing reconciliation WITHOUT halting
trading, secrets leaking through tracebacks, and decimal rounding
quietly enlarging a guard-approved order. Offline/mock only,
synthetic values only, fictitious money only.
"""
import io
import json
import logging

import pytest

from _offline_exchange import NOW, SPOT_URL, Harness, buy, entry
from simulador.credential_guard import (CredentialError,
                                        RedactingLogFilter,
                                        load_credentials, redact,
                                        validate_key_permissions)
from simulador.exchange_adapter import (ExpressDecision,
                                        GateAuthorization,
                                        TransportResponse,
                                        authorize_testnet)
from simulador.kill_switch import KillSwitch
from simulador.order_machine import OrderManager, OrderState, PreTradeLimits
from simulador.portao import ResultadoPortao
from simulador.testnet import (GuardContext, OrderIntent, PriceFilter,
                               build_unsigned_order_payload,
                               convert_notional_to_quantity,
                               extract_lot_filters,
                               reconcile_execution_response,
                               validate_endpoint, validate_order_intent,
                               validate_price_against_filter)

CTX = GuardContext(cash_usd=10_000.0)
PAYLOAD = {"symbol": "BTCUSDT", "side": "BUY", "type": "MARKET",
           "quantity": "1", "newClientOrderId": "simtn-abc",
           "reduceOnly": False}


# --- guard: control characters and unusable numbers -------------------------

@pytest.mark.parametrize("intent", [
    OrderIntent("buy", "BTCUSDT\n", 100.0, "r1"),   # $ matched before \n
    OrderIntent("buy", "BTCUSDT", 100.0, "r1\n"),
    OrderIntent("buy", "BTCUSDT", 10 ** 400, "r1"),  # isfinite overflowed
])
def test_guard_refuses_newline_smuggling_and_huge_ints(intent):
    assert not validate_order_intent(intent, CTX).ok
    assert not validate_order_intent(
        buy(), GuardContext(cash_usd=10 ** 400)).ok


def test_endpoint_tricks_stay_refused():
    for url in ("https://testnet.binance.vision@evil.example",
                "https://evil@testnet.binance.vision",
                "https://testnet.binance.vision.",
                "https://xn--testnet-9ua.binance.vision",
                "https://testnet.binance.vision:8443",
                "https://sub.testnet.binance.vision",
                "https://testnet.binance.vision.evil.example"):
        assert not validate_endpoint(url).ok, url
    assert validate_endpoint(SPOT_URL).ok


def test_notional_is_exact_never_cent_rounded_past_the_cap():
    payload = build_unsigned_order_payload(
        OrderIntent("buy", "BTCUSDT", 399.999, "r1"), CTX, SPOT_URL)
    assert payload["notionalUsd"] == "399.999"  # was "400.00"
    exact = build_unsigned_order_payload(buy(), CTX, SPOT_URL)
    assert exact["notionalUsd"] == "400.00"     # valid path identical


def test_conversion_floor_is_exact_not_28_digit_rounded():
    conv = convert_notional_to_quantity(
        "2.9999999999999999999999999999999", "1", "1")
    assert conv.quantity == "2"                 # was "3", remainder < 0
    assert not conv.remainder_usd.startswith("-")
    assert convert_notional_to_quantity(
        "400.00", "100", "0.00001").quantity == "4"


def test_absurd_decimal_exponents_refuse_fast_instead_of_expanding():
    bad = entry()
    bad["filters"][1]["stepSize"] = "1E+999999"
    with pytest.raises(ValueError, match="step_size_invalid"):
        extract_lot_filters(bad)
    with pytest.raises(ValueError, match="price_usd_invalid"):
        validate_price_against_filter(
            "1E+60", PriceFilter("BTCUSDT", "0.01", "0", None))
    # A large-but-sane on-tick price must not crash Decimal modulo.
    assert validate_price_against_filter(
        "1E+30", PriceFilter("BTCUSDT", "0.01", "0", None)) \
        == "1" + "0" * 30


# --- execution reconciliation: never raises, never invents identity ---------

def _response(**kw):
    base = {"status": "FILLED", "symbol": "BTCUSDT", "side": "BUY",
            "clientOrderId": "simtn-abc", "executedQty": "1",
            "cummulativeQuoteQty": "100"}
    base.update(kw)
    return base


def test_reconcile_clean_fill_still_clean():
    verdict = reconcile_execution_response(PAYLOAD, _response(),
                                           "100", "0.01")
    assert verdict.classification == "filled"
    assert not verdict.needs_investigation


@pytest.mark.parametrize("payload,response", [
    (PAYLOAD, _response(status=["FILLED"])),            # was TypeError
    ({"quantity": "1"}, {"status": "FILLED", "executedQty": "1",
                         "cummulativeQuoteQty": "100"}),  # was clean fill
    (PAYLOAD, _response(cummulativeQuoteQty="1E+1000000")),  # was Overflow
    (PAYLOAD, _response(status="CANCELED")),  # full fill called canceled
    (dict(PAYLOAD, side="HOLD"), _response(side="HOLD")),
])
def test_reconcile_incoherent_is_unexplained_never_a_crash(payload, response):
    verdict = reconcile_execution_response(payload, response, "100", "0.01")
    assert verdict.classification == "unexplained"
    assert verdict.needs_investigation


# --- credentials --------------------------------------------------------------

def test_dangerous_permissions_must_be_explicitly_false():
    good = {"withdrawals_enabled": False, "ip_allowlist_enabled": True,
            "trading_enabled": True}
    assert validate_key_permissions(good).ok
    for extra in ({"margin_borrow_enabled": 1},
                  {"internal_transfer_enabled": "true"},
                  {"universal_transfer_enabled": None},
                  {"can_withdraw_v2": True}):   # surprising power
        assert not validate_key_permissions({**good, **extra}).ok, extra
    assert validate_key_permissions(
        {**good, "margin_borrow_enabled": False}).ok


def test_redact_spaced_colon_and_url_quoted_secrets():
    out = redact("signature = abc123secret apiKey: def456secret "
                 "u?x=a%2Fb%2Bc", secrets=["a/b+c"])
    for leaked in ("abc123secret", "def456secret", "a%2Fb%2Bc"):
        assert leaked not in out


def test_log_filter_scrubs_the_traceback_too():
    log = logging.getLogger("adversarial-b")
    log.handlers, log.propagate = [], False
    log.setLevel(logging.DEBUG)
    buf = io.StringIO()
    handler = logging.StreamHandler(buf)
    handler.addFilter(RedactingLogFilter(secrets=["s3cr3tvalue"]))
    log.addHandler(handler)
    try:
        raise RuntimeError("boom s3cr3tvalue signature=xyz999")
    except RuntimeError:
        log.exception("failed")
    assert "s3cr3tvalue" not in buf.getvalue()
    assert "xyz999" not in buf.getvalue()


def test_algorithm_wrong_type_is_a_named_refusal():
    with pytest.raises(CredentialError, match="key_algorithm_invalid"):
        load_credentials({"EXCHANGE_TESTNET_API_KEY": "k1",
                          "EXCHANGE_TESTNET_API_SECRET": "s1",
                          "EXCHANGE_TESTNET_KEY_ALGORITHM": 123})


# --- kill switch / gate --------------------------------------------------------

def test_dangling_symlink_flag_counts_as_active(tmp_path):
    flag = tmp_path / "flag"
    flag.symlink_to(tmp_path / "gone")
    assert KillSwitch(flag).is_active()      # exists() said False: "off"


@pytest.mark.parametrize("bloqueios", [None, "", 0, False])
def test_gate_requires_a_real_empty_blocker_list(bloqueios):
    auth = GateAuthorization(
        p1=ResultadoPortao("P1", True, bloqueios),
        decision=ExpressDecision("testnet_p2", "2027-01-01", "record"))
    assert not authorize_testnet(auth).ok


# --- adapter shape, rate limits, ambiguous writes ------------------------------

@pytest.mark.parametrize("change", [
    {"reduceOnly": "false"}, {"reduceOnly": 1},
    {"quantity": "-5"}, {"quantity": "0"}, {"quantity": "NaN"},
    {"quantity": "Infinity"}, {"quantity": True}, {"quantity": "1E+999999"},
    {"side": "HOLD"}, {"type": "LIMIT"}, {"symbol": "btcusdt"},
    {"symbol": "BTCUSDT\n"}, {"newClientOrderId": "x y"},
])
def test_adapter_refuses_unshaped_payloads(change):
    h = Harness()
    with pytest.raises(ValueError, match="payload_unshaped"):
        h.adapter.place_order({**PAYLOAD, **change})
    assert h.transport.executions == 0


def test_truthy_reduce_only_string_cannot_bypass_kill_switch():
    h = Harness()
    h.kill.engage("incident")
    with pytest.raises(ValueError, match="payload_unshaped"):
        h.adapter.place_order({**PAYLOAD, "reduceOnly": "false"})
    assert h.transport.executions == 0


@pytest.mark.parametrize("retry_after", ["inf", "999999999"])
def test_absurd_retry_after_stops_instead_of_sleeping_for_years(retry_after):
    h = Harness()
    h.transport.script_post("rate_limited", retry_after=retry_after)
    record = h.submit()
    assert h.sleeps == []                    # was [inf] / [999999999.0]
    assert record.state == OrderState.REFUSED_BEFORE_SEND
    assert h.transport.executions == 0


@pytest.mark.parametrize("status", [302, 408, 101, "200", True])
def test_non_explicit_write_outcomes_are_unknown_never_rejected(status):
    h = Harness()
    h.transport.script_request("POST", "/order",
                               TransportResponse(status, {}, {}))
    record = h.submit()
    assert record.state == OrderState.UNKNOWN   # queried, absent, not resent
    assert h.transport.executions == 0


def test_exchange_info_cache_does_not_survive_a_backwards_clock():
    h = Harness()
    h.adapter.exchange_info()
    h.now[0] = NOW - 10_000_000             # clock jumped backwards
    h.adapter.exchange_info()
    assert h.transport.exchange_info_fetches == 2


def test_mock_cancel_requires_the_right_symbol():
    h = Harness()
    h.transport.script_post("open")
    record = h.submit()
    response = h.transport.request(
        "DELETE", "/order",
        {"symbol": "ETHUSDT", "origClientOrderId": record.client_order_id})
    assert response.status == 404


# --- order machine: idempotency, restart, reconciliation -----------------------

def test_same_reference_at_a_different_size_sends_no_second_order():
    h = Harness()
    first = h.submit(buy(400.0, "ref-same"))
    second = h.submit(buy(399.0, "ref-same"))
    assert first.state == OrderState.FILLED
    assert second.state == OrderState.REFUSED_BEFORE_SEND
    assert any(r.startswith("reference_reused") for r in second.reasons)
    assert h.transport.executions == 1       # was 2


def test_pending_new_survives_restart_as_unknown_and_resolves_by_query(
        tmp_path):
    h = Harness()
    record = h.submit()
    record.state = OrderState.PENDING_NEW    # crash mid-write, reply unseen
    path = tmp_path / "orders.json"
    h.manager.save(path)
    revived = OrderManager(h.adapter, h.manager.limits,
                           max_adverse_slippage_fraction="0.01",
                           clock_ms=lambda: NOW)
    revived.load(path)
    loaded = revived.records[record.client_order_id]
    assert loaded.state == OrderState.UNKNOWN
    again = revived.submit(buy(), CTX, decision_price_usd=100.0,
                           mid_price_usd=100.0,
                           current_total_exposure_usd=0.0)
    assert again.state == OrderState.FILLED  # adopted by query
    assert h.transport.executions == 1


def _saved(tmp_path):
    h = Harness()
    h.submit()
    path = tmp_path / "orders.json"
    h.manager.save(path)
    return h, path, json.loads(path.read_text())


@pytest.mark.parametrize("mutate", [
    lambda d: d + [dict(d[0], state="canceled", executed_qty="0")],
    lambda d: [dict(d[0], client_order_id="simtn-forged")],
    lambda d: [dict(d[0], executed_qty="NaN")],
    lambda d: [dict(d[0], executed_qty="-1")],
    lambda d: [dict(d[0], state="whatever")],
    lambda d: [dict(d[0], needs_investigation="no")],
    lambda d: {"not": "a list"},
])
def test_corrupt_order_file_refuses_whole_never_partially(tmp_path, mutate):
    h, path, data = _saved(tmp_path)
    path.write_text(json.dumps(mutate(data)))
    revived = OrderManager(h.adapter, h.manager.limits,
                           max_adverse_slippage_fraction="0.01")
    with pytest.raises(ValueError, match="order_records_corrupt"):
        revived.load(path)
    assert revived.records == {}


@pytest.mark.parametrize("path_name,body", [
    ("/account", {"positions": {"BTCUSDT": "abc"}}),
    ("/account", {"positions": ["BTCUSDT"]}),
    ("/open-orders", ["junk"]),
    ("/open-orders", [{"executedQty": "0"}]),          # no client id
])
def test_corrupt_exchange_data_halts_instead_of_crashing(path_name, body):
    h = Harness()
    h.submit()
    h.transport.script_request("GET", path_name,
                               TransportResponse(200, {}, body))
    report = h.manager.reconcile_with_exchange()
    assert not report.ok and report.divergences
    assert h.kill.is_active()                # was: crash, switch still off


def test_duplicate_remote_open_order_is_a_divergence():
    h = Harness()
    h.transport.script_post("open")
    h.submit()
    remote = dict(list(h.transport.orders.values())[0])
    h.transport.script_request("GET", "/open-orders",
                               TransportResponse(200, {}, [remote,
                                                           dict(remote)]))
    report = h.manager.reconcile_with_exchange()
    assert not report.ok                     # was ok=True (dict dedup)
    assert h.kill.is_active()


def test_pre_trade_huge_int_exposure_refuses_not_crashes():
    h = Harness()
    record = h.submit(current_total_exposure_usd=10 ** 400)
    assert record.state == OrderState.REFUSED_BEFORE_SEND
    with pytest.raises(ValueError, match="pre_trade_limit_invalid"):
        PreTradeLimits(10 ** 400, 1.0, 0.02)
