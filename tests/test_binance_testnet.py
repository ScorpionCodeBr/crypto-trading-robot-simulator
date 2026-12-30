"""Unit tests for the fail-closed Binance Spot Testnet adapter."""

from __future__ import annotations

import hashlib
import hmac
import pytest

from simulador.binance_testnet import (
    ALLOWED_TESTNET_HOST,
    BinanceSpotTestnetClient,
    MainnetRefusedError,
    assert_testnet_url,
    sign_query,
)


def test_refuses_mainnet_and_non_https_hosts() -> None:
    assert assert_testnet_url(f"https://{ALLOWED_TESTNET_HOST}/") == f"https://{ALLOWED_TESTNET_HOST}"
    for bad in (
        "https://api.binance.com",
        "https://api1.binance.com",
        "http://testnet.binance.vision",
        "https://evil.example.com",
    ):
        with pytest.raises(MainnetRefusedError):
            assert_testnet_url(bad)
        with pytest.raises(MainnetRefusedError):
            BinanceSpotTestnetClient("k", "s", base_url=bad)


def test_hmac_sha256_signature_matches_binance_spec() -> None:
    params = {"symbol": "BTCUSDT", "side": "BUY", "type": "MARKET", "quantity": "0.001", "timestamp": 1700000000000}
    secret = "test_secret_key"
    signed = sign_query(params, secret)
    base_query, sig_part = signed.rsplit("&signature=", 1)
    expected = hmac.new(secret.encode(), base_query.encode(), hashlib.sha256).hexdigest()
    assert sig_part == expected


def test_submit_test_order_uses_testnet_order_test_endpoint() -> None:
    captured = {}

    def fake_transport(req, timeout):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["apikey"] = req.get_header("X-mbx-apikey")
        captured["timeout"] = timeout
        return b"{}"

    client = BinanceSpotTestnetClient("demo_key", "demo_secret", transport=fake_transport)
    resp = client.submit_test_order("btcusdt", "buy", "0.001", timestamp_ms=1700000000000)
    assert resp == {}
    assert captured["method"] == "POST"
    assert captured["apikey"] == "demo_key"
    assert captured["url"].startswith("https://testnet.binance.vision/api/v3/order/test?")
    assert "symbol=BTCUSDT" in captured["url"]
    assert "&signature=" in captured["url"]
