"""Order machine: intent -> pre-trade risk -> idempotent send -> truth.

Gate P2 preparation, 2026-12-17. Offline only: the adapter it drives
has no network transport in this repository and refuses to exist
without P1 + an express recorded decision (``exchange_adapter.py``);
tests and the demo inject the in-memory mock. This is preparation,
not P2 progress (PORTAO.md).

The chain, with no step skippable:

1. **Intent.** Strategy code emits an ``OrderIntent`` (testnet.py),
   never an order. Its deterministic client order id is derived
   first: resubmitting the same decision finds the existing record
   and can never send a second order.
2. **Mandatory pre-trade risk.** The offline guard (caps, reserve,
   shorts, daily loss, kill switch) plus what a single-intent guard
   cannot see: total exposure across symbols, maximum order size,
   and fat-finger / stale-price deviation of the decision price from
   the current mid. Limits are required arguments — this module
   invents no risk numbers. Reduce-only closes are never trapped by
   size/deviation/kill-switch checks (they become warnings); only
   sanity (real prices, not exceeding the position) can refuse them.
3. **Filters and sizing** through ``testnet.py`` against the
   adapter's (TTL-cached) exchangeInfo — not duplicated here.
4. **Idempotent send.** The record is stored *before* the write, so a
   crash cannot forget an order that may exist.
5. **Timeout = unknown, never failed.** An ambiguous write moves to
   ``UNKNOWN`` and is resolved by *querying the client order id*.
   If the exchange has it, that record is adopted — one execution,
   no resend. If it is absent, nothing resends automatically: only
   an explicit operator call (``resolve_unknown(...,
   resend_if_absent=True)``) may re-send, with the same id.
6. **States with legal transitions only** — open, partially filled,
   filled, cancelled, rejected, expired — each response reconciled
   by ``testnet.reconcile_execution_response``. Executed quantity may
   never decrease; a terminal order may never come back to life;
   anything incoherent becomes ``NEEDS_INVESTIGATION``, never a
   rounded-off success.
7. **Reconciliation** of local records/positions against the
   exchange's open orders and account snapshot, divergences named.

**Cancelling an order is not closing a position.** A cancel stops
the unexecuted remainder; whatever executed stays executed and stays
at risk. Closing is a separate reduce-only order
(``reduce_only_intent_for``), which the kill switch never blocks.
"""
from __future__ import annotations

import json
import math
import os
import time
from dataclasses import dataclass, field, replace
from decimal import Decimal
from enum import Enum
from pathlib import Path

from .exchange_adapter import (AmbiguousExecution, ClockSkewError,
                               ExchangeRejected, KillSwitchEngaged,
                               RateLimitBan, RateLimitExhausted)
from .testnet import (GuardContext, OrderIntent, exact_decimal,
                      build_unsigned_quantity_payload_from_exchange_info_document,
                      client_order_id, reconcile_execution_response,
                      validate_order_intent)


class OrderState(str, Enum):
    REFUSED_BEFORE_SEND = "refused_before_send"  # risk/filter/clock
    PENDING_NEW = "pending_new"
    UNKNOWN = "unknown"              # write may have happened
    OPEN = "open"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELED = "canceled"
    REJECTED = "rejected"
    EXPIRED = "expired"
    NEEDS_INVESTIGATION = "needs_investigation"


_TERMINAL = {OrderState.REFUSED_BEFORE_SEND, OrderState.FILLED,
             OrderState.CANCELED, OrderState.REJECTED, OrderState.EXPIRED}
_LIVE = {OrderState.OPEN, OrderState.PARTIALLY_FILLED}
_ALLOWED = {
    OrderState.PENDING_NEW: _LIVE | _TERMINAL | {OrderState.UNKNOWN},
    OrderState.UNKNOWN: _LIVE | _TERMINAL | {OrderState.PENDING_NEW},
    OrderState.OPEN: _LIVE | {OrderState.FILLED, OrderState.CANCELED,
                              OrderState.EXPIRED, OrderState.UNKNOWN},
    OrderState.PARTIALLY_FILLED: {
        OrderState.PARTIALLY_FILLED, OrderState.FILLED,
        OrderState.CANCELED, OrderState.EXPIRED, OrderState.UNKNOWN},
    OrderState.NEEDS_INVESTIGATION: set(),
    **{state: set() for state in _TERMINAL},
}


# --- Pre-trade risk ------------------------------------------------------------

def _positive(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value) and value > 0
    except OverflowError:      # 10**400 crashed math.isfinite (hunt)
        return False


