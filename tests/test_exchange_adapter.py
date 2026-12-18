"""Gated adapter + kill switch tests (P2 preparation, offline).

The passing P1/decision in the fixtures are synthetic mock material.
Real P1 has not passed; these tests prove the code refuses without
them and behaves against an in-memory mock with them. No network.
"""
from datetime import date
from pathlib import Path

import pytest

from _offline_exchange import NOW, SPOT_URL, Harness, buy, exchange_info, \
    synthetic_authorization
from simulador.exchange_adapter import (AmbiguousExecution, ClockSkewError,
                                        ExchangeError, ExpressDecision,
                                        GateAuthorization, GateClosedError,
                                        GatedTestnetAdapter, RateLimitBan,
                                        TransportResponse, authorize_testnet)
from simulador.kill_switch import KillSwitch
from simulador.mock_exchange import InMemoryExchangeTransport
from simulador.order_machine import OrderState
from simulador.portao import ResultadoPortao

DECISION = ExpressDecision("testnet_p2", "2027-01-01", "synthetic")
P1_OK = ResultadoPortao("P1", True, [])


def transport():
    return InMemoryExchangeTransport(exchange_info(), server_time_ms=NOW)


# --- the gate refuses ---------------------------------------------------------

@pytest.mark.parametrize("authorization,code", [
    (None, "gate_authorization_absent"),
    (GateAuthorization(), "gate_p1_absent"),
    (GateAuthorization(p1=ResultadoPortao("P1", False, ["x"]),
                       decision=DECISION), "gate_p1_not_passed"),
    # Approved flag with blockers still listed: incoherent, refused.
    (GateAuthorization(p1=ResultadoPortao("P1", True, ["x"]),
                       decision=DECISION), "gate_p1_not_passed"),
    (GateAuthorization(p1=ResultadoPortao("P0", True, []),
                       decision=DECISION), "gate_p1_absent"),
    (GateAuthorization(p1=P1_OK), "gate_decision_absent"),
    (GateAuthorization(p1=P1_OK, decision=ExpressDecision(
        "real_money", "2027-01-01", "x")), "gate_decision_scope"),
    (GateAuthorization(p1=P1_OK, decision=ExpressDecision(
        "testnet_p2", "someday", "x")), "gate_decision_undated"),
    (GateAuthorization(p1=P1_OK, decision=ExpressDecision(
        "testnet_p2", "2027-01-01", "  ")), "gate_decision_unrecorded"),
])
def test_adapter_refuses_to_exist_without_p1_and_express_decision(
        authorization, code):
    assert code in authorize_testnet(authorization).codes
    with pytest.raises(GateClosedError, match=code):
        GatedTestnetAdapter(SPOT_URL, transport(), authorization)


def test_non_allowlisted_endpoint_and_missing_transport_refused():
    with pytest.raises(ValueError, match="endpoint_not_allowlisted"):
        GatedTestnetAdapter("https://exchange.example.com", transport(),
                            synthetic_authorization(),
                            today=date(2027, 1, 1))
    with pytest.raises(ValueError, match="transport_absent"):
        GatedTestnetAdapter(SPOT_URL, None, synthetic_authorization(),
                            today=date(2027, 1, 1))


def test_no_network_code_ships_in_the_p2_preparation():
    src = Path(__file__).resolve().parents[1] / "src" / "simulador"
    for name in ("exchange_adapter.py", "order_machine.py",
                 "mock_exchange.py", "credential_guard.py",
                 "kill_switch.py"):
        text = (src / name).read_text(encoding="utf-8")
        for banned in ("import requests", "import socket",
                       "urllib.request", "http.client", "import httpx",
                       "websocket"):
            assert banned not in text, (name, banned)


# --- clock, filters cache --------------------------------------------------------

def test_clock_skew_refuses_the_order_and_never_widens_the_window():
    h = Harness()
    h.now[0] = NOW + 1_000          # 1s ahead: documented hard edge
    record = h.submit()
    assert record.state == OrderState.REFUSED_BEFORE_SEND
    assert any("timing_timestamp_ahead" in r for r in record.reasons)
    assert h.transport.executions == 0

    h = Harness()
    h.now[0] = NOW - 5_001          # older than recvWindow
    with pytest.raises(ClockSkewError, match="timing_timestamp_stale"):
        h.adapter.check_clock()
    wide = Harness(recv_window_ms=60_000)
    with pytest.raises(ClockSkewError,
                       match="timing_recv_window_invalid"):
        wide.adapter.check_clock()


