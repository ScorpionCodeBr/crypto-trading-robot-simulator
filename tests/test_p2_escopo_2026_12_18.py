"""DATED_QUEUE item 4: P2 evidence scoping, registered offline rules.

All synthetic and offline (mock transport, fabricated records): P2 has
not started, no account/key/network exists, fictitious money only.
Every case here failed on the 0.7.8 base: pre-gap executions, kill
switch and daily losses counted toward a restarted run, one daily
loss row covered 14 days, a legitimate 120 s Retry-After stopped the
adapter, a future-dated decision authorised it, a benign read flag
was an unknown power, and a close sized by notional left dust the
moment the price moved.
"""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from _offline_exchange import SPOT_URL, Harness
from simulador.credential_guard import validate_key_permissions
from simulador.evidencia_p2 import coletar_evidencia_p2
from simulador.exchange_adapter import (ExpressDecision,
                                        GateAuthorization,
                                        authorize_testnet)
from simulador.order_machine import OrderState, reduce_only_intent_for
from simulador.portao import ResultadoPortao
from simulador.testnet import (GuardContext, OrderIntent,
                               build_unsigned_quantity_payload,
                               validate_order_intent)

T0 = datetime(2027, 2, 1, tzinfo=timezone.utc)
EP = "https://testnet.binance.vision"


def _r(tipo, dia=0, **kw):
    return {"quando": (T0 + timedelta(days=dia)).isoformat(),
            "ambiente": "testnet", "endpoint": EP, "tipo": tipo, **kw}


def _gravar(tmp_path, registros):
    p = tmp_path / "registro.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in registros))
    return coletar_evidencia_p2(p, p1_aprovado=True)


def _corrida(inicio=10, dias=14, perdas=True):
    """Cycles for `dias` whole 24h periods plus end-stamped losses."""
    rows = [_r("ciclo", inicio + d) for d in range(dias + 1)]
    if perdas:
        rows += [_r("perda_diaria", inicio + d + 1, perda_pct=-2.0)
                 for d in range(dias)]
    return rows


# --- evidence belongs to the latest unbroken run, and only to it -------------

def test_pre_gap_evidence_does_not_pass_the_restarted_run(tmp_path):
    rows = ([_r("ciclo", d) for d in range(3)]
            + [_r("execucao", 1, resultado="ok", diverge_do_simulador=False),
               _r("kill_switch_teste", 1, ok=True),
               _r("perda_diaria", 1, perda_pct=-1.0)]
            + _corrida())          # >48h gap, then 14 clean days, no more
    r = _gravar(tmp_path, rows)
    assert r["evidencias"]["dias_testnet"] == 14
    assert r["evidencias"]["replica_simulador"] is None   # was True
    assert r["evidencias"]["kill_switch_testado"] is False  # was True
    assert r["avaliacao"]["aprovado"] is False
    assert r["registros_fora_da_corrida_excluidos"] >= 3


def test_pre_gap_failures_do_not_block_a_clean_restarted_run(tmp_path):
    rows = ([_r("ciclo", d) for d in range(3)]
            + [_r("execucao", 1, resultado="falha",
                  causa_identificada_e_corrigida=False,
                  diverge_do_simulador=True),
               _r("perda_diaria", 1, perda_pct=-50.0)]
            + _corrida()
            + [_r("execucao", 11, resultado="ok", diverge_do_simulador=False),
               _r("kill_switch_teste", 12, ok=True)])
    r = _gravar(tmp_path, rows)
    assert r["evidencias"]["falhas_execucao_nao_explicadas"] == 0
    assert r["evidencias"]["perda_diaria_excedida"] is False
    assert r["avaliacao"]["aprovado"] is True


