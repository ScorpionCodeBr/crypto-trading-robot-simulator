"""Faithful shadow execution: spread, impact, rejection, partial fill,
latency, timeout-as-unknown. Shadow only — the live sample is untouched."""
import math

import pytest

from simulador.config import DEFAULT_CONFIG
from simulador.execucao_simulada import (
    ATIVO_NO_VIVO, DESCONHECIDO, NAO_EXECUTADA, PARCIAL, PREENCHIDA,
    REJEITADA, CondicoesMercado, ExecutorSombra, FiltrosSimbolo,
    IntencaoOrdem, agregar_sombra, comparar_sombra, executar,
)

LIQUIDO = CondicoesMercado(preco_medio=100.0, spread_pct=0.0004,
                           volatilidade_diaria_pct=0.03,
                           volume_24h_usd=1_000_000_000.0, latencia_s=0.0)


def intencao(**kw):
    base = dict(id_cliente="c1-controle-1", moeda="bitcoin", lado="comprar",
                valor_usd=400.0, preco_referencia=100.0)
    return IntencaoOrdem(**{**base, **kw})


def test_sombra_desligada_no_vivo():
    assert ATIVO_NO_VIVO is False


def test_compra_paga_ask_e_venda_recebe_bid():
    compra = executar(intencao(), LIQUIDO)
    venda = executar(intencao(lado="vender"), LIQUIDO)
    assert compra.status == PREENCHIDA and compra.preco_executado > 100.0
    assert venda.status == PREENCHIDA and venda.preco_executado < 100.0
    assert compra.custo_spread_usd > 0 and venda.custo_spread_usd > 0


def test_sem_dupla_contagem_de_slippage():
    # Live all-in = taker 0.1% + fixed slippage 0.05%. Faithful fee must
    # be taker ONLY, because slippage is already in the faithful price.
    r = executar(intencao(valor_usd=10_000.0), LIQUIDO)
    assert r.taxa_usd == pytest.approx(
        round(r.valor_executado_usd * DEFAULT_CONFIG.taxa_spot_pct, 2), abs=0.01)
    assert r.taxa_usd < DEFAULT_CONFIG.custo_trade(r.valor_executado_usd, "long")


def test_ordem_pequena_liquida_provisao_viva_pode_ser_generosa():
    # Honest possible answer: US$ 400 in a deep coin costs LESS than the
    # fixed 0.05% provision. The shadow must be able to say so.
    r = executar(intencao(), LIQUIDO)
    assert r.delta_vs_ideal_usd < 0


def test_impacto_cresce_com_tamanho_e_volatilidade_e_cai_com_volume():
    iliquido = CondicoesMercado(preco_medio=100.0, spread_pct=0.01,
                                volatilidade_diaria_pct=0.12,
                                volume_24h_usd=200_000.0, latencia_s=0.0)
    pequeno = executar(intencao(valor_usd=400.0), iliquido)
    grande = executar(intencao(valor_usd=8_000.0), iliquido)
    assert grande.detalhes["impacto_pct"] > pequeno.detalhes["impacto_pct"] > 0
    assert grande.delta_vs_ideal_usd / 8_000 > pequeno.delta_vs_ideal_usd / 400
    assert executar(intencao(valor_usd=8_000.0), LIQUIDO).detalhes[
        "impacto_pct"] < grande.detalhes["impacto_pct"] / 10


def test_rejeicoes():
    casos = [
        (intencao(valor_usd=3.0), LIQUIDO, "notional"),
        (intencao(preco_referencia=130.0), LIQUIDO, "banda"),
        (intencao(idade_sinal_s=3600.0), LIQUIDO, "vencido"),
        (intencao(valor_usd=float("nan")), LIQUIDO, "invalido"),
        (intencao(), CondicoesMercado(preco_medio=0.0), "invalido"),
        (intencao(), CondicoesMercado(preco_medio=100.0,
                                      mercado_aberto=False), "indisponivel"),
        (intencao(preco_limite=99.0), LIQUIDO, "maker"),
    ]
    for i, m, trecho in casos:
        r = executar(i, m)
        assert r.status == REJEITADA and trecho in r.motivo, (trecho, r.motivo)
        assert r.quantidade == 0 and r.taxa_usd == 0


def test_grid_de_quantidade_e_minimo():
    filtros = FiltrosSimbolo(step_size=1.0, quantidade_minima=10.0)
    assert executar(intencao(valor_usd=400.0), LIQUIDO, filtros).status == REJEITADA
    r = executar(intencao(valor_usd=4_050.0), LIQUIDO, filtros)
    assert r.quantidade == int(r.quantidade) and r.quantidade * 100 <= 4_050.0


