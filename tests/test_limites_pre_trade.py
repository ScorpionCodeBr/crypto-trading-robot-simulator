"""Paper pre-trade limits (R03, 2026-12-18): derived, never invented.

Regression fixture: the R02 shadow tape at base 64b3322 held 7 buys;
the guard refused 3 strategy-legal ones (US$ 800 LTC, US$ 800 TRX,
US$ 600 LTC, 2026-12-18T00:34Z) with per_coin_cap_exceeded, because
it judged every thesis by the config default 4%. Synthetic cash is
used here (the tape records the context kind, not the cash), so the
leg under test is the per-coin cap. Nothing here is market evidence.
"""
import inspect
import json

import pytest

from simulador.config import DEFAULT_CONFIG
from simulador.limites_pre_trade import (NUMEROS_DE_P2, checar_paper,
                                         limites_de_todos, limites_do_modelo,
                                         registro_do_veredito)
from simulador.order_machine import PreTradeLimits
from simulador.testnet import GuardContext, OrderIntent, validate_order_intent


def compra(usd, simbolo="BTCUSDT", ref="t1"):
    return OrderIntent(side="buy", symbol=simbolo, notional_usd=usd,
                       reference=ref)


def checar(modelo, intent, **kw):
    limites = kw.pop("limites", None) or limites_do_modelo(modelo)
    kw.setdefault("caixa_usd", 10_000.0)
    kw.setdefault("preco_decisao_usd", 100.0)
    kw.setdefault("preco_mid_usd", 100.0)
    return checar_paper(limites, intent, **kw)


# --- the tape defect, fixed at the root --------------------------------

@pytest.mark.parametrize("modelo,usd,simbolo", [
    ("controle_saida_regime_candidato", 800.0, "LTCUSDT"),
    ("controle_saida_regime_candidato", 800.0, "TRXUSDT"),
    ("cruzamento_medias", 600.0, "LTCUSDT"),
])
def test_shadow_tape_legal_buys_no_longer_refused(modelo, usd, simbolo):
    # The old default guard still refuses (backward compatible)...
    velho = validate_order_intent(compra(usd, simbolo),
                                  GuardContext(cash_usd=10_000.0))
    assert not velho.ok
    assert any(r.startswith("per_coin_cap_exceeded") for r in velho.reasons)
    # ...the model's own registered cap accepts its own slice.
    assert checar(modelo, compra(usd, simbolo)).ok


def test_cap_is_the_thesis_not_a_raised_global():
    # controle registers no slice: 4% stands, US$ 800 is still refused.
    veredito = checar("controle", compra(800.0))
    assert not veredito.ok
    assert "per_coin_cap_exceeded" in veredito.codes
    assert checar("momentum_top5", compra(1_200.0)).ok
    assert not checar("momentum_top5", compra(1_200.01)).ok
    # Dip ladder: one tranche is US$ 400 even though the coin cap is
    # US$ 1,600; the fourth tranche fits, a fifth does not.
    assert "pre_trade_order_too_large" in \
        checar("dca_queda", compra(401.0)).codes
    assert checar("dca_queda", compra(400.0),
                  posicao_existente_usd=1_200.0).ok
    assert not checar("dca_queda", compra(400.0),
                      posicao_existente_usd=1_600.0).ok


def test_current_value_caps_and_reserve_scale_with_the_wallet():
    vol = limites_do_modelo("volatilidade_alvo", valor_atual_usd=8_000.0)
    assert vol.teto_por_moeda_usd == 6_400.0     # 80% of current
    assert vol.reserva_minima_usd == 1_600.0     # 20% of current
    assert limites_do_modelo("paridade_risco",
                             valor_atual_usd=8_000.0).teto_por_moeda_usd \
        == 800.0                                  # 10% of current
    # Rulers keep the initial-capital floor their code checks.
    assert limites_do_modelo("buy_and_hold",
                             valor_atual_usd=8_000.0).reserva_minima_usd \
        == 2_000.0
    # A fallen wallet may still buy down to 20% of CURRENT value;
    # the old initial-capital floor refused this legal buy.
    limites = limites_do_modelo("controle", valor_atual_usd=8_000.0)
    assert checar("controle", compra(400.0), limites=limites,
                  caixa_usd=2_000.0).ok
    velho = validate_order_intent(compra(400.0),
                                  GuardContext(cash_usd=2_000.0))
    assert any(r.startswith("reserve_floor_breached") for r in velho.reasons)


# --- every R03 leg ------------------------------------------------------

