"""Offline demo of the gated testnet preparation — no network, no key.

Run:  python examples/testnet_offline_demo.py

First the demo shows the real state: the adapter refuses to exist
without P1 passed + an express recorded decision (PORTAO.md; P1 has
not passed). Then, clearly labelled, it rehearses the order machine
against the in-memory mock with SYNTHETIC authorization and prices.
Nothing here is testnet evidence and nothing can reach an exchange:
no network transport ships in this repository.
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from simulador.exchange_adapter import (ExpressDecision,  # noqa: E402
                                        GateAuthorization, GateClosedError,
                                        GatedTestnetAdapter)
from simulador.kill_switch import KillSwitch  # noqa: E402
from simulador.mock_exchange import InMemoryExchangeTransport  # noqa: E402
from simulador.order_machine import (OrderManager, PreTradeLimits,  # noqa: E402
                                     reduce_only_intent_for)
from simulador.portao import ResultadoPortao  # noqa: E402
from simulador.testnet import (ALLOWED_TESTNET_HOSTS, GuardContext,  # noqa: E402
                               OrderIntent)

NOW = 1_700_000_000_000
URL = "https://" + next(h for h, e in ALLOWED_TESTNET_HOSTS.items()
                        if e == "spot_testnet")
def _entry(symbol, base):
    return {
    "symbol": symbol, "status": "TRADING", "baseAsset": base,
    "quoteAsset": "USDT", "orderTypes": ["LIMIT", "MARKET"],
    "isSpotTradingAllowed": True, "permissions": ["SPOT"],
    "filters": [
        {"filterType": "PRICE_FILTER", "minPrice": "0.01",
         "maxPrice": "1000000", "tickSize": "0.01"},
        {"filterType": "LOT_SIZE", "minQty": "0.00001",
         "maxQty": "9000", "stepSize": "0.00001"},
        {"filterType": "MARKET_LOT_SIZE", "minQty": "0.00001",
         "maxQty": "9000", "stepSize": "0.00001"},
        {"filterType": "NOTIONAL", "minNotional": "5",
         "maxNotional": "9000000"}]}


INFO = {"symbols": [_entry("BTCUSDT", "BTC"), _entry("ETHUSDT", "ETH")]}


def main():
    mock = InMemoryExchangeTransport(INFO, server_time_ms=NOW,
                                     fill_prices={"BTCUSDT": "100", "ETHUSDT": "100"})
    print("1) REAL STATE — the gate is closed:")
    try:
        GatedTestnetAdapter(URL, mock, authorization=None)
    except GateClosedError as exc:
        print(f"   refused: {exc}")

    print("\n2) SYNTHETIC MOCK REHEARSAL (fabricated authorization and "
          "prices,\n   in-memory exchange; not evidence of anything):")
    kill = KillSwitch(clock_ms=lambda: NOW)
    adapter = GatedTestnetAdapter(
        URL, mock,
        GateAuthorization(
            p1=ResultadoPortao("P1", True, []),
            decision=ExpressDecision("testnet_p2", "2027-01-01",
                                     "SYNTHETIC demo fixture")),
        kill_switch=kill, clock_ms=lambda: NOW, sleeper=lambda s: None,
        today=date(2027, 1, 1))  # synthetic injected "today"
    manager = OrderManager(
        adapter, PreTradeLimits(1_000.0, 8_000.0, 0.02),
        max_adverse_slippage_fraction="0.01", clock_ms=lambda: NOW)
    ctx = GuardContext(cash_usd=10_000.0)

    def submit(intent, context=ctx, **kw):
        args = dict(decision_price_usd=100.0, mid_price_usd=100.0,
                    current_total_exposure_usd=0.0)
        args.update(kw)
        return manager.submit(intent, context, **args)

    def buy(reference, notional=400.0):
        return OrderIntent("buy", "BTCUSDT", notional, reference)

    record = submit(buy("demo-1"))
    print(f"   filled:        {record.state.value}, executed "
          f"{record.executed_qty} (US$ 400 at synthetic US$ 100)")

    mock.script_post("timeout_after_execute")
    record2 = submit(OrderIntent("buy", "ETHUSDT", 200.0, "demo-2"),
                     GuardContext(cash_usd=9_600.0),
                     current_total_exposure_usd=400.0)
    print(f"   timeout:       executed but reply lost -> queried the "
          f"client id -> {record2.state.value}; exchange executions "
          f"= {mock.executions} (never doubled)")

    refused = submit(buy("demo-3"), mid_price_usd=80.0)
    print(f"   pre-trade:     {refused.state.value} "
          f"({refused.reasons[-1].split(':')[0]})")

    kill.engage("demo emergency stop")
    blocked = submit(buy("demo-4"))
    closing = submit(reduce_only_intent_for(record, "demo-close", 100.0),
                     GuardContext(cash_usd=9_400.0,
                                  existing_position_usd=400.0,
                                  existing_position_quantity="4"))
    print(f"   kill switch:   opening {blocked.state.value}, but the "
          f"reduce-only close still {closing.state.value} "
          "(a switch never traps a position)")
    print(f"   reconciliation local x mock: "
          f"{manager.reconcile_with_exchange()}")
    print("\nNo network was touched, no key exists, P2 has not started.")


if __name__ == "__main__":
    main()
