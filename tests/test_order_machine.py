"""Order-machine tests against the in-memory mock (offline, 2026-12-17).

Synthetic prices (BTC at US$ 100, so US$ 400 = 4 units) chosen for
hand-checkable arithmetic. Nothing here is market evidence.
"""
from _offline_exchange import Harness, buy
from simulador.order_machine import (OrderState, reduce_only_intent_for)
from simulador.testnet import GuardContext, OrderIntent


def close_context(position=400.0):
    # Synthetic BTC at 100: the position quantity the quantity-
    # shaped close is bounded by (2026-12-18).
    return GuardContext(cash_usd=9_600.0, existing_position_usd=position,
                        existing_position_quantity=str(position / 100))


# --- happy path and idempotency ---------------------------------------------------

def test_intent_to_filled_and_reconciliation_clean():
    h = Harness()
    record = h.submit()
    assert record.state == OrderState.FILLED
    assert record.payload["quantity"] == "4"
    assert record.executed_qty == "4" and record.quote_qty == "400"
    assert h.transport.executions == 1
    assert h.manager.reconcile_with_exchange().ok


def test_same_decision_twice_sends_at_most_one_order():
    h = Harness()
    first, second = h.submit(), h.submit()
    assert first is second
    assert len(h.transport.calls_to("POST", "/order")) == 1
    assert h.transport.executions == 1


def test_duplicate_id_already_on_exchange_is_adopted_not_doubled():
    h = Harness()
    h.submit()
    other = Harness(transport=h.transport)  # same exchange, new process
    record = other.submit()                  # same intent, same id
    assert record.state == OrderState.FILLED
    assert h.transport.executions == 1


# --- timeout = unknown -------------------------------------------------------------

def test_timeout_after_execute_queries_and_never_doubles_the_position():
    h = Harness()
    h.transport.script_post("timeout_after_execute")
    record = h.submit()
    assert record.state == OrderState.FILLED     # learned by query
    assert h.transport.executions == 1
    assert len(h.transport.calls_to("POST", "/order")) == 1
    assert len(h.transport.calls_to("GET", "/order")) == 1
    assert h.manager.local_positions() == {"BTCUSDT": "4"}
    assert any("execution_unknown_timeout" in r for r in record.reasons)


def test_timeout_before_execute_stays_unknown_until_operator_confirms():
    h = Harness()
    h.transport.script_post("timeout_before_execute")
    record = h.submit()
    assert record.state == OrderState.UNKNOWN
    assert h.transport.executions == 0
    # Resubmitting the decision, or resolving without confirmation,
    # still sends nothing.
    assert h.submit().state == OrderState.UNKNOWN
    assert h.manager.resolve_unknown(
        record.client_order_id).state == OrderState.UNKNOWN
    assert len(h.transport.calls_to("POST", "/order")) == 1
    resolved = h.manager.resolve_unknown(record.client_order_id,
                                         resend_if_absent=True)
    assert resolved.state == OrderState.FILLED
    assert h.transport.executions == 1
    posts = h.transport.calls_to("POST", "/order")
    assert posts[0][2]["newClientOrderId"] == posts[1][2]["newClientOrderId"]


def test_5xx_after_execute_also_resolves_by_query():
    h = Harness()
    h.transport.script_post("server_error_after_execute")
    assert h.submit().state == OrderState.FILLED
    assert h.transport.executions == 1


# --- mandatory pre-trade risk ---------------------------------------------------------

def test_pre_trade_refuses_deviation_exposure_size_and_guard_caps():
    cases = [
        # Fat finger / stale price: decision 100 vs mid 90 (> 2%).
        (dict(mid_price_usd=90.0), buy(), None, "pre_trade_mid_deviation"),
        # Portfolio exposure: 7,900 + 400 > 8,000 across symbols.
        (dict(current_total_exposure_usd=7_900.0), buy(), None,
         "pre_trade_total_exposure"),
        # Single-order size limit (1,000) before the per-coin cap.
        ({}, buy(notional=1_500.0), None, "pre_trade_order_too_large"),
        # The offline guard itself: 401 > 4% per-coin cap of 10,000.
        ({}, buy(notional=401.0), None, "per_coin_cap_exceeded"),
        # Unknown exposure fails closed.
        (dict(current_total_exposure_usd=-1.0), buy(), None,
         "pre_trade_exposure_invalid"),
        # Daily loss limit from the gate (10% of 10,000).
        ({}, buy(), GuardContext(cash_usd=10_000.0, loss_today_usd=1_000.0),
         "daily_loss_limit_reached"),
    ]
    for kw, intent, context, code in cases:
        h = Harness()
        record = h.submit(intent, context, **kw)
        assert record.state == OrderState.REFUSED_BEFORE_SEND, code
        assert any(code in r for r in record.reasons), (code, record.reasons)
        assert h.transport.calls_to("POST", "/order") == []
        assert h.transport.executions == 0


def test_kill_switch_blocks_opening_but_never_traps_a_position():
    h = Harness()
    opened = h.submit()
    h.kill.engage("operator emergency stop")
    refused = h.submit(buy(reference="ciclo-2-btc"))
    assert refused.state == OrderState.REFUSED_BEFORE_SEND
    assert any("kill_switch_active" in r for r in refused.reasons)
    # The close still works — even with a deviating mid (warning only).
    closing = reduce_only_intent_for(opened, "fecha-1", 100.0)
    closed = h.submit(closing, close_context(), mid_price_usd=90.0)
    assert closed.state == OrderState.FILLED
    assert any("pre_trade_mid_deviation" in r for r in closed.reasons)
    assert h.manager.local_positions() == {}


