"""Fail-closed Binance Spot Testnet adapter (zero real-money risk).

Only permits ``https://testnet.binance.vision`` (hard-refusing production
mainnet hosts such as ``api.binance.com``) so real-exchange order signing,
rate limits, and latency can be validated with zero capital at risk.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

ALLOWED_TESTNET_HOST = "testnet.binance.vision"
TESTNET_BASE_URL = f"https://{ALLOWED_TESTNET_HOST}"


class MainnetRefusedError(ValueError):
    """Raised whenever a non-testnet Binance host is passed to this adapter."""


@dataclass(frozen=True)
class TestnetOrderPreview:
    symbol: str
    side: str
    order_type: str
    quantity: str
    endpoint: str
    signed_query: str
    headers: dict[str, str]


def assert_testnet_url(base_url: str) -> str:
    """Validate that ``base_url`` targets strictly Binance Spot Testnet."""
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme != "https" or parsed.hostname != ALLOWED_TESTNET_HOST:
        raise MainnetRefusedError(
            f"Refused non-testnet host '{base_url}'. Only https://{ALLOWED_TESTNET_HOST} is allowed."
        )
    return base_url.rstrip("/")


def sign_query(params: dict[str, str | int], api_secret: str) -> str:
    """Create canonical HMAC-SHA256 signed query string for Binance Spot API."""
    if not api_secret:
        raise ValueError("api_secret must be non-empty")
    query = urllib.parse.urlencode(params)
    sig = hmac.new(api_secret.encode("utf-8"), query.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{query}&signature={sig}"


class BinanceSpotTestnetClient:
    """Minimal standard-library client locked exclusively to Binance Spot Testnet."""

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        transport: Callable[[urllib.request.Request, float], bytes] | None = None,
    ) -> None:
        self.base_url = assert_testnet_url(base_url)
        if not api_key or not api_secret:
            raise ValueError("Both testnet api_key and api_secret are required")
        self._api_key = api_key
        self._api_secret = api_secret
        self._transport = transport or self._default_transport

    @staticmethod
    def _default_transport(req: urllib.request.Request, timeout: float) -> bytes:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310 - host pinned to https://testnet.binance.vision
            return resp.read()

    def build_test_order(
        self,
        symbol: str,
        side: str,
        quantity: str,
        *,
        order_type: str = "MARKET",
        timestamp_ms: int | None = None,
        dry_run: bool = True,
    ) -> TestnetOrderPreview:
        """Build a signed Spot Testnet order (defaults to /api/v3/order/test)."""
        side_up = side.upper()
        if side_up not in {"BUY", "SELL"}:
            raise ValueError(f"Unsupported side: {side}")
        ts = timestamp_ms if timestamp_ms is not None else int(time.time() * 1000)
        params: dict[str, str | int] = {
            "symbol": symbol.upper(),
            "side": side_up,
            "type": order_type.upper(),
            "quantity": quantity,
            "timestamp": ts,
        }
        signed = sign_query(params, self._api_secret)
        path = "/api/v3/order/test" if dry_run else "/api/v3/order"
        return TestnetOrderPreview(
            symbol=symbol.upper(),
            side=side_up,
            order_type=order_type.upper(),
            quantity=quantity,
            endpoint=f"{self.base_url}{path}",
            signed_query=signed,
            headers={"X-MBX-APIKEY": self._api_key},
        )

    def submit_test_order(
        self,
        symbol: str,
        side: str,
        quantity: str,
        *,
        timeout: float = 10.0,
        timestamp_ms: int | None = None,
    ) -> dict[str, Any]:
        """Submit a signed order to /api/v3/order/test on Binance Spot Testnet."""
        preview = self.build_test_order(
            symbol, side, quantity, timestamp_ms=timestamp_ms, dry_run=True
        )
        req = urllib.request.Request(
            f"{preview.endpoint}?{preview.signed_query}",
            headers=preview.headers,
            method="POST",
        )
        raw = self._transport(req, timeout)
        return json.loads(raw.decode("utf-8") or "{}")