def test_evidence_after_the_last_cycle_or_without_cycles_never_counts(tmp_path):
    rows = _corrida(inicio=0) + [
        _r("execucao", 100, resultado="ok", diverge_do_simulador=False),
        _r("kill_switch_teste", 100, ok=True)]
    r = _gravar(tmp_path, rows)
    assert r["evidencias"]["replica_simulador"] is None
    assert r["evidencias"]["kill_switch_testado"] is False
    r = _gravar(tmp_path, [
        _r("execucao", 0, resultado="ok", diverge_do_simulador=False),
        _r("kill_switch_teste", 0, ok=True),
        _r("perda_diaria", 0, perda_pct=-1.0)])
    assert r["evidencias"]["replica_simulador"] is None
    assert r["evidencias"]["kill_switch_testado"] is False
    assert r["evidencias"]["perda_diaria_excedida"] is None


def test_one_daily_loss_row_never_covers_fourteen_days(tmp_path):
    base = _corrida(inicio=0, perdas=False)
    extra = [_r("execucao", 1, resultado="ok", diverge_do_simulador=False),
             _r("kill_switch_teste", 1, ok=True)]
    r = _gravar(tmp_path, base + extra
                + [_r("perda_diaria", 1, perda_pct=-2.0)])
    assert r["evidencias"]["perda_diaria_excedida"] is None  # was False
    assert r["periodos_com_perda_diaria"] == 1
    assert r["avaliacao"]["aprovado"] is False
    # Thirteen of fourteen periods is still missing evidence; many
    # rows in one period do not cover another.
    treze = [_r("perda_diaria", d + 1, perda_pct=-2.0) for d in range(13)]
    treze += [_r("perda_diaria", 1, perda_pct=-1.0)] * 5
    r = _gravar(tmp_path, base + extra + treze)
    assert r["periodos_com_perda_diaria"] == 13
    assert r["evidencias"]["perda_diaria_excedida"] is None
    # Full end-stamped coverage passes; an exceeded day is True even
    # when coverage is incomplete (a breach is never hidden).
    r = _gravar(tmp_path, _corrida(inicio=0) + extra)
    assert r["periodos_com_perda_diaria"] == 14
    assert r["avaliacao"]["aprovado"] is True
    r = _gravar(tmp_path, base + extra
                + [_r("perda_diaria", 3, perda_pct=-10.01)])
    assert r["evidencias"]["perda_diaria_excedida"] is True


def test_non_allowlisted_endpoint_is_never_scoped_away(tmp_path):
    rows = _corrida() + [
        {"quando": T0.isoformat(), "ambiente": "testnet",
         "endpoint": "https://api.binance.com", "tipo": "ciclo"},
        _r("execucao", 11, resultado="ok", diverge_do_simulador=False),
        _r("kill_switch_teste", 11, ok=True)]
    r = _gravar(tmp_path, rows)
    assert r["evidencias"]["falhas_execucao_nao_explicadas"] == 1
    assert r["avaliacao"]["aprovado"] is False


# --- Retry-After: a registered bound, not the backoff default ----------------

def test_legitimate_retry_after_beyond_backoff_is_slept_exactly():
    from simulador.exchange_adapter import RETRY_AFTER_MAX_SECONDS
    assert RETRY_AFTER_MAX_SECONDS == 300.0
    h = Harness()                       # sleeper is a list: nothing waits
    h.transport.script_post("rate_limited", retry_after=120)
    assert h.submit().state == OrderState.FILLED   # was refused at >60 s
    assert h.sleeps == [120.0]
    assert h.transport.executions == 1


@pytest.mark.parametrize("retry_after", ["301", "nan", "inf", "-5"])
def test_retry_after_beyond_the_registered_bound_stops_and_alerts(retry_after):
    h = Harness()
    h.transport.script_post("rate_limited", retry_after=retry_after)
    record = h.submit()
    assert h.sleeps == []               # never slept out, never early
    assert record.state == OrderState.REFUSED_BEFORE_SEND
    assert h.transport.executions == 0


# --- injected "today" for the dated decision ---------------------------------

