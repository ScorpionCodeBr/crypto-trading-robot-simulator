"""Generic exchange adapter + testnet adapter, OFF behind the gate.

Gate P2 preparation, 2026-12-17. What exists here and what does not:

- A small generic interface (``ExchangeAdapter``) and one
  implementation (``GatedTestnetAdapter``) that **refuses to be
  constructed** unless gate P1 passed AND an express, dated, recorded
  decision to start testnet is supplied (PORTAO.md). Passing P1 alone
  authorises nothing; a decision alone authorises nothing.
- **No network transport ships in this repository.** The transport is
  injected; today the only one is the in-memory mock
  (``mock_exchange.py``). There is no HTTP client import, no account,
  no key and no signature wiring here — so this code cannot reach a
  testnet, let alone mainnet, even if misused. Endpoints still pass
  the offline allowlist in ``testnet.py`` (exact testnet hosts only).
- This is preparation, **not P2 progress**: P2 is >= 14 days of real
  testnet behaviour in market time, after P1. Code cannot shorten it
  and must never be counted as if it had.

Behaviour the future layer inherits, tested offline now:

- Symbol filters come from the exchange's own exchangeInfo, cached
  with a TTL and re-fetched when stale (filters change; boot-time
  copies rot). Sizing/filter validation itself is ``testnet.py``'s —
  not duplicated here.
- Clock discipline: server time is checked before every order and
  judged by ``testnet.validate_request_timing`` (recvWindow <=
  5000 ms). A drifting clock is refused, never masked by widening
  the window.
- Rate limits: HTTP 429 is an explicit refusal — back off respecting
  ``Retry-After``, exponential otherwise, bounded attempts, same
  idempotency id on retry. HTTP 418 (ban) is a hard stop: the kill
  switch engages, every further call refuses, and only a recorded
  operator act clears it. A ban is never routed around (no second
  IP, no retry storm) — that would breach exchange terms and deepen
  the punishment.
- Ambiguity is named, never guessed: a timeout or 5xx on a *write*
  raises ``AmbiguousExecution`` (the order may exist). Only the order
  machine may resolve it, by querying the client order id — never by
  blindly resending (``order_machine.py``).
- The kill switch blocks opening orders at this layer too (defence in
  depth under the pre-trade risk check) and never blocks queries,
  cancels or reduce-only closes.

Paths and wire field names are generic defaults in ``ExchangePaths``;
the concrete exchange's current documentation is confirmed at P2
time, in a dated change, before any transport is written.
"""
from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Protocol

from .kill_switch import KillSwitch
from .portao import ResultadoPortao
from .testnet import (ValidationResult, exact_decimal, is_valid_symbol,
                      validate_endpoint, validate_request_timing)

# Registered 2026-12-18 (DATED_QUEUE.md item 4), before P2 runs: the
# longest exchange-asked Retry-After this adapter sleeps out. It is
# NOT the exponential-backoff cap (60 s, our own guess when the
# exchange asks for nothing): a legitimate asked wait of e.g. 120 s
# used to stop-and-alert only for exceeding our guess. 300 s because
# the cycle is hourly and at most 3 rate-limit retries are allowed,
# so even three maximal asked waits (15 min) end well inside one
# cycle; a longer ask is a ban-shaped event (418 is its own hard
# stop) or a broken header, and the rule is stop, alert the
# operator, never sleep it out and never retry early. Changing the
# number is a new dated registration, not a constructor knob.
RETRY_AFTER_MAX_SECONDS = 300.0


# --- Errors ------------------------------------------------------------------

class ExchangeError(RuntimeError):
    """Base; messages start with a stable machine-readable code."""


class GateClosedError(ExchangeError):
    """P1 not passed and/or no express recorded decision."""


class KillSwitchEngaged(ExchangeError):
    pass


class ClockSkewError(ExchangeError):
    pass


class RateLimitBan(ExchangeError):
    """HTTP 418: stop everything, wait, fix the cause. Never evade."""


class RateLimitExhausted(ExchangeError):
    pass


class TransportTimeout(ExchangeError):
    """Raised by transports; on a write this means UNKNOWN, not failed."""


class AmbiguousExecution(ExchangeError):
    """A write whose outcome is unknown. Query the client order id."""