def test_tick_arredonda_contra_nos():
    filtros = FiltrosSimbolo(tick_size=0.5)
    compra = executar(intencao(), LIQUIDO, filtros)
    venda = executar(intencao(lado="vender"), LIQUIDO, filtros)
    assert compra.preco_executado >= 100.5 - 1e-9 or compra.preco_executado == 100.5
    assert venda.preco_executado <= 100.0
    assert compra.preco_executado > venda.preco_executado


def test_fill_parcial_por_profundidade():
    m = CondicoesMercado(preco_medio=100.0, latencia_s=0.0,
                         profundidade_usd=150.0)
    r = executar(intencao(valor_usd=400.0), m)
    assert r.status == PARCIAL
    assert 0.3 < r.fracao_preenchida < 0.45
    assert r.taxa_usd < DEFAULT_CONFIG.custo_trade(400.0, "long")


def test_profundidade_zero_nao_inventa_fill():
    m = CondicoesMercado(preco_medio=100.0, profundidade_usd=0.0)
    assert executar(intencao(), m).status == REJEITADA


def test_latencia_adversa_e_preco_medido():
    sem = executar(intencao(), LIQUIDO)
    lento = CondicoesMercado(preco_medio=100.0, spread_pct=0.0004,
                             volatilidade_diaria_pct=0.10,
                             volume_24h_usd=1e9, latencia_s=300.0)
    com = executar(intencao(), lento)
    assert com.preco_executado > sem.preco_executado
    assert com.custo_latencia_usd > 0
    medido = executar(intencao(), CondicoesMercado(
        preco_medio=100.0, latencia_s=300.0, preco_apos_latencia=98.0))
    assert medido.preco_executado < 100.0          # measured beats the model
    assert "medido" in medido.detalhes["origem_latencia"]


def test_limite_nao_cruzado_e_cruzado_com_taxa_explicita():
    longe = executar(intencao(preco_limite=95.0, taxa_maker_pct=0.0002), LIQUIDO)
    assert longe.status == NAO_EXECUTADA and "fila" in longe.motivo
    perto = executar(intencao(preco_limite=101.0, taxa_maker_pct=0.0002), LIQUIDO)
    assert perto.status == PREENCHIDA and 100.0 < perto.preco_executado < 101.0


def test_timeout_e_desconhecido_nunca_falha_e_nao_dobra():
    venue = ExecutorSombra()
    i = intencao()
    resposta = venue.enviar(i, LIQUIDO, simular_timeout=True)
    assert resposta.status == DESCONHECIDO
    assert "nunca assumir que falhou" in resposta.motivo
    verdade = venue.consultar(i.id_cliente)
    assert verdade.status == PREENCHIDA            # it HAD executed
    de_novo = venue.enviar(i, LIQUIDO)              # blind resend
    assert de_novo is verdade and venue.execucoes_reais == 1
    assert venue.consultar("nunca-visto") is None


def test_id_reusado_com_payload_diferente_e_conflito():
    venue = ExecutorSombra()
    venue.enviar(intencao(), LIQUIDO)
    conflito = venue.enviar(intencao(valor_usd=999.0), LIQUIDO)
    assert conflito.status == REJEITADA and "idempotencia" in conflito.motivo
    assert venue.execucoes_reais == 1


def test_deterministico_e_short_paga_taxa_de_futuros():
    a, b = executar(intencao(), LIQUIDO), executar(intencao(), LIQUIDO)
    assert a == b
    short = executar(intencao(lado="vender", tipo="short",
                              valor_usd=10_000.0), LIQUIDO)
    assert short.taxa_usd == pytest.approx(
        round(short.valor_executado_usd * DEFAULT_CONFIG.taxa_futures_pct, 2),
        abs=0.01)


def test_sombra_agregada_separa_custo_de_fill_que_nao_existiria():
    linhas = [comparar_sombra(intencao(), LIQUIDO),
              comparar_sombra(intencao(id_cliente="x", valor_usd=3.0), LIQUIDO),
              comparar_sombra(intencao(id_cliente="y"),
                              CondicoesMercado(preco_medio=100.0,
                                               profundidade_usd=100.0,
                                               latencia_s=0.0))]
    resumo = agregar_sombra(linhas)
    assert resumo["por_status"] == {PREENCHIDA: 1, REJEITADA: 1, PARCIAL: 1}
    assert linhas[0]["ativo_no_vivo"] is False
    assert math.isfinite(resumo["delta_total_vs_ideal_usd"])


def test_intencao_invalida_recusada_na_construcao():
    with pytest.raises(ValueError):
        intencao(lado="segurar")
    with pytest.raises(ValueError):
        intencao(id_cliente="")
