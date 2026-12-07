"""Testes do funding dos shorts — com dados sintéticos, sem internet."""
from unittest.mock import patch

from simulador.agente import aplicar_funding, rodar_ciclo
from simulador.config import Config
from simulador.data import buscar_funding_rates, gerar_dados_sinteticos
from simulador.portfolio import Carteira


def _carteira_com_short():
    carteira = Carteira(Config())
    assert carteira.abrir_short("bitcoin", 40000.0, 30.0)
    return carteira


def test_funding_positivo_short_recebe():
    # Rate +0,01% por 8h sobre ~US$ 800: em 15 min (0,25h) recebe
    # 800 x 0,0001 x 0,25/8 = US$ 0,0025.
    carteira = _carteira_com_short()
    caixa_antes = carteira.caixa_usd
    decisoes = aplicar_funding(carteira, {"bitcoin": 40000.0},
                               {"bitcoin": 0.0001}, horas=0.25)
    assert len(decisoes) == 1
    assert decisoes[0]["acao"] == "funding"
    assert carteira.caixa_usd > caixa_antes
    assert carteira.funding_acumulado_usd > 0


def test_funding_default_1h():
    # Sem `horas`, o funding de um ciclo é de 1h (intervalo do agente):
    # 800 x 0,0001 x 1/8 = US$ 0,01.
    carteira = _carteira_com_short()
    aplicar_funding(carteira, {"bitcoin": 40000.0}, {"bitcoin": 0.0001})
    assert abs(carteira.funding_acumulado_usd - 0.01) < 0.001


def test_funding_negativo_short_paga():
    carteira = _carteira_com_short()
    caixa_antes = carteira.caixa_usd
    aplicar_funding(carteira, {"bitcoin": 40000.0},
                    {"bitcoin": -0.0002}, horas=0.25)
    assert carteira.caixa_usd < caixa_antes
    assert carteira.funding_acumulado_usd < 0


def test_funding_acumula_em_8h():
    # Em 8h inteiras com rate +0,01%: 800 x 0,0001 = US$ 0,08.
    carteira = _carteira_com_short()
    aplicar_funding(carteira, {"bitcoin": 40000.0},
                    {"bitcoin": 0.0001}, horas=8.0)
    assert abs(carteira.funding_acumulado_usd - 0.08) < 0.01


def test_funding_sem_short_nada_acontece():
    carteira = Carteira(Config())
    decisoes = aplicar_funding(carteira, {"bitcoin": 40000.0},
                               {"bitcoin": 0.0001})
    assert decisoes == []
    assert carteira.caixa_usd == carteira.config.capital_inicial


def test_funding_sem_rate_nada_acontece():
    carteira = _carteira_com_short()
    caixa_antes = carteira.caixa_usd
    decisoes = aplicar_funding(carteira, {"bitcoin": 40000.0}, {})
    assert decisoes == []
    assert carteira.caixa_usd == caixa_antes


def test_ciclo_aplica_funding_quando_tem_rate():
    series = gerar_dados_sinteticos(["bitcoin"], dias=40)
    carteira = _carteira_com_short()
    decisoes = rodar_ciclo(series, carteira, Config(),
                           agora="2026-12-06T00:00:00Z",
                           funding_rates={"bitcoin": 0.0001})
    assert any(d["acao"] == "funding" for d in decisoes)


def test_ciclo_sem_funding_rates_nao_quebra():
    series = gerar_dados_sinteticos(["bitcoin"], dias=40)
    carteira = _carteira_com_short()
    decisoes = rodar_ciclo(series, carteira, Config(),
                           agora="2026-12-06T00:00:00Z")
    assert not any(d["acao"] == "funding" for d in decisoes)


class _Resp:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


def test_buscar_funding_rates_ok():
    with patch("requests.get", return_value=_Resp(200, {"lastFundingRate": "0.0001"})):
        rates = buscar_funding_rates(["bitcoin"])
    assert rates == {"bitcoin": 0.0001}


def test_buscar_funding_rates_falha_devolve_vazio():
    with patch("requests.get", side_effect=Exception("bloqueado")):
        rates = buscar_funding_rates(["bitcoin", "ethereum"])
    assert rates == {}