@dataclass(frozen=True)
class PreTradeLimits:
    """Required, caller-owned numbers. No defaults: a risk limit
    nobody chose is a risk limit nobody understands. Pre-register
    the real values before P2 (PORTAO.md), like every other gate
    number."""

    max_order_notional_usd: float
    max_total_exposure_usd: float
    max_mid_deviation_fraction: float

    def __post_init__(self):
        for name in ("max_order_notional_usd", "max_total_exposure_usd",
                     "max_mid_deviation_fraction"):
            value = getattr(self, name)
            if not _positive(value):
                raise ValueError(f"pre_trade_limit_invalid: {name} must "
                                 "be a positive finite number")


@dataclass(frozen=True)
class PreTradeVerdict:
    ok: bool
    reasons: tuple = ()
    warnings: tuple = ()

    @property
    def codes(self) -> tuple:
        return tuple(r.split(":", 1)[0] for r in self.reasons)


def pre_trade_check(intent, context, limits, *, decision_price_usd,
                    mid_price_usd, current_total_exposure_usd,
                    kill_switch=None) -> PreTradeVerdict:
    """Every opening order passes this, or it does not exist.

    Composes ``testnet.validate_order_intent`` (per-coin/short caps,
    reserve, daily loss, kill-switch flag, leverage, shorts) with
    portfolio-level exposure, order size and mid-price deviation.
    The live kill switch, when given, overrides any stale flag in
    the context.
    """
    if not isinstance(intent, OrderIntent) \
            or not isinstance(context, GuardContext) \
            or not isinstance(limits, PreTradeLimits):
        return PreTradeVerdict(False, (
            "pre_trade_wrong_type: OrderIntent, GuardContext and "
            "PreTradeLimits are required",))
    if kill_switch is not None:
        context = replace(context,
                          kill_switch_active=kill_switch.is_active())
    reasons = list(validate_order_intent(intent, context).reasons)
    warnings = []
    opening = intent.reduce_only is not True

    def refuse_or_warn(message):
        (reasons if opening else warnings).append(message)

    if not _positive(decision_price_usd) or not _positive(mid_price_usd):
        # Without real prices nothing can be sized or judged — this
        # refuses even a close, because it cannot be shaped at all.
        reasons.append(
            "pre_trade_price_invalid: decision and mid prices must be "
            "positive finite numbers")
    else:
        deviation = abs(decision_price_usd - mid_price_usd) / mid_price_usd
        if deviation > limits.max_mid_deviation_fraction:
            refuse_or_warn(
                "pre_trade_mid_deviation: decision price deviates "
                f"{deviation:.4%} from the mid, beyond the "
                f"{limits.max_mid_deviation_fraction:.4%} limit "
                "(fat finger or stale data)")
    if _positive(intent.notional_usd) \
            and intent.notional_usd > limits.max_order_notional_usd:
        refuse_or_warn(
            "pre_trade_order_too_large: notional exceeds the maximum "
            "single-order size")
    if not (_positive(current_total_exposure_usd)
            or current_total_exposure_usd == 0
            and isinstance(current_total_exposure_usd, (int, float))
            and not isinstance(current_total_exposure_usd, bool)):
        reasons.append(
            "pre_trade_exposure_invalid: current total exposure must "
            "be a finite number >= 0 (unknown exposure fails closed)")
    elif opening and _positive(intent.notional_usd) and \
            current_total_exposure_usd + intent.notional_usd \
            > limits.max_total_exposure_usd + 1e-9:
        reasons.append(
            "pre_trade_total_exposure: existing + new exposure across "
            "all symbols exceeds the portfolio limit (twenty altcoins "
            "are largely one bet; per-coin caps alone cannot see it)")
    return PreTradeVerdict(ok=not reasons, reasons=tuple(reasons),
                           warnings=tuple(warnings))


# --- Records ----------------------------------------------------------------------

@dataclass
class OrderRecord:
    client_order_id: str
    intent: OrderIntent
    decision_price_usd: str
    state: OrderState = OrderState.PENDING_NEW
    payload: dict | None = None
    executed_qty: str = "0"
    quote_qty: str | None = None
    needs_investigation: bool = False
    reasons: list = field(default_factory=list)
    history: list = field(default_factory=list)

    @property
    def terminal(self) -> bool:
        return self.state in _TERMINAL


@dataclass(frozen=True)
class ReconciliationReport:
    ok: bool
    divergences: tuple = ()


def _now_ms() -> int:
    return int(time.time() * 1000)


