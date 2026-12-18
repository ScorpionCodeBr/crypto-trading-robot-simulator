"""Shared offline fixtures for the P2-preparation tests (2026-12-17).

Everything is synthetic and in memory: a fabricated passing P1 and
decision exist ONLY to exercise the mock transport. They are not
evidence, they do not start P2, and no network transport exists in
this repository for them to unlock.
"""
from datetime import date

from simulador.exchange_adapter import (ExpressDecision,
                                        GateAuthorization,
                                        GatedTestnetAdapter)
from simulador.kill_switch import KillSwitch
from simulador.mock_exchange import InMemoryExchangeTransport
from simulador.order_machine import OrderManager, PreTradeLimits
from simulador.portao import ResultadoPortao
from simulador.testnet import ALLOWED_TESTNET_HOSTS, GuardContext, OrderIntent

NOW = 1_700_000_000_000
# Allowlisted spot testnet host, derived from the guard's own table.
SPOT_URL = "https://" + next(h for h, env in ALLOWED_TESTNET_HOSTS.items()
                             if env == "spot_testnet")

LIMITS = PreTradeLimits(max_order_notional_usd=1_000.0,
                        max_total_exposure_usd=8_000.0,
                        max_mid_deviation_fraction=0.02)


def entry(symbol="BTCUSDT", base="BTC"):
    return {
        "symbol": symbol, "status": "TRADING", "baseAsset": base,
        "quoteAsset": "USDT",
        "orderTypes": ["LIMIT", "MARKET"], "isSpotTradingAllowed": True,
        "permissions": ["SPOT"],
        "filters": [
            {"filterType": "PRICE_FILTER", "minPrice": "0.01",
             "maxPrice": "1000000", "tickSize": "0.01"},
            {"filterType": "LOT_SIZE", "minQty": "0.00001",
             "maxQty": "9000", "stepSize": "0.00001"},
            {"filterType": "MARKET_LOT_SIZE", "minQty": "0.00001",
             "maxQty": "9000", "stepSize": "0.00001"},
            {"filterType": "NOTIONAL", "minNotional": "5",
             "maxNotional": "9000000"},
        ],
    }


def exchange_info():
    return {"symbols": [entry(), entry("ETHUSDT", "ETH")]}


def synthetic_authorization():
    """Mock-only. Real P1 has NOT passed (PORTAO.md)."""
    return GateAuthorization(
        p1=ResultadoPortao("P1", True, []),
        decision=ExpressDecision("testnet_p2", "2027-01-01",
                                 "SYNTHETIC test fixture, not a record"))


class Harness:
    def __init__(self, fill_prices=None, transport=None, **adapter_kw):
        self.now = [NOW]
        self.sleeps = []
        self.transport = transport if transport is not None else \
            InMemoryExchangeTransport(
                exchange_info(), server_time_ms=NOW,
                fill_prices=fill_prices or {"BTCUSDT": "100",
                                           "ETHUSDT": "100"})
        self.kill = KillSwitch(clock_ms=lambda: self.now[0])
        self.adapter = GatedTestnetAdapter(
            SPOT_URL, self.transport, synthetic_authorization(),
            kill_switch=self.kill, clock_ms=lambda: self.now[0],
            sleeper=self.sleeps.append,
            # Injected synthetic "today": the fixture decision is
            # dated 2027-01-01 and must not depend on the wall clock.
            today=date(2027, 1, 1), **adapter_kw)
        self.manager = OrderManager(
            self.adapter, LIMITS, max_adverse_slippage_fraction="0.01",
            clock_ms=lambda: self.now[0])

    def submit(self, intent=None, context=None, **kw):
        args = dict(decision_price_usd=100.0, mid_price_usd=100.0,
                    current_total_exposure_usd=0.0)
        args.update(kw)
        return self.manager.submit(intent or buy(),
                                   context or GuardContext(cash_usd=10_000.0),
                                   **args)


def buy(notional=400.0, reference="ciclo-1-controle-btc", **kw):
    return OrderIntent(side="buy", symbol="BTCUSDT",
                       notional_usd=notional, reference=reference, **kw)
