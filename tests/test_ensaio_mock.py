"""R19 end-to-end mock rehearsal, adversarial, from a real decision.

The plan is not hand-written: ``controle`` on the recorded 20-coin
snapshot (day 32, fresh wallet) emits seven real US$ 400 buys through
``intencao_primeiro.emitir_plano``. The mock then does what venues do:
one clean fill, a timeout after executing, a timeout before executing
(UNKNOWN, never assumed failed), a rejection, a partial fill, and the
kill switch engaged mid-cycle -- the last opening refused, the
reduce-only close of what executed still allowed. Reconciliation and
the real panel code close the chain.

Declared limits: the gated adapter is reached only through the tests'
labelled synthetic fixture over the in-memory mock (no network
transport exists; P1 has NOT passed); exchangeInfo filters and the
pre-trade limits below are rehearsal numbers, explicit here, not
pre-registered P2 numbers; fills are scripted at the reference price,
liquidity infinite, no fee model. Nothing is market evidence.
"""
import json
from decimal import Decimal
from pathlib import Path

from _offline_exchange import Harness, entry
from simulador.config import Config
from simulador.data import SIMBOLOS_BINANCE, SeriePrecos
from simulador.ensaio_mock import (ensaiar_plano, fechar_executado,
                                   formatar_ensaio, resumir_no_painel)
from simulador.intencao_primeiro import emitir_plano
from simulador.mock_exchange import InMemoryExchangeTransport
from simulador.portfolio import Carteira

AGORA = "2026-12-18T12:00:00+00:00"
GRAVADO = (Path(__file__).parent.parent / "data" / "recorded"
           / "binance-20coins-121d-2026-12-15.json")


def _plano_real():
    dados = json.loads(GRAVADO.read_text(encoding="utf-8"))
    series = [SeriePrecos(s["moeda"], s["precos"][:33], fonte=s["fonte"])
              for s in dados["series"]]
    plano = emitir_plano(series, Carteira(config=Config()), Config(),
                         agora=AGORA, variante="controle", ciclo=1)
    assert len(plano.intencoes) == 7 and plano.executavel
    return plano


def _harness(plano):
    # Synthetic exchangeInfo for exactly the symbols the strategy chose;
    # fill price = each intent's reference price (scripted, declared).
    simbolos = []
    precos = {}
    for i in plano.intencoes:
        simbolo = SIMBOLOS_BINANCE[i.moeda]
        e = entry(simbolo, simbolo[:-4])
        e["filters"][0].update(minPrice="0.0001", tickSize="0.0001")
        simbolos.append(e)
        precos[simbolo] = str(i.preco_referencia)
    transporte = InMemoryExchangeTransport(
        {"symbols": simbolos}, server_time_ms=1_700_000_000_000,
        fill_prices=precos)
    return Harness(transport=transporte)   # LIMITS: 1,000 / 8,000 / 2%