class OrderManager:
    """Drives one adapter; owns the local truth about every order."""

    def __init__(self, adapter, limits, *,
                 max_adverse_slippage_fraction, kill_switch=None,
                 clock_ms=_now_ms):
        self.adapter = adapter
        self.limits = limits
        # Required, like the limits: P2 pre-registers the tolerance.
        self._slippage_tolerance = max_adverse_slippage_fraction
        self.kill_switch = kill_switch if kill_switch is not None \
            else adapter.kill_switch
        self._clock_ms = clock_ms
        self.records: dict[str, OrderRecord] = {}

    # -- bookkeeping ---------------------------------------------------------

    def _note(self, record, event, detail=""):
        record.history.append({"at_ms": int(self._clock_ms()),
                               "event": event, "detail": detail})

    def _transition(self, record, new_state, detail=""):
        if new_state == record.state:
            self._note(record, f"still_{new_state.value}", detail)
            return
        if new_state != OrderState.NEEDS_INVESTIGATION \
                and new_state not in _ALLOWED[record.state]:
            record.reasons.append(
                f"illegal_transition: {record.state.value} -> "
                f"{new_state.value} is not a legal order life; the "
                "record is flagged, never silently rewritten")
            new_state = OrderState.NEEDS_INVESTIGATION
        self._note(record, f"{record.state.value}->{new_state.value}",
                   detail)
        record.state = new_state
        if new_state == OrderState.NEEDS_INVESTIGATION:
            record.needs_investigation = True

    # -- submission ------------------------------------------------------------

    def submit(self, intent, context, *, decision_price_usd, mid_price_usd,
               current_total_exposure_usd) -> OrderRecord:
        """The whole chain. Same decision twice = same record, one
        order at most; a refused decision stays refused under its
        reference (a new decision needs a new reference)."""
        if not isinstance(intent, OrderIntent) \
                or not isinstance(context, GuardContext):
            raise ValueError(
                "submit_wrong_type: OrderIntent and GuardContext are "
                "required (strategy code emits intents, never dicts)")
        cid = client_order_id(intent)
        existing = self.records.get(cid)
        if existing is not None:
            if existing.state == OrderState.UNKNOWN:
                self._resolve_by_query(existing)
            self._note(existing, "duplicate_submission_ignored",
                       "same client order id; nothing re-sent")
            return existing
        if any(r.intent.reference == intent.reference
               for r in self.records.values()):
            # The reference IS the decision (2026-12-18 hunt: the same
            # reference recomputed at a slightly different size had a
            # different client id and sent a SECOND order). A new
            # decision needs a new reference, refused orders included.
            record = OrderRecord(cid, intent, str(decision_price_usd))
            self.records[cid] = record
            record.reasons.append(
                "reference_reused: this decision reference already "
                "has a record with different fields; refusing to send "
                "a second order for one decision")
            self._transition(record, OrderState.REFUSED_BEFORE_SEND,
                             "reference reused; nothing was sent")
            return record

        context = replace(context,
                          kill_switch_active=self.kill_switch.is_active())
        record = OrderRecord(cid, intent, str(decision_price_usd))
        self.records[cid] = record   # stored before any write, always

        verdict = pre_trade_check(
            intent, context, self.limits,
            decision_price_usd=decision_price_usd,
            mid_price_usd=mid_price_usd,
            current_total_exposure_usd=current_total_exposure_usd,
            kill_switch=self.kill_switch)
        record.reasons.extend(verdict.warnings)
        if not verdict.ok:
            record.reasons.extend(verdict.reasons)
            self._transition(record, OrderState.REFUSED_BEFORE_SEND,
                             "pre-trade risk refused; nothing was sent")
            return record
        try:
            record.payload = \
                build_unsigned_quantity_payload_from_exchange_info_document(
                    intent, context, self.adapter.endpoint_url,
                    str(decision_price_usd), self.adapter.exchange_info())
        except ValueError as exc:
            record.reasons.append(str(exc))
            self._transition(record, OrderState.REFUSED_BEFORE_SEND,
                             "guard/filters refused; nothing was sent")
            return record
        return self._send(record)

    def _send(self, record) -> OrderRecord:
        try:
            response = self.adapter.place_order(record.payload)
        except AmbiguousExecution as exc:
            record.reasons.append(str(exc))
            self._transition(record, OrderState.UNKNOWN,
                             "timeout/5xx: unknown, never assumed failed")
            self._resolve_by_query(record)
            return record
        except RateLimitBan as exc:
            record.reasons.append(str(exc))
            self._transition(record, OrderState.UNKNOWN,
                             "banned mid-write; resolve by query after "
                             "the halt is cleared by the operator")
            return record
        except (RateLimitExhausted, KillSwitchEngaged,
                ClockSkewError) as exc:
            record.reasons.append(str(exc))
            self._transition(record, OrderState.REFUSED_BEFORE_SEND,
                             "explicitly not accepted; safe to decide "
                             "again under a new reference")
            return record
        except ExchangeRejected as exc:
            record.reasons.append(str(exc))
            if "DUPLICATE" in str(exc.body.get("code", "")).upper():
                # The exchange already knows this id: adopt its record
                # instead of inventing a second order.
                self._transition(record, OrderState.UNKNOWN,
                                 "duplicate id reported; querying")
                self._resolve_by_query(record)
                return record
            self._transition(record, OrderState.REJECTED,
                             "explicit exchange refusal")
            record.needs_investigation = True
            return record
        self._apply_response(record, response)
        return record

    # -- truth from the exchange -------------------------------------------------

    def _apply_response(self, record, response):
        verdict = reconcile_execution_response(
            record.payload, response, record.decision_price_usd,
            self._slippage_tolerance)
        record.reasons.extend(verdict.reasons)
        if verdict.executed_qty is not None \
                and Decimal(verdict.executed_qty) \
                < Decimal(record.executed_qty):
            record.reasons.append(
                "executed_qty_decreased: executed quantity can never "
                "go backwards; somebody's record is wrong")
            self._transition(record, OrderState.NEEDS_INVESTIGATION)
            return record
        if verdict.executed_qty is not None:
            record.executed_qty = verdict.executed_qty
            record.quote_qty = verdict.quote_qty
        record.needs_investigation = record.needs_investigation \
            or verdict.needs_investigation
        status = response.get("status") if isinstance(response, dict) \
            else None
        state = {
            "filled": OrderState.FILLED,
            "partially_filled": OrderState.PARTIALLY_FILLED,
            "rejected": OrderState.REJECTED,
            "open": OrderState.OPEN,
            "unexplained": OrderState.NEEDS_INVESTIGATION,
        }.get(verdict.classification)
        if state is None:   # terminal_partial / terminal_unfilled
            state = OrderState.CANCELED if status == "CANCELED" \
                else OrderState.EXPIRED
        self._transition(record, state, verdict.classification)
        return record

    def _resolve_by_query(self, record):
        remote = self.adapter.query_order(record.intent.symbol,
                                          record.client_order_id)
        if remote is None:
            self._note(record, "query_says_absent",
                       "staying UNKNOWN; no automatic resend")
            return record
        return self._apply_response(record, remote)

    def refresh(self, cid) -> OrderRecord:
        record = self.records[cid]
        remote = self.adapter.query_order(record.intent.symbol, cid)
        if remote is None:
            if record.state != OrderState.UNKNOWN \
                    and not record.terminal:
                record.reasons.append(
                    "order_missing_on_exchange: a live local order the "
                    "exchange does not know is an incident")
                self._transition(record, OrderState.NEEDS_INVESTIGATION)
            else:
                self._note(record, "query_says_absent")
            return record
        return self._apply_response(record, remote)

    def resolve_unknown(self, cid, resend_if_absent=False) -> OrderRecord:
        """Operator resolution of an UNKNOWN order.

        Query first, always. Re-sending is allowed only when the
        operator explicitly confirms absence (``resend_if_absent``)
        and even then it is the same payload with the same client
        order id, so the exchange can still deduplicate it.
        """
        record = self.records[cid]
        if record.state != OrderState.UNKNOWN:
            return record
        remote = self.adapter.query_order(record.intent.symbol, cid)
        if remote is not None:
            return self._apply_response(record, remote)
        if not resend_if_absent:
            self._note(record, "absent_not_resent",
                       "operator confirmation required to re-send")
            return record
        self._transition(record, OrderState.PENDING_NEW,
                         "operator confirmed absence; re-sending the "
                         "same id once")
        return self._send(record)

    def cancel(self, cid) -> OrderRecord:
        """Cancel the unexecuted remainder. NOT a close: executed
        quantity stays executed and at risk (see module docstring)."""
        record = self.records[cid]
        if record.terminal:
            self._note(record, "cancel_ignored_terminal")
            return record
        try:
            response = self.adapter.cancel_order(record.intent.symbol,
                                                 cid)
        except AmbiguousExecution as exc:
            record.reasons.append(str(exc))
            self._transition(record, OrderState.UNKNOWN,
                             "cancel outcome unknown; querying")
            return self._resolve_by_query(record)
        except ExchangeRejected as exc:
            record.reasons.append(str(exc))
            return self.refresh(cid)   # e.g. it filled first: learn it
        self._apply_response(record, response)
        self._note(record, "cancel_is_not_a_close",
                   f"executed {record.executed_qty} stays executed; "
                   "closing it is a separate reduce-only order")
        return record

    # -- reconciliation ------------------------------------------------------------

    def local_positions(self) -> dict:
        net: dict[str, Decimal] = {}
        for record in self.records.values():
            qty = Decimal(record.executed_qty)
            if record.intent.side.strip().lower() == "sell":
                qty = -qty
            net[record.intent.symbol] = net.get(record.intent.symbol,
                                                Decimal(0)) + qty
        return {s: format(q.normalize(), "f")
                for s, q in net.items() if q != 0}

    def reconcile_with_exchange(self) -> ReconciliationReport:
        """Local truth x exchange truth: open orders and positions.

        Run on start-up, after any incident, and before releasing the
        kill switch (runbook). Divergences are named, never auto-fixed:
        which side is wrong is an operator judgement. They DO halt new
        opening orders (integration fix, 2026-12-17: the report alone
        stopped nothing): the kill switch engages with the divergences
        as its written reason, so queries, cancels and reduce-only
        closes keep working and only a deliberate release re-arms.
        """
        divergences = []
        # Corrupt remote data used to crash here WITHOUT engaging the
        # kill switch (2026-12-18 hunt): unreadable truth is itself a
        # divergence, named and halting, never an exception.
        remote_open = {}
        for entry in self.adapter.open_orders():
            cid = entry.get("clientOrderId") \
                if isinstance(entry, dict) else None
            if not isinstance(cid, str) or not cid:
                divergences.append(
                    "open_order_unreadable: an exchange open order "
                    f"has no usable client order id ({entry!r:.120})")
            elif cid in remote_open:
                divergences.append(
                    f"open_order_duplicated_on_exchange: {cid} is "
                    "listed open more than once")
            else:
                remote_open[cid] = entry
        local_live = {cid: r for cid, r in self.records.items()
                      if r.state in _LIVE}
        for cid in sorted(set(remote_open) - set(local_live)):
            divergences.append(
                f"open_order_unknown_locally: {cid} is open on the "
                "exchange and not live locally (foreign or forgotten "
                "order — stop and understand it)")
        for cid in sorted(set(local_live) - set(remote_open)):
            divergences.append(
                f"open_order_missing_on_exchange: {cid} is live "
                "locally and not open on the exchange")
        for cid in sorted(set(local_live) & set(remote_open)):
            remote_qty = exact_decimal(
                remote_open[cid].get("executedQty"))
            if remote_qty is None or remote_qty \
                    != Decimal(local_live[cid].executed_qty):
                divergences.append(
                    f"executed_qty_diverges: {cid} local "
                    f"{local_live[cid].executed_qty} x exchange "
                    f"{remote_open[cid].get('executedQty')!r}")
        remote_positions = self.adapter.account_snapshot() \
            .get("positions", {})
        if not isinstance(remote_positions, dict):
            divergences.append(
                "positions_unreadable: account positions are not a "
                "record; exposure is unknown, so trading halts")
            remote_positions = {}
        local_positions = self.local_positions()
        for symbol in sorted(set(local_positions)
                             | {k for k in remote_positions
                                if isinstance(k, str)}):
            local = Decimal(local_positions.get(symbol, "0"))
            remote = exact_decimal(remote_positions.get(symbol, "0"))
            if remote is None:
                divergences.append(
                    f"position_unreadable: {symbol} exchange "
                    f"position {remote_positions.get(symbol)!r} is "
                    "not an exact decimal")
            elif local != remote:
                divergences.append(
                    f"position_diverges: {symbol} local {local} x "
                    f"exchange {remote}")
        if any(not isinstance(k, str) for k in remote_positions):
            divergences.append(
                "positions_unreadable: a position symbol is not a string")
        if divergences and not self.kill_switch.is_active():
            self.kill_switch.engage(
                "reconciliation divergence, new opening orders halted: "
                + "; ".join(divergences))
        return ReconciliationReport(ok=not divergences,
                                    divergences=tuple(divergences))

    # -- persistence (crash/restart) -------------------------------------------------

    def save(self, path):
        """Atomic JSON snapshot; UNKNOWN orders survive a restart as
        UNKNOWN and must be resolved by query, never forgotten."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = [{
            "client_order_id": r.client_order_id,
            "intent": {"side": r.intent.side, "symbol": r.intent.symbol,
                       "notional_usd": r.intent.notional_usd,
                       "reference": r.intent.reference,
                       "reduce_only": r.intent.reduce_only,
                       "short": r.intent.short,
                       "leverage": r.intent.leverage,
                       **({"quantity": r.intent.quantity}
                          if r.intent.quantity is not None else {})},
            "decision_price_usd": r.decision_price_usd,
            "state": r.state.value, "payload": r.payload,
            "executed_qty": r.executed_qty, "quote_qty": r.quote_qty,
            "needs_investigation": r.needs_investigation,
            "reasons": r.reasons, "history": r.history,
        } for r in self.records.values()]
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
        os.replace(tmp, path)

    def load(self, path):
        """Load a snapshot whole or refuse it whole (2026-12-18 hunt:
        a duplicated id silently overwrote the first record, a forged
        id / NaN quantity loaded cleanly, and PENDING_NEW -- the
        crash-mid-write state -- came back as if nothing may have
        been sent, so it was never queried). PENDING_NEW therefore
        revives as UNKNOWN: the write may have happened.
        """
        def corrupt(detail):
            raise ValueError(f"order_records_corrupt: {detail}; "
                             "refusing the whole file, keeping nothing")
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception:
            corrupt("not readable JSON")
        if not isinstance(data, list):
            corrupt("top level is not a list of records")
        loaded = {}
        references = set()
        for item in data:
            if not isinstance(item, dict) \
                    or not isinstance(item.get("intent"), dict):
                corrupt("a record is not an object with an intent")
            try:
                intent = OrderIntent(**item["intent"])
                cid = client_order_id(intent)
                state = OrderState(item["state"])
            except Exception:
                corrupt("an intent or state does not validate")
            if item.get("client_order_id") != cid:
                corrupt("a client order id does not derive from its "
                        "intent (forged or spliced record)")
            if cid in loaded or intent.reference in references:
                corrupt("a client order id or decision reference "
                        "appears twice")
            references.add(intent.reference)
            executed = exact_decimal(item.get("executed_qty"))
            quote = item.get("quote_qty")
            price = exact_decimal(item.get("decision_price_usd"))
            if executed is None or executed < 0 \
                    or (quote is not None
                        and (exact_decimal(quote) is None
                             or exact_decimal(quote) < 0)) \
                    or price is None or price <= 0 \
                    or not isinstance(item.get("needs_investigation"),
                                      bool) \
                    or item.get("payload") is not None \
                    and not isinstance(item.get("payload"), dict) \
                    or not isinstance(item.get("reasons"), list) \
                    or not isinstance(item.get("history"), list):
                corrupt("a record carries unusable amounts or flags")
            record = OrderRecord(
                cid, intent, item["decision_price_usd"], state=state,
                payload=item["payload"],
                executed_qty=item["executed_qty"],
                quote_qty=quote,
                needs_investigation=item["needs_investigation"],
                reasons=list(item["reasons"]),
                history=list(item["history"]))
            if state == OrderState.PENDING_NEW:
                record.state = OrderState.UNKNOWN
                self._note(record, "pending_new_revived_as_unknown",
                           "restart after a possible mid-write crash; "
                           "resolve by query, never assume unsent")
            loaded[cid] = record
        if set(loaded) & set(self.records):
            corrupt("a record already exists in this manager")
        self.records.update(loaded)
        return self

def reduce_only_intent_for(record, reference, price_usd) -> OrderIntent:
    """The closing order a cancel never was: reduce-only, opposite
    side, sized BY QUANTITY to what actually executed (2026-12-18:
    notional sizing stranded dust the moment the price moved; the
    notional still travels at the given price for the dollar bound).
    The caller's context must report the position quantity."""
    executed = Decimal(record.executed_qty)
    if executed <= 0:
        raise ValueError(
            "nothing_to_close: this order executed nothing; there is "
            "no position from it to close")
    if not _positive(price_usd):
        raise ValueError("close_price_invalid: price must be positive")
    side = "sell" if record.intent.side.strip().lower() == "buy" \
        else "buy"
    return OrderIntent(
        side=side, symbol=record.intent.symbol,
        notional_usd=float(executed * Decimal(str(price_usd))),
        reference=reference, reduce_only=True, short=record.intent.short,
        quantity=format(executed.normalize(), "f"))
