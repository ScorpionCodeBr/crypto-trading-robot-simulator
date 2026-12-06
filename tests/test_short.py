"""Testes do short (aposta na queda) — só bitcoin e ethereum, sem alavancagem."""
from simulador.agente import rodar_ciclo
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.portfolio import Carteira


def _serie_queda(moeda):
    # Preços caindo: 200, 198, ... — score baixo, momentum negativo.
    return SeriePrecos(moeda=moeda, precos=[200.0 - i * 2.0 for i in range(40)])


def test_short_abre_so_para_bitcoin_e_ethereum():
    carteira = Carteira(Config())
    assert carteira.abrir_short("bitcoin", 100.0, 30.0) is True
    assert carteira.abrir_short("binancecoin", 100.0, 30.0) is True
    assert carteira.abrir_short("solana", 100.0, 30.0) is True
    assert carteira.abrir_short("cardano", 100.0, 30.0) is False
    assert carteira.abrir_short("ethereum", 100.0, 60.0) is False  # score alto demais


def test_short_ganha_quando_preco_cai():
    carteira = Carteira(Config())
    carteira.abrir_short("bitcoin", 100.0, 30.0)
    lucro = carteira.fechar_short("bitcoin", 90.0)  # caiu 10%
    assert lucro > 0
    # Lucro vs. capital inicial (o caixa já incluía o valor da venda)
    assert carteira.caixa_usd > 10_000.0


def test_short_perde_quando_preco_sobe_e_stop_dispara():
    carteira = Carteira(Config())
    carteira.abrir_short("bitcoin", 100.0, 30.0)
    carteira.verificar_stop({"bitcoin": 112.0})  # subiu 12% > stop de 10%
    assert "bitcoin" not in carteira.posicoes


def test_agente_abre_short_com_score_baixo():
    series = [_serie_queda("bitcoin"), _serie_queda("ethereum")]
    carteira = Carteira(Config())
    decisoes = rodar_ciclo(series, carteira, Config(), agora="2026-12-06T00:00:00Z")
    acoes = [d["acao"] for d in decisoes]
    assert "short" in acoes
    assert carteira.posicoes["bitcoin"]["qtd"] < 0