def test_direction_total_daily_loss_and_fat_finger():
    # Long direction: envelope is 80% of the base.
    veredito = checar("controle", compra(400.0),
                      exposicao_long_usd=7_700.0, caixa_usd=2_300.0)
    assert "exposicao_long_excedida" in veredito.codes
    # Daily loss: portao-v1 10% of initial capital = US$ 1,000.
    assert limites_do_modelo("controle").perda_diaria_maxima_usd == 1_000.0
    assert "daily_loss_limit_reached" in \
        checar("controle", compra(400.0), perda_hoje_usd=1_000.0).codes
    # Fat finger: the faithful-execution 10% band, boundary included.
    assert checar("controle", compra(400.0), preco_mid_usd=100.0,
                  preco_decisao_usd=110.0).ok
    assert "pre_trade_mid_deviation" in \
        checar("controle", compra(400.0), preco_decisao_usd=110.01).codes
    # Unknown exposure fails closed, never reads as zero.
    assert not checar("controle", compra(400.0),
                      exposicao_long_usd=float("nan")).ok


def test_shorts_direction_thesis_permission_and_funding_gate():
    curto = OrderIntent(side="sell", symbol="BTCUSDT", notional_usd=800.0,
                        reference="s1", short=True)
    # Long-only thesis: refused for the thesis, not only the gate.
    assert "short_nao_permitido_pela_tese" in checar("controle", curto).codes
    # Short-permitting thesis: ceiling is 4 coins x 8% = US$ 3,200,
    # and the funding suspension still refuses every new short.
    limites = limites_do_modelo("take_profit")
    assert limites.exposicao_short_maxima_usd == 3_200.0
    assert limites.exposicao_long_maxima_usd == 11_200.0  # + proceeds
    veredito = checar("take_profit", curto, exposicao_short_usd=2_500.0)
    assert "exposicao_short_excedida" in veredito.codes
    assert "shorts_suspended_funding_unverified" in veredito.codes
    assert DEFAULT_CONFIG.funding_verificado is False


def test_close_is_never_trapped_by_caps():
    fechar = OrderIntent(side="sell", symbol="BTCUSDT",
                         notional_usd=5_000.0, reference="c1",
                         reduce_only=True)
    veredito = checar("controle", fechar, posicao_existente_usd=5_000.0,
                      exposicao_long_usd=9_000.0, perda_hoje_usd=5_000.0,
                      preco_decisao_usd=200.0)
    assert veredito.ok and veredito.warnings


def test_refusal_record_is_serialisable_with_sources():
    limites = limites_do_modelo("controle")
    intent = compra(800.0)
    registro = registro_do_veredito(
        limites, intent,
        checar_paper(limites, intent, caixa_usd=10_000.0,
                     preco_decisao_usd=100.0, preco_mid_usd=100.0))
    json.dumps(registro)
    assert registro["ok"] is False and registro["motivos"]
    assert registro["limites"]["fontes"]


# --- derivation discipline ---------------------------------------------

def test_every_registered_model_derives_with_sources():
    todos = limites_de_todos()
    assert len(todos) == 24       # 20 live + 4 non-live candidates (one isolated experiment)
    for limites in todos.values():
        assert limites.teto_por_moeda_usd > 0
        assert limites.ordem_maxima_usd > 0
        assert limites.fontes and limites.versao
        limites.pre_trade_limits()
    assert todos["dca"].ordem_maxima_usd == 40.0
    assert todos["caixa_inteligente"].teto_por_moeda_usd == 375.0
    assert todos["volatilidade_alvo"].teto_por_moeda_usd == 8_000.0


def test_unknown_model_or_sizing_fails_closed():
    with pytest.raises(ValueError):
        limites_do_modelo("nao_existe")
    with pytest.raises(ValueError):
        limites_do_modelo("nova", {"versao": "nova-v1"})
    with pytest.raises(ValueError):
        limites_do_modelo("controle", valor_atual_usd=0.0)
    # A bad explicit cap in the guard refuses, never falls back.
    veredito = validate_order_intent(
        compra(100.0), GuardContext(cash_usd=10_000.0,
                                    per_coin_cap_usd=-1.0))
    assert not veredito.ok


def test_no_fake_p2_defaults():
    # PreTradeLimits still requires its numbers; the unregistered
    # real-robot numbers are named, not defaulted.
    for parametro in inspect.signature(PreTradeLimits).parameters.values():
        assert parametro.default is inspect.Parameter.empty
    texto = " ".join(NUMEROS_DE_P2)
    for assunto in ("slippage", "turnover", "daily-loss", "16%"):
        assert assunto in texto