class ExchangeRejected(ExchangeError):
    def __init__(self, status, body=None):
        self.status = status
        self.body = body if isinstance(body, dict) else {}
        code = self.body.get("code")
        super().__init__(
            f"exchange_rejected: HTTP {status}"
            + (f" code {code}" if code is not None else "")
            + " (explicit refusal; the order was not accepted)")


# --- Transport (injected; none ships) -----------------------------------------

@dataclass(frozen=True)
class TransportResponse:
    status: int
    headers: dict = field(default_factory=dict)
    body: object = None


class Transport(Protocol):
    def request(self, method: str, path: str,
                params: dict) -> TransportResponse: ...


@dataclass(frozen=True)
class ExchangePaths:
    """Generic paths; confirmed against current docs at P2."""

    time: str = "/time"
    exchange_info: str = "/exchange-info"
    order: str = "/order"
    open_orders: str = "/open-orders"
    account: str = "/account"


class ExchangeAdapter(Protocol):
    """The whole surface the order machine may use. No withdrawal,
    transfer or leverage method exists — absence is the control."""

    def server_time_ms(self) -> int: ...
    def exchange_info(self, force: bool = False) -> dict: ...
    def place_order(self, payload: dict) -> dict: ...
    def query_order(self, symbol: str, client_order_id: str): ...
    def cancel_order(self, symbol: str, client_order_id: str) -> dict: ...
    def open_orders(self, symbol=None) -> list: ...
    def account_snapshot(self) -> dict: ...


# --- The gate -------------------------------------------------------------------

@dataclass(frozen=True)
class ExpressDecision:
    """The owner's express decision, as a record — not a boolean.

    ``scope`` must be exactly ``"testnet_p2"`` (a decision about
    something else, above all real money, never unlocks this);
    ``decided_on`` is an ISO date; ``record`` points at where it is
    written down (e.g. a dated PORTAO.md entry).
    """

    scope: str
    decided_on: str
    record: str


@dataclass(frozen=True)
class GateAuthorization:
    p1: ResultadoPortao | None = None
    decision: ExpressDecision | None = None


def authorize_testnet(authorization, today=None) -> ValidationResult:
    """Would testnet be allowed to start? Fail closed, every reason.

    Requires BOTH a passing P1 result with no blockers AND an express
    recorded decision scoped to testnet. This function authorises a
    *mock-transport rehearsal* today; it cannot create an account, a
    key or a network route, and it never authorises real money.

    ``today`` is injected (2026-12-18, DATED_QUEUE item 4): a
    decision dated in the future has not been taken yet and
    authorises nothing. None means the real UTC date; tests and
    rehearsals pass their synthetic date explicitly instead of
    depending on the wall clock. No expiry is invented: an old
    decision is judged by its record, not by an unregistered age.
    """
    if today is None:
        today = datetime.now(timezone.utc).date()
    reasons = []
    if not isinstance(authorization, GateAuthorization):
        return ValidationResult(False, (
            "gate_authorization_absent: testnet stays off without a "
            "GateAuthorization (P1 passed + express recorded decision)",))
    p1 = authorization.p1
    if not isinstance(p1, ResultadoPortao) or p1.fase != "P1":
        reasons.append(
            "gate_p1_absent: a P1 gate result is required; testnet "
            "never starts on an assertion")
    elif p1.aprovado is not True \
            or not isinstance(p1.bloqueios, (list, tuple)) \
            or p1.bloqueios:
        # bloqueios=None/""/0 are falsy, not "no blockers" (hunt).
        reasons.append(
            "gate_p1_not_passed: P1 (thesis evidence) has not passed "
            "cleanly; P2 preparation is not P2 (PORTAO.md)")
    decision = authorization.decision
    if not isinstance(decision, ExpressDecision):
        reasons.append(
            "gate_decision_absent: passing P1 authorises nothing by "
            "itself; an express, dated, recorded decision to start "
            "testnet is required")
    else:
        if decision.scope != "testnet_p2":
            reasons.append(
                "gate_decision_scope: the decision must be scoped "
                "exactly to 'testnet_p2'")
        try:
            decided = date.fromisoformat(decision.decided_on)
        except (TypeError, ValueError):
            decided = None
            reasons.append(
                "gate_decision_undated: decided_on must be an ISO date")
        if not isinstance(today, date) or isinstance(today, datetime):
            reasons.append(
                "gate_today_invalid: the injected today must be a "
                "datetime.date (a dated decision is never judged "
                "against a guess)")
        elif decided is not None and decided > today:
            reasons.append(
                "gate_decision_future: decided_on is after today; "
                "a decision not yet taken authorises nothing")
        if not isinstance(decision.record, str) \
                or not decision.record.strip():
            reasons.append(
                "gate_decision_unrecorded: the decision must point at "
                "where it is written down")
    return ValidationResult(ok=not reasons, reasons=tuple(reasons))


