"""Gate P0.5 — reconciled accounting: recorded fees = deducted fees.

Regressions found in the live histories on 2026-12-15:
- a buy paused for low expected gain recorded the would-be fee
  (12 phantom-fee rows across the sleeves), inflating
  taxas_acumuladas with fees never deducted from cash;
- a long sell / take-profit recorded the fixed-slice fee
  (US$ 0.60 on a US$ 400 slice) whatever the position was worth,
  while the cash was charged 0.15% of the actual position value;
- short-close P&L was gross of the buy-back fee;
- fee rates existed twice (config.py and agente constants), so
  changing one would desync recorded from deducted.
"""
from unittest.mock import patch

from simulador.agente import custo_total_trade, rodar_ciclo
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.portfolio import Carteira


def _serie(preco=100.0):
    return SeriePrecos(moeda="bitcoin", precos=[preco] * 40)


def _score(score, momentum=5.0):
    return {"score": score, "momentum_7d_pct": momentum, "tendencia": 0.0,
            "volume": 0.0, "volatilidade": 0.0, "estabilidade": 0.0,
            "liquidez": 0.0}


def test_compra_pausada_por_ganho_nao_registra_taxa():
    carteira = Carteira(Config())
    with patch("simulador.agente.pontuar", return_value=_score(80.0, momentum=1.0)):
        decisoes = rodar_ciclo([_serie()], carteira, Config(),
                               agora="2026-12-15T00:00:00Z")
    assert decisoes[0]["acao"] == "parado"
    assert "observed 7-day momentum" in decisoes[0]["motivo"]
    assert decisoes[0]["taxas_usd"] == 0.0
    assert carteira.caixa_usd == 10_000.0


def test_venda_long_registra_taxa_real_da_posicao():
    carteira = Carteira(Config())
    carteira.caixa_usd = 9_000.0
    carteira.posicoes["bitcoin"] = {"qtd": 10.0, "preco_medio": 100.0}
    with patch("simulador.agente.pontuar", return_value=_score(10.0)):
        decisoes = rodar_ciclo([_serie()], carteira, Config(),
                               agora="2026-12-15T00:00:00Z")
    venda = decisoes[0]
    assert venda["acao"] == "venda"
    # Position worth US$ 1,000: fee is 0.15% of that, not the
    # US$ 0.60 fixed-slice fee.
    assert venda["taxas_usd"] == 1.5
    assert venda["valor_usd"] == 998.5
    assert carteira.caixa_usd == 9_998.5


def test_take_profit_registra_taxa_real_da_posicao():
    carteira = Carteira(Config())
    carteira.caixa_usd = 9_000.0
    carteira.posicoes["bitcoin"] = {"qtd": 10.0, "preco_medio": 80.0}
    with patch("simulador.agente.pontuar", return_value=_score(80.0)):
        decisoes = rodar_ciclo([_serie()], carteira, Config(),
                               agora="2026-12-15T00:00:00Z")
    venda = decisoes[0]
    assert "take-profit" in venda["motivo"]
    assert venda["taxas_usd"] == 1.5
    assert carteira.caixa_usd == 9_998.5


def test_lucro_short_liquido_de_taxas_igual_ao_caixa():
    carteira = Carteira(Config())
    assert carteira.abrir_short("bitcoin", 100.0, 30.0)
    lucro = carteira.fechar_short("bitcoin", 90.0)
    # Net P&L equals the round-trip cash change, to the cent.
    assert lucro == round(carteira.caixa_usd - 10_000.0, 2)
    assert [t.taxa_usd for t in carteira.trades] == [0.8, 0.72]


def test_taxas_vem_do_config_fonte_unica():
    config = Config(taxa_spot_pct=0.01, slippage_pct=0.0)
    assert custo_total_trade(1000.0, "long", config) == 10.0
    carteira = Carteira(config)
    with patch("simulador.agente.pontuar", return_value=_score(80.0)):
        decisoes = rodar_ciclo([_serie()], carteira, config,
                               agora="2026-12-15T00:00:00Z")
    compra = decisoes[0]
    assert compra["acao"] == "compra"
    # US$ 400 slice at the configured 1% — recorded = deducted.
    assert compra["taxas_usd"] == 4.0
    assert carteira.posicoes["bitcoin"]["qtd"] == round((400.0 - 4.0) / 100.0, 6)
