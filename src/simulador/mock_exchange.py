"""In-memory mock exchange transport — the only transport that ships.

Gate P2 preparation, 2026-12-17. ``exchange_adapter.py`` deliberately
contains no network code; this mock is what tests and the offline demo
inject instead. It is a *behaviour* mock, not a market: prices are
whatever the caller scripts, liquidity is infinite and fills are
scripted — nothing measured against it says anything about returns,
and it must never be presented as testnet evidence (PORTAO.md).

What it faithfully reproduces is the dangerous part of an exchange:

- a write can execute and still time out (the client learns nothing);
- a write can time out without executing;
- duplicate client order ids are rejected, never double-executed;
- orders can rest open, fill partially, reject, or be cancelled with
  a partial fill already booked;
- rate limits (429 + ``Retry-After``), bans (418) and 5xx happen.

Every call is recorded in ``calls`` so tests can prove, for example,
that a timeout produced exactly one execution and a query — not a
second order.
"""
from __future__ import annotations

from decimal import Decimal

from .exchange_adapter import (ExchangePaths, TransportResponse,
                               TransportTimeout)


class InMemoryExchangeTransport:
    """Scriptable, deterministic, no network, no account, no key."""

    def __init__(self, exchange_info, server_time_ms=1_700_000_000_000,
                 fill_prices=None, paths=None):
        self.exchange_info_document = exchange_info
        self._server_time = server_time_ms
        self.fill_prices = dict(fill_prices or {})
        self.paths = ExchangePaths() if paths is None else paths
        self.orders: dict[str, dict] = {}   # client order id -> record
        self.calls: list[tuple] = []
        self.executions = 0                 # orders actually accepted
        self.exchange_info_fetches = 0
        self.post_script: list[dict] = []   # next POST /order outcomes
        self.request_script: list[tuple] = []  # (method, path, resp|exc)

    # -- scripting ---------------------------------------------------------

    def script_post(self, outcome, **kw):
        """Queue one outcome for the next order placement.

        Outcomes: filled, open, partial (fraction=), rejected,
        timeout_after_execute, timeout_before_execute,
        server_error_after_execute, rate_limited (retry_after=),
        banned.
        """
        self.post_script.append({"outcome": outcome, **kw})

    def script_request(self, method, path, response_or_exception):
        self.request_script.append((method, path, response_or_exception))

    def calls_to(self, method, path):
        return [c for c in self.calls if c[0] == method and c[1] == path]

    # -- transport -----------------------------------------------------------

    def request(self, method, path, params):
        self.calls.append((method, path, dict(params)))
        for i, (m, p, scripted) in enumerate(self.request_script):
            if (m, p) == (method, path):
                del self.request_script[i]
                if isinstance(scripted, Exception):
                    raise scripted
                return scripted
        if (method, path) == ("GET", self.paths.time):
            value = self._server_time
            return TransportResponse(200, {}, {
                "serverTime": value() if callable(value) else value})
        if (method, path) == ("GET", self.paths.exchange_info):
            self.exchange_info_fetches += 1
            return TransportResponse(200, {}, self.exchange_info_document)
        if (method, path) == ("POST", self.paths.order):
            return self._place(params)
        if (method, path) == ("GET", self.paths.order):
            record = self.orders.get(params.get("origClientOrderId"))
            if record is None or record["symbol"] != params.get("symbol"):
                return TransportResponse(404, {}, {"code": "ORDER_NOT_FOUND"})
            return TransportResponse(200, {}, dict(record))
        if (method, path) == ("DELETE", self.paths.order):
            return self._cancel(params)
        if (method, path) == ("GET", self.paths.open_orders):
            symbol = params.get("symbol")
            return TransportResponse(200, {}, [
                dict(r) for r in self.orders.values()
                if r["status"] in ("NEW", "PARTIALLY_FILLED")
                and (symbol is None or r["symbol"] == symbol)])
        if (method, path) == ("GET", self.paths.account):
            return TransportResponse(200, {}, {
                "positions": self._positions(), "balances": {}})
        return TransportResponse(404, {}, {"code": "UNKNOWN_PATH"})

    # -- order book ------------------------------------------------------------

    def _record(self, params, status, executed):
        price = Decimal(self.fill_prices.get(params["symbol"], "100"))
        executed = Decimal(executed)
        return {
            "symbol": params["symbol"],
            "side": params["side"],
            "clientOrderId": params["newClientOrderId"],
            "origQty": str(params["quantity"]),
            "executedQty": format(executed.normalize(), "f"),
            "cummulativeQuoteQty": format(
                (executed * price).normalize(), "f"),
            "status": status,
        }

    def _accept(self, params, status="FILLED", fraction="1"):
        quantity = Decimal(str(params["quantity"]))
        record = self._record(params, status,
                              quantity * Decimal(str(fraction)))
        self.orders[params["newClientOrderId"]] = record
        self.executions += 1
        return record

    def _place(self, params):
        if params.get("newClientOrderId") in self.orders:
            return TransportResponse(400, {}, {
                "code": "DUPLICATE_CLIENT_ORDER_ID",
                "msg": "duplicate client order id; not re-executed"})
        script = self.post_script.pop(0) if self.post_script else {}
        outcome = script.get("outcome", "filled")
        if outcome == "rate_limited":
            headers = {}
            if "retry_after" in script:
                headers["Retry-After"] = str(script["retry_after"])
            return TransportResponse(429, headers, {"code": "RATE_LIMIT"})
        if outcome == "banned":
            return TransportResponse(418, {}, {"code": "IP_BANNED"})
        if outcome == "rejected":
            return TransportResponse(400, {}, {
                "code": script.get("code", "ORDER_REJECTED")})
        if outcome == "timeout_before_execute":
            raise TransportTimeout("mock: timed out, nothing executed")
        if outcome == "timeout_after_execute":
            self._accept(params)
            raise TransportTimeout("mock: executed, reply never arrived")
        if outcome == "server_error_after_execute":
            self._accept(params)
            return TransportResponse(503, {}, {"code": "UNKNOWN"})
        if outcome == "open":
            return TransportResponse(
                200, {}, dict(self._accept(params, "NEW", "0")))
        if outcome == "partial":
            return TransportResponse(200, {}, dict(self._accept(
                params, "PARTIALLY_FILLED", script.get("fraction", "0.5"))))
        return TransportResponse(200, {}, dict(self._accept(params)))

    def _cancel(self, params):
        record = self.orders.get(params.get("origClientOrderId"))
        if record is None or record["symbol"] != params.get("symbol"):
            return TransportResponse(404, {}, {"code": "ORDER_NOT_FOUND"})
        if record["status"] in ("FILLED", "CANCELED", "REJECTED",
                                "EXPIRED"):
            return TransportResponse(400, {}, {"code": "ORDER_TERMINAL"})
        # Cancelling stops the REST of the order. What executed stays
        # executed — a cancel is not a close.
        record["status"] = "CANCELED"
        return TransportResponse(200, {}, dict(record))

    def _positions(self):
        net: dict[str, Decimal] = {}
        for record in self.orders.values():
            qty = Decimal(record["executedQty"])
            if record["side"] == "SELL":
                qty = -qty
            net[record["symbol"]] = net.get(record["symbol"],
                                             Decimal(0)) + qty
        return {s: format(q.normalize(), "f")
                for s, q in net.items() if q != 0}

    # -- test helpers (exchange-side events the client cannot cause) -------

    def fill_resting(self, client_order_id, fraction="1"):
        record = self.orders[client_order_id]
        quantity = Decimal(record["origQty"])
        executed = quantity * Decimal(str(fraction))
        status = "FILLED" if executed == quantity else "PARTIALLY_FILLED"
        self.orders[client_order_id] = self._record(
            {"symbol": record["symbol"], "side": record["side"],
             "newClientOrderId": client_order_id,
             "quantity": record["origQty"]}, status, executed)