# --- The gated adapter -----------------------------------------------------------

def _now_ms() -> int:
    return int(time.time() * 1000)


_WIRE_FIELDS = ("symbol", "side", "type", "quantity",
                "newClientOrderId", "reduceOnly")


class GatedTestnetAdapter:
    """Testnet adapter that is off until the gate says otherwise.

    Construction raises ``GateClosedError`` without full
    authorization, and ``ValueError`` for a non-allowlisted endpoint
    or a missing transport. ``sleeper``/``clock_ms`` are injectable so
    backoff and clock checks are tested without waiting or a network.
    """

    def __init__(self, endpoint_url, transport, authorization=None,
                 kill_switch=None, clock_ms=_now_ms, sleeper=time.sleep,
                 recv_window_ms=5000, paths=ExchangePaths(),
                 exchange_info_ttl_ms=900_000,
                 max_rate_limit_retries=3, max_read_retries=2,
                 base_backoff_seconds=1.0, max_backoff_seconds=60.0,
                 today=None):
        verdict = authorize_testnet(authorization, today=today)
        if not verdict.ok:
            raise GateClosedError("; ".join(verdict.reasons))
        endpoint = validate_endpoint(endpoint_url)
        if not endpoint.ok:
            raise ValueError("; ".join(endpoint.reasons))
        if transport is None or not hasattr(transport, "request"):
            raise ValueError(
                "transport_absent: no transport ships in this "
                "repository; one must be injected explicitly")
        self.endpoint_url = endpoint_url
        self.environment = endpoint.environment
        self._transport = transport
        # Snapshot what was validated: mutating the caller's objects
        # later cannot widen what this instance was authorised for.
        self._authorized_scope = authorization.decision.scope
        self.kill_switch = kill_switch if kill_switch is not None \
            else KillSwitch()
        self._clock_ms = clock_ms
        self._sleeper = sleeper
        self._recv_window_ms = recv_window_ms
        self._paths = paths
        self._info_ttl_ms = exchange_info_ttl_ms
        self._info_cache = None        # (fetched_at_ms, document)
        self._max_429 = max_rate_limit_retries
        self._max_read = max_read_retries
        self._base_backoff = base_backoff_seconds
        self._max_backoff = max_backoff_seconds
        self._ban_halt = None

    # -- rate limits / transport core --------------------------------------

    def _retry_after_seconds(self, headers):
        if not isinstance(headers, dict):
            return None
        for key, value in headers.items():
            if str(key).lower() != "retry-after":
                continue
            if isinstance(value, bool) or not isinstance(
                    value, (str, int, float)):
                return math.nan
            try:
                # A numeric but impossible ask (NaN, negative) is
                # returned as-is so the caller stops: falling back
                # to our own backoff retried into a limit whose
                # terms we could not read (2026-12-18).
                return float(value)
            except ValueError:
                pass
            # The other legal form, an HTTP-date, used to fall back
            # to a 1 s backoff -- retrying early into a limit that
            # asked for two hours (2026-12-18 hidden clients). Read
            # it against the injected clock; a header that is
            # neither form is unreadable terms, so the caller stops
            # (NaN fails its finite check) instead of guessing.
            from email.utils import parsedate_to_datetime
            try:
                quando = parsedate_to_datetime(str(value).strip())
            except (TypeError, ValueError):
                return math.nan
            if quando is None:
                return math.nan
            if quando.tzinfo is None:
                quando = quando.replace(tzinfo=timezone.utc)
            agora = datetime.fromtimestamp(self._clock_ms() / 1000,
                                           tz=timezone.utc)
            # A date already past is an open window, not an
            # impossible ask; our own backoff is still the floor.
            return max(0.0, (quando - agora).total_seconds())
        return None

    def _request(self, method, path, params, write=False,
                 allow_statuses=()):
        if self._ban_halt:
            raise RateLimitBan(
                "rate_limit_ban_halt: a ban (HTTP 418) halted this "
                "adapter; only a recorded operator act clears it — "
                "a ban is never routed around")
        rate_retries = read_retries = 0
        while True:
            try:
                response = self._transport.request(method, path,
                                                   dict(params))
            except TransportTimeout:
                if write:
                    raise AmbiguousExecution(
                        "execution_unknown_timeout: the write timed "
                        "out; the order may exist. Query the client "
                        "order id — never blindly resend") from None
                if read_retries >= self._max_read:
                    raise
                read_retries += 1
                self._sleeper(min(self._max_backoff,
                                  self._base_backoff * 2 ** read_retries))
                continue
            status = response.status
            if isinstance(status, bool) or not isinstance(status, int):
                if write:
                    raise AmbiguousExecution(
                        f"execution_unknown_status: HTTP status "
                        f"{status!r} is not an integer; the order may "
                        "exist. Query the client order id")
                raise ExchangeError(
                    f"exchange_status_invalid: HTTP status {status!r} "
                    "is not an integer")
            if status in allow_statuses or 200 <= status < 300:
                return response
            if status < 400 or status == 408:
                # Redirects are never followed and 408 means the
                # server gave up waiting: neither is an explicit
                # refusal, so a write is UNKNOWN, never "rejected --
                # the order was not accepted" (2026-12-18 hunt).
                if write:
                    raise AmbiguousExecution(
                        f"execution_unknown_http_{status}: HTTP "
                        f"{status} on a write is not an explicit "
                        "refusal; the order may exist. Query the "
                        "client order id")
                raise ExchangeError(
                    f"exchange_unexpected_http_{status}: redirects "
                    "and timeouts on reads are refused, never followed")
            if status == 418:
                self._ban_halt = "HTTP 418"
                self.kill_switch.engage(
                    "rate-limit ban (HTTP 418): hard stop, wait out "
                    "the ban, fix the cause; never evade it")
                raise RateLimitBan(
                    "rate_limit_ban: HTTP 418 — kill switch engaged, "
                    "adapter halted until a recorded operator act")
            if status == 429:
                # Explicit refusal, not ambiguity: retrying with the
                # SAME client order id cannot double an order.
                if rate_retries >= self._max_429:
                    raise RateLimitExhausted(
                        "rate_limit_exhausted: still limited after "
                        f"{self._max_429} bounded retries; pause "
                        "non-critical work and alert the operator")
                delay = self._retry_after_seconds(response.headers)
                if delay is not None and (
                        not math.isfinite(delay) or delay < 0
                        or delay > RETRY_AFTER_MAX_SECONDS):
                    # Retry-After: inf / 999999999 slept for years,
                    # and NaN/negative fell back to retrying early
                    # (2026-12-18). The registered bound decides:
                    # an asked wait inside it is slept exactly,
                    # beyond it (or unreadable) stops and alerts.
                    raise RateLimitExhausted(
                        "rate_limit_retry_after_beyond_bound: the "
                        "exchange asked for a wait beyond the "
                        f"registered {RETRY_AFTER_MAX_SECONDS:.0f}s "
                        "bound (or an impossible one); pause and "
                        "alert the operator, never sleep it out or "
                        "retry early")
                own = min(self._max_backoff,
                          self._base_backoff * 2 ** rate_retries)
                # Both are floors: Retry-After 0 never retries at once.
                delay = own if delay is None else max(delay, own)
                rate_retries += 1
                self._sleeper(delay)
                continue
            if status >= 500:
                if write:
                    raise AmbiguousExecution(
                        f"execution_unknown_5xx: HTTP {status} on a "
                        "write; the order may exist. Query the client "
                        "order id — never blindly resend")
                if read_retries >= self._max_read:
                    raise ExchangeError(
                        f"exchange_unavailable: HTTP {status} on a "
                        "read after bounded retries")
                read_retries += 1
                self._sleeper(min(self._max_backoff,
                                  self._base_backoff * 2 ** read_retries))
                continue
            raise ExchangeRejected(status, response.body)

    def clear_ban_halt(self, operator_note):
        """Operator act after the ban expired and the cause is fixed.
        Does NOT release the kill switch — that is its own recorded
        decision, after reconciliation (runbook)."""
        if not isinstance(operator_note, str) or not operator_note.strip():
            raise ValueError(
                "ban_halt_note_required: clearing a ban halt requires "
                "a written operator note")
        self._ban_halt = None

    # -- reads ----------------------------------------------------------------

    def server_time_ms(self) -> int:
        body = self._request("GET", self._paths.time, {}).body
        value = body.get("serverTime") if isinstance(body, dict) else None
        if isinstance(value, bool) or not isinstance(value, int):
            raise ExchangeError(
                "server_time_invalid: the time endpoint must report "
                "integer epoch milliseconds")
        return value

    def check_clock(self) -> int:
        """Local timestamp, only if the exchange would accept it."""
        server = self.server_time_ms()
        now = int(self._clock_ms())
        verdict = validate_request_timing(now, server,
                                          self._recv_window_ms)
        if not verdict.ok:
            raise ClockSkewError(
                "; ".join(verdict.reasons)
                + " (fix the clock — NTP — never widen recvWindow)")
        return now

    def exchange_info(self, force=False) -> dict:
        now = int(self._clock_ms())
        if not force and self._info_cache is not None \
                and 0 <= now - self._info_cache[0] < self._info_ttl_ms:
            # Negative age (clock jumped backwards) is stale, not fresh.
            return self._info_cache[1]
        body = self._request("GET", self._paths.exchange_info, {}).body
        if not isinstance(body, dict):
            raise ExchangeError(
                "exchange_info_invalid: expected a document object")
        self._info_cache = (now, body)
        return body

    def query_order(self, symbol, client_order_id):
        """The order record, or None when the exchange says it does
        not exist. This — not a resend — resolves a timeout."""
        response = self._request(
            "GET", self._paths.order,
            {"symbol": symbol, "origClientOrderId": client_order_id},
            allow_statuses=(404,))
        return None if response.status == 404 else response.body

    def open_orders(self, symbol=None) -> list:
        params = {} if symbol is None else {"symbol": symbol}
        body = self._request("GET", self._paths.open_orders, params).body
        if not isinstance(body, list):
            raise ExchangeError("open_orders_invalid: expected a list")
        return body

    def account_snapshot(self) -> dict:
        body = self._request("GET", self._paths.account, {}).body
        if not isinstance(body, dict):
            raise ExchangeError("account_invalid: expected an object")
        return body

    # -- writes -----------------------------------------------------------------

    def place_order(self, payload) -> dict:
        """Send one guard-shaped payload. Unsigned rehearsal shape:
        signing is wired at P2 with a real transport, neither of
        which exists in this repository."""
        quantity = exact_decimal(payload.get("quantity")) \
            if isinstance(payload, dict) else None
        if not isinstance(payload, dict) \
                or not is_valid_symbol(payload.get("symbol")) \
                or payload.get("side") not in ("BUY", "SELL") \
                or payload.get("type") != "MARKET" \
                or quantity is None or quantity <= 0 \
                or not isinstance(payload.get("newClientOrderId"), str) \
                or not re.match(r"^[A-Za-z0-9._-]{1,64}\Z",
                                payload["newClientOrderId"]) \
                or ("reduceOnly" in payload
                    and not isinstance(payload["reduceOnly"], bool)):
            # Truthiness was the whole check (2026-12-18 hunt):
            # reduceOnly="false" bypassed the kill switch, and
            # quantity "-5"/"NaN", side "HOLD" all "executed".
            raise ValueError(
                "payload_unshaped: only a guard-shaped payload (valid "
                "symbol, BUY/SELL MARKET, positive exact quantity, "
                "idempotency id, bool reduceOnly) may be placed; "
                "build it through testnet.py, never by hand")
        if payload.get("environment") not in (None, self.environment):
            raise ValueError(
                "payload_environment_mismatch: the payload was shaped "
                "for another environment than this adapter")
        if self.kill_switch.is_active() and not payload.get("reduceOnly"):
            raise KillSwitchEngaged(
                "kill_switch_active: opening orders are stopped "
                f"({self.kill_switch.status().reason}); queries, "
                "cancels and reduce-only closes still work")
        params = {k: payload[k] for k in _WIRE_FIELDS if k in payload}
        params["timestamp"] = self.check_clock()
        params["recvWindow"] = self._recv_window_ms
        return self._request("POST", self._paths.order, params,
                             write=True).body

    def cancel_order(self, symbol, client_order_id) -> dict:
        """Cancel an OPEN order. This never closes a position: any
        quantity already executed stays executed, and closing it is
        a separate reduce-only order (runbook, order_machine)."""
        return self._request(
            "DELETE", self._paths.order,
            {"symbol": symbol, "origClientOrderId": client_order_id},
            write=True).body