def test_exchange_info_cached_with_ttl_then_refetched():
    h = Harness()
    h.adapter.exchange_info()
    h.adapter.exchange_info()
    assert h.transport.exchange_info_fetches == 1
    h.now[0] += 900_001             # filters rot; TTL forces a re-read
    h.adapter.exchange_info()
    assert h.transport.exchange_info_fetches == 2
    h.adapter.exchange_info(force=True)
    assert h.transport.exchange_info_fetches == 3


# --- rate limits and bans ------------------------------------------------------------

def test_429_respects_retry_after_then_succeeds_with_same_id():
    h = Harness()
    h.transport.script_post("rate_limited", retry_after=7)
    record = h.submit()
    assert record.state == OrderState.FILLED
    assert h.sleeps == [7.0]
    posts = h.transport.calls_to("POST", "/order")
    assert len(posts) == 2
    assert posts[0][2]["newClientOrderId"] == posts[1][2]["newClientOrderId"]
    assert h.transport.executions == 1


def test_429_without_header_backs_off_exponentially_and_is_bounded():
    h = Harness()
    h.transport.script_post("rate_limited")
    h.transport.script_post("rate_limited")
    assert h.submit().state == OrderState.FILLED
    assert h.sleeps == [1.0, 2.0]

    h = Harness()
    for _ in range(4):
        h.transport.script_post("rate_limited", retry_after=1)
    record = h.submit()
    assert record.state == OrderState.REFUSED_BEFORE_SEND
    assert any("rate_limit_exhausted" in r for r in record.reasons)
    assert h.transport.executions == 0


def test_418_ban_is_a_hard_stop_never_routed_around():
    h = Harness()
    h.transport.script_post("banned")
    record = h.submit()
    assert record.state == OrderState.UNKNOWN   # not assumed either way
    assert h.kill.is_active()                   # switch engaged
    with pytest.raises(RateLimitBan, match="rate_limit_ban_halt"):
        h.adapter.server_time_ms()              # even reads stop
    with pytest.raises(ValueError, match="ban_halt_note_required"):
        h.adapter.clear_ban_halt("")
    h.adapter.clear_ban_halt("ban expired; cause was a retry storm, fixed")
    assert h.kill.is_active()       # clearing the halt re-arms nothing
    assert h.manager.resolve_unknown(
        record.client_order_id).state == OrderState.UNKNOWN
    h.kill.release("reconciled: order absent, no position")
    resolved = h.manager.resolve_unknown(record.client_order_id,
                                         resend_if_absent=True)
    assert resolved.state == OrderState.FILLED
    assert h.transport.executions == 1


def test_5xx_read_retries_but_5xx_write_is_ambiguous():
    h = Harness()
    h.transport.script_request("GET", "/time",
                               TransportResponse(503, {}, {}))
    assert h.adapter.server_time_ms() == NOW
    payload = {"symbol": "BTCUSDT", "side": "BUY", "type": "MARKET",
               "quantity": "1", "newClientOrderId": "simtn-x",
               "reduceOnly": False}
    h.transport.script_post("server_error_after_execute")
    with pytest.raises(AmbiguousExecution,
                       match="execution_unknown_5xx"):
        h.adapter.place_order(payload)
    assert h.transport.executions == 1     # it DID execute; unknown != no


def test_unshaped_payload_refused_at_the_adapter():
    h = Harness()
    with pytest.raises(ValueError, match="payload_unshaped"):
        h.adapter.place_order({"symbol": "BTCUSDT", "quantity": "1"})


# --- kill switch ------------------------------------------------------------------------

def test_kill_switch_requires_reasons_and_keeps_the_first_one():
    kill = KillSwitch(clock_ms=lambda: NOW)
    with pytest.raises(ValueError, match="kill_switch_reason_required"):
        kill.engage("")
    kill.engage("balance divergence")
    assert kill.engage("later noise").reason == "balance divergence"
    with pytest.raises(ValueError, match="kill_switch_reason_required"):
        kill.release(None)
    assert not kill.release("understood and reconciled").active
    assert [e["action"] for e in kill.history] == ["engage", "release"]


def test_kill_switch_file_survives_restart_and_corruption_fails_closed(tmp_path):
    path = tmp_path / "KILL"
    KillSwitch(path, clock_ms=lambda: NOW).engage("operator stop")
    restarted = KillSwitch(path)            # a restart never re-arms
    assert restarted.is_active()
    assert restarted.status().reason == "operator stop"
    restarted.release("reconciled")
    assert not KillSwitch(path).is_active()
    path.write_text("not json", encoding="utf-8")   # e.g. a human touch
    assert KillSwitch(path).is_active()
    assert KillSwitch(path).status().source == "file_unreadable"