def test_decision_to_panel_with_timeout_rejection_partial_and_kill(tmp_path):
    plano = _plano_real()
    h = _harness(plano)
    roteiro = ["filled", "timeout_after_execute", "timeout_before_execute",
               "rejected", "partial", "filled"]

    def antes(indice, intencao):
        if indice < len(roteiro):
            h.transport.script_post(
                roteiro[indice],
                **({"fraction": "0.5"} if roteiro[indice] == "partial"
                   else {}))
        else:
            h.kill.engage("rehearsal: operator emergency stop mid-cycle")

    ensaio = ensaiar_plano(plano, h.manager, config=Config(),
                           antes_de_cada=antes)
    estados = [l["estado"] for l in ensaio["linhas"]]
    assert estados == ["filled",       # clean
                       "filled",       # timeout, learned by query
                       "unknown",      # timeout, absent: never "failed"
                       "rejected",
                       "partially_filled",
                       "filled",
                       "refused_before_send"]   # kill switch
    linhas = ensaio["linhas"]
    assert any("execution_unknown_timeout" in r for r in linhas[1]["razoes"])
    assert any("kill_switch_active" in r for r in linhas[6]["razoes"])
    # One POST per attempted order: no resend after either timeout, and
    # the refused intent never reached the wire.
    assert len(h.transport.calls_to("POST", "/order")) == 6
    assert h.transport.executions == 4
    parcial = linhas[4]
    assert Decimal(parcial["quantidade_executada"]) > 0
    assert Decimal(parcial["quote_usd"]) < Decimal("400")
    assert ensaio["desconhecidas"] == [linhas[2]["id_cliente"]]
    assert ensaio["reconciliacao_ok"], ensaio["divergencias"]
    assert ensaio["kill_switch_ativo"] is True

    # The kill switch blocks openings, never traps a position: closing
    # what actually executed goes through the same chain and fills.
    ensaio = fechar_executado(ensaio, plano, h.manager, indice=0,
                              referencia="ensaio-fecha-1", config=Config())
    fechamento = ensaio["linhas"][-1]
    assert fechamento["estado"] == "filled"
    assert fechamento["reduzir_apenas"] is True
    assert ensaio["reconciliacao_ok"], ensaio["divergencias"]

    painel = formatar_ensaio(ensaio)
    for trecho in ("unknown", "rejected", "partially_filled",
                   "Reconciliacao: limpa", "UNKNOWN", "Kill switch: ATIVO",
                   "nao e evidencia"):
        assert trecho in painel, trecho

    # The real panel code reads the materialised fills: partial is a
    # partial position, UNKNOWN/rejected/refused are no position, the
    # closed coin is gone.
    resumo = resumir_no_painel(ensaio, tmp_path, Config())
    assert resumo["modelo"] == "controle"
    assert resumo["posicoes"] == 3          # 2 filled + 1 partial
    assert resumo["trades"] == 5            # 4 buys executed + 1 close
    assert resumo["taxas_pagas_usd"] == 0.0
    assert "mock" in resumo["taxas_pagas_nota"]
    assert resumo["caixa_usd"] < 10_000.0
    estado = json.loads((tmp_path / "estado.json").read_text())
    assert linhas[0]["moeda"] not in estado["posicoes"]
    assert linhas[2]["moeda"] not in estado["posicoes"]   # UNKNOWN
    assert linhas[4]["moeda"] in estado["posicoes"]       # partial


def test_pre_trade_refuses_a_slice_above_the_guard_cap():
    # Real emission, real mismatch the shadow tape already showed: the
    # regime-exit thesis buys 8% slices, the guard caps a coin at 4%.
    dados = json.loads(GRAVADO.read_text(encoding="utf-8"))
    series = [SeriePrecos(s["moeda"], s["precos"][:33], fonte=s["fonte"])
              for s in dados["series"]]
    plano = emitir_plano(series, Carteira(config=Config()), Config(),
                         agora=AGORA,
                         variante="controle_saida_regime_candidato", ciclo=1)
    assert plano.intencoes, "recorded day 32 must emit for this thesis"
    h = _harness(plano)
    ensaio = ensaiar_plano(plano, h.manager, config=Config())
    assert all(l["estado"] == "refused_before_send"
               for l in ensaio["linhas"])
    assert all(any("per_coin_cap_exceeded" in r for r in l["razoes"])
               for l in ensaio["linhas"])
    assert h.transport.calls_to("POST", "/order") == []
    assert h.transport.executions == 0


def test_expired_intent_never_reaches_risk_or_adapter():
    import pytest
    from dataclasses import replace
    plano = _plano_real()
    vencido = replace(plano, agora="2026-12-18T13:00:00+00:00")
    h = _harness(plano)
    with pytest.raises(ValueError, match="vencido"):
        ensaiar_plano(vencido, h.manager, config=Config())
    assert h.transport.executions == 0