def test_future_dated_decision_authorises_nothing():
    auth = GateAuthorization(
        p1=ResultadoPortao("P1", True, []),
        decision=ExpressDecision("testnet_p2", "2027-01-01", "synthetic"))
    verdict = authorize_testnet(auth, today=date(2026, 12, 18))
    assert not verdict.ok and "gate_decision_future" in verdict.codes
    assert authorize_testnet(auth, today=date(2027, 1, 1)).ok
    assert authorize_testnet(auth, today=date(2027, 6, 1)).ok
    for bad in ("2027-01-01", 20270101, True):
        v = authorize_testnet(auth, today=bad)
        assert not v.ok and "gate_today_invalid" in v.codes


# --- permission fields: registered lists, unknown still refused -------------

def test_permission_field_lists_are_registered_and_disjoint():
    from simulador.credential_guard import (PERMISSION_BENIGN_IF_REPORTED,
                                            PERMISSION_DANGEROUS_IF_TRUE,
                                            PERMISSION_REQUIRED)
    lists = [set(PERMISSION_REQUIRED), set(PERMISSION_DANGEROUS_IF_TRUE),
             set(PERMISSION_BENIGN_IF_REPORTED)]
    assert not (lists[0] & lists[1] or lists[0] & lists[2]
                or lists[1] & lists[2])
    good = {"withdrawals_enabled": False, "ip_allowlist_enabled": True,
            "trading_enabled": True}
    # A reported read flag grants no power beyond reconciliation.
    assert validate_key_permissions({**good, "read_enabled": True}).ok
    assert not validate_key_permissions({**good, "read_enabled": "yes"}).ok
    assert not validate_key_permissions({**good, "read_enabled": False}).ok
    # Powers named in the registered list refuse by their own name.
    for field in ("options_enabled", "margin_trading_enabled",
                  "subaccount_management_enabled",
                  "api_key_management_enabled"):
        v = validate_key_permissions({**good, field: True})
        assert f"permission_{field}_refused" in v.codes, field
        assert validate_key_permissions({**good, field: False}).ok
    # Anything outside every list is still an unknown power.
    v = validate_key_permissions({**good, "can_withdraw_v2": False})
    assert not v.ok and "permission_unknown_fields" in v.codes


# --- quantity-shaped reduce-only closes ---------------------------------------

def _close(quantity="4", notional=400.0, **kw):
    return OrderIntent(side="sell", symbol="BTCUSDT", notional_usd=notional,
                       reference="fecha-qtd", reduce_only=True,
                       quantity=quantity, **kw)


def _ctx(quantity="4", usd=400.0):
    return GuardContext(cash_usd=9_600.0, existing_position_usd=usd,
                        existing_position_quantity=quantity)


def test_close_by_quantity_leaves_no_dust_when_the_price_moves():
    # Executed 4 at 100; at 110 the notional path floored 400/110 to
    # 3.63636 and stranded 0.36364. The quantity is the order now.
    payload = build_unsigned_quantity_payload(
        _close(), _ctx(), SPOT_URL, "110", "0.00001",
        min_qty="0.00001", min_notional_usd="5")
    assert payload["quantity"] == "4"
    assert payload["effectiveNotionalUsd"] == "440"
    assert payload["dustQuantity"] == "0"


def test_sub_step_dust_is_named_never_rounded_up():
    payload = build_unsigned_quantity_payload(
        _close("4.000009"), _ctx("4.000009"), SPOT_URL, "100", "0.00001",
        min_qty="0.00001", min_notional_usd="5")
    assert payload["quantity"] == "4"
    assert payload["dustQuantity"] == "0.000009"   # < one step, declared
    with pytest.raises(ValueError, match="quantity_below"):
        build_unsigned_quantity_payload(
            _close("0.000009", notional=0.001), _ctx("0.000009", usd=1.0),
            SPOT_URL, "100", "0.00001", min_qty="0.00001")