def test_symbol_filters_refuse_before_send():
    h = Harness()
    intent = OrderIntent(side="buy", symbol="DOGEUSDT", notional_usd=400.0,
                         reference="ciclo-1-doge")
    record = h.submit(intent)
    assert record.state == OrderState.REFUSED_BEFORE_SEND
    assert any("exchange_info_symbol_absent" in r for r in record.reasons)
    assert h.transport.executions == 0


# --- states ---------------------------------------------------------------------------

def test_open_partial_refresh_and_rejection():
    h = Harness()
    h.transport.script_post("open")
    record = h.submit()
    assert record.state == OrderState.OPEN
    h.transport.fill_resting(record.client_order_id, "0.5")
    assert h.manager.refresh(
        record.client_order_id).state == OrderState.PARTIALLY_FILLED
    h.transport.fill_resting(record.client_order_id, "1")
    assert h.manager.refresh(
        record.client_order_id).state == OrderState.FILLED

    h = Harness()
    h.transport.script_post("rejected")
    record = h.submit()
    assert record.state == OrderState.REJECTED
    assert record.needs_investigation and h.transport.executions == 0


def test_cancel_is_not_a_close_partial_stays_at_risk():
    h = Harness()
    h.transport.script_post("partial", fraction="0.5")
    record = h.submit()
    assert record.executed_qty == "2"
    cancelled = h.manager.cancel(record.client_order_id)
    assert cancelled.state == OrderState.CANCELED
    assert cancelled.executed_qty == "2"          # still executed
    assert h.manager.local_positions() == {"BTCUSDT": "2"}
    assert any(e["event"] == "cancel_is_not_a_close"
               for e in cancelled.history)
    # Closing is its own reduce-only order.
    closing = reduce_only_intent_for(cancelled, "fecha-parcial", 100.0)
    assert closing.reduce_only and closing.side == "sell"
    assert closing.notional_usd == 200.0
    assert h.submit(closing, close_context(200.0)).state == OrderState.FILLED
    assert h.manager.local_positions() == {}
    assert h.manager.reconcile_with_exchange().ok


def test_incoherent_exchange_record_needs_investigation():
    h = Harness()
    h.transport.script_post("partial", fraction="0.5")
    record = h.submit()
    # Exchange-side record goes backwards: executed 2 -> 1.
    h.transport.fill_resting(record.client_order_id, "0.25")
    refreshed = h.manager.refresh(record.client_order_id)
    assert refreshed.state == OrderState.NEEDS_INVESTIGATION
    assert any("executed_qty_decreased" in r for r in refreshed.reasons)


def test_adverse_slippage_beyond_tolerance_is_flagged_not_filed_clean():
    h = Harness(fill_prices={"BTCUSDT": "110"})   # decision was 100
    record = h.submit()
    assert record.state == OrderState.FILLED
    assert record.needs_investigation
    assert any("execution_slippage_beyond_tolerance" in r
               for r in record.reasons)


# --- reconciliation and persistence -------------------------------------------------------

def test_reconciliation_detects_foreign_order_and_position_divergence():
    h = Harness()
    h.submit()
    assert h.manager.reconcile_with_exchange().ok
    # A foreign open order appears (another process, a human, an intruder).
    h.transport.orders["foreign-1"] = {
        "symbol": "ETHUSDT", "side": "BUY", "clientOrderId": "foreign-1",
        "origQty": "1", "executedQty": "0", "cummulativeQuoteQty": "0",
        "status": "NEW"}
    report = h.manager.reconcile_with_exchange()
    assert not report.ok
    assert any("open_order_unknown_locally" in d for d in report.divergences)
    # And a position the local books never made.
    h.transport.orders["foreign-1"].update(
        status="FILLED", executedQty="1", cummulativeQuoteQty="100")
    report = h.manager.reconcile_with_exchange()
    assert any("position_diverges: ETHUSDT" in d for d in report.divergences)


def test_reconciliation_detects_local_order_missing_on_exchange():
    h = Harness()
    h.transport.script_post("open")
    record = h.submit()
    del h.transport.orders[record.client_order_id]
    report = h.manager.reconcile_with_exchange()
    assert any("open_order_missing_on_exchange" in d
               for d in report.divergences)


def test_unknown_order_survives_restart_and_resolves_by_query(tmp_path):
    h = Harness()
    h.transport.script_post("timeout_before_execute")
    record = h.submit()
    path = tmp_path / "orders.json"
    h.manager.save(path)

    restarted = Harness(transport=h.transport)
    restarted.manager.load(path)
    loaded = restarted.manager.records[record.client_order_id]
    assert loaded.state == OrderState.UNKNOWN      # never forgotten
    resolved = restarted.manager.resolve_unknown(
        record.client_order_id, resend_if_absent=True)
    assert resolved.state == OrderState.FILLED
    assert h.transport.executions == 1


def test_reconciliation_divergence_halts_new_opening_orders():
    # Integration fix 2026-12-17: a named divergence that stops nothing
    # is a log line, not a control. The kill switch must engage, an
    # opening order must be refused, and a reduce-only close must
    # still work (a halt never traps a position).
    h = Harness()
    record = h.submit()
    h.transport.orders["foreign-1"] = {
        "symbol": "ETHUSDT", "side": "BUY", "clientOrderId": "foreign-1",
        "origQty": "1", "executedQty": "0", "cummulativeQuoteQty": "0",
        "status": "NEW"}
    assert not h.manager.reconcile_with_exchange().ok
    assert h.manager.kill_switch.is_active()
    blocked = h.submit(buy(reference="after-divergence"))
    assert blocked.state == OrderState.REFUSED_BEFORE_SEND
    closing = h.manager.submit(
        reduce_only_intent_for(record, "close-after-divergence", 100.0),
        close_context(), decision_price_usd=100.0, mid_price_usd=100.0,
        current_total_exposure_usd=400.0)
    assert closing.state == OrderState.FILLED
