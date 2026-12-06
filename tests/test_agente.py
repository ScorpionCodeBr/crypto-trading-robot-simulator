"""Testes do agente 24/7 — com dados sintéticos, sem internet."""
from simulador.agente import (
    GANHO_MINIMO_PCT, SCORE_COMPRA, custo_total_trade, ganho_esperado_pct, rodar_ciclo,
)
from simulador.config import Config
from simulador.data import gerar_dados_sinteticos
from simulador.portfolio import Carteira


def test_custo_total_trade_taxas_binance():
    # Long (spot): US$ 1.000 x (0,1% + 0,05%) = US$ 1,50; sem gás
    assert custo_total_trade(1000.0, "long") == 1.5
    # Short (futuros): US$ 1.000 x (0,05% + 0,05%) = US$ 1,00; sem gás
    assert custo_total_trade(1000.0, "short") == 1.0


def test_ciclo_nao_opera_sem_sinal_forte():
    series = gerar_dados_sinteticos(["bitcoin", "ethereum"], dias=40)
    carteira = Carteira(Config())
    decisoes = rodar_ciclo(series, carteira, Config(), agora="2026-12-06T00:00:00Z")
    assert len(decisoes) == 2
    assert all(d["acao"] in ("compra", "parado", "venda", "short") for d in decisoes)
    # Nenhuma compra pode ignorar as taxas: se comprou, o motivo cita taxas
    for d in decisoes:
        if d["acao"] == "compra":
            assert d["taxas_usd"] > 0
            assert d["score"] >= SCORE_COMPRA
            assert ganho_esperado_pct({"momentum_7d_pct": 3.0}) >= 0.0


def test_ciclo_com_score_alto_e_momentum_compra():
    # Série em alta forte: tendência e momentum altos
    from simulador.data import SeriePrecos
    precos = [100.0 + i * 2.0 for i in range(40)]  # +2 por dia, sem quedas
    series = [SeriePrecos(moeda="bitcoin", precos=precos)]
    carteira = Carteira(Config())
    decisoes = rodar_ciclo(series, carteira, Config(), agora="2026-12-06T00:00:00Z")
    assert decisoes[0]["acao"] == "compra"
    assert "bitcoin" in carteira.posicoes
    assert carteira.caixa_usd < 10_000.0


def test_ganho_minimo_e_maior_que_zero():
    assert GANHO_MINIMO_PCT > 0


def test_reserva_stablecoin_nunca_abaixo_de_20_por_cento():
    # Mesmo com todas as moedas em alta, o agente guarda 20% em USDC
    # — mas pode investir até 80%, então o caixa não fica parado.
    from simulador.data import SeriePrecos
    precos = [100.0 + i * 2.0 for i in range(40)]
    series = [SeriePrecos(moeda=m, precos=precos) for m in
              ["bitcoin", "ethereum", "solana", "cardano", "chainlink"]]
    carteira = Carteira(Config())
    rodar_ciclo(series, carteira, Config(), agora="2026-12-06T00:00:00Z")
    total = carteira.valor_total({m: precos[-1] for m in
                                  ["bitcoin", "ethereum", "solana", "cardano", "chainlink"]})
    assert carteira.caixa_usd >= total * 0.20 - 1.0  # margem de arredondamento
    assert carteira.caixa_usd < total * 0.50  # investiu mais que 50%: o caixa gira
    assert Config().stablecoin == "usdc"