def test_quantity_close_is_bounded_by_the_position_quantity():
    assert validate_order_intent(_close(), _ctx()).ok
    over = validate_order_intent(_close("4.00001"), _ctx())
    assert not over.ok
    assert "reduce_only_quantity_exceeds_position" in over.codes
    # No position quantity in context: a quantity is unbounded, refused.
    sem = validate_order_intent(
        _close(), GuardContext(cash_usd=9_600.0, existing_position_usd=400.0))
    assert not sem.ok and "position_quantity_unreported" in sem.codes
    # Openings stay notional-shaped (caps/reserve are dollar rules).
    opening = OrderIntent(side="buy", symbol="BTCUSDT", notional_usd=100.0,
                          reference="abre-qtd", quantity="1")
    v = validate_order_intent(opening, GuardContext(cash_usd=10_000.0))
    assert not v.ok and "quantity_only_for_reduce_only" in v.codes
    for bad in ("0", "-1", "NaN", "1E+999999", 4.0, True, ""):
        assert not validate_order_intent(_close(bad), _ctx()).ok, bad
    # Notional-only closes keep the old shape byte for byte.
    old = OrderIntent(side="sell", symbol="BTCUSDT", notional_usd=400.0,
                      reference="fecha-velho", reduce_only=True)
    assert validate_order_intent(
        old, GuardContext(cash_usd=9_600.0, existing_position_usd=400.0)).ok


def test_operator_close_carries_the_executed_quantity_end_to_end(tmp_path):
    h = Harness()
    opened = h.submit()
    closing = reduce_only_intent_for(opened, "fecha-executado", 100.0)
    assert closing.quantity == "4"          # was notional only
    h.kill.engage("incident")               # a close is never trapped
    closed = h.submit(closing, _ctx())
    assert closed.state == OrderState.FILLED
    assert closed.payload["quantity"] == "4"
    assert h.manager.local_positions() == {}
    # The quantity survives a restart snapshot (id derives from it).
    path = tmp_path / "ordens.json"
    h.manager.save(path)
    other = Harness(transport=h.transport)
    other.manager.load(path)
    loaded = other.manager.records[closed.client_order_id]
    assert loaded.intent.quantity == "4"


def test_projection_quantity_is_opt_in_live_shadow_unchanged():
    from simulador.intencao import IntencaoOrdem
    from simulador.intencoes_sombra import para_testnet
    intencao = IntencaoOrdem(
        id_cliente="c1-controle-bitcoin", moeda="bitcoin", lado="vender",
        valor_usd=400.0, preco_referencia=100.0, reduzir_apenas=True,
        quantidade_alvo=4.0)
    assert para_testnet(intencao).quantity is None     # live shadow shape
    assert para_testnet(intencao, por_quantidade=True).quantity == "4"


def test_adversarial_edges(tmp_path):
    # Exactly 48h is not a restart (registered rule: over 48h); a
    # breach in the partial last period, or stamped at the first
    # cycle, is still a breach; Retry-After 0 never retries at once.
    rows = [_r("ciclo", 0), _r("ciclo", 2)] + _corrida(inicio=3, dias=12)
    r = _gravar(tmp_path, rows + [_r("perda_diaria", 15, perda_pct=-99.0)])
    assert r["corrida_inicio"] == T0.isoformat()
    assert r["evidencias"]["perda_diaria_excedida"] is True
    h = Harness()
    h.transport.script_post("rate_limited", retry_after=0)
    assert h.submit().state == OrderState.FILLED and h.sleeps == [1.0]
    # A short close is quantity-shaped too, and a float position
    # quantity is not an exact decimal.
    curto = OrderIntent(side="buy", symbol="BTCUSDT", notional_usd=400.0,
                        reference="fecha-curto", reduce_only=True,
                        short=True, quantity="4")
    assert validate_order_intent(curto, _ctx()).ok
    assert not validate_order_intent(curto, _ctx(quantity=4.0)).ok
