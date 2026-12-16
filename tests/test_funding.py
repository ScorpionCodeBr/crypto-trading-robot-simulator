"""Tests of short funding — with synthetic data, no internet."""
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
    # Rate +0.01% per 8h on ~US$ 800: in 15 min (0.25h) it receives
    # 800 x 0.0001 x 0.25/8 = US$ 0.0025.
    carteira = _carteira_com_short()
    caixa_antes = carteira.caixa_usd
    decisoes = aplicar_funding(carteira, {"bitcoin": 40000.0},
                               {"bitcoin": 0.0001}, horas=0.25)
    assert len(decisoes) == 1
    assert decisoes[0]["acao"] == "funding"
    assert carteira.caixa_usd > caixa_antes
    assert carteira.funding_acumulado_usd > 0


def test_funding_default_1h():
    # Without `horas`, one cycle's funding is 1h (the agent's interval):
    # 800 x 0.0001 x 1/8 = US$ 0.01.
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
    # In a full 8h with rate +0.01%: 800 x 0.0001 = US$ 0.08.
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
    with patch("requests.get", side_effect=Exception("blocked")):
        rates = buscar_funding_rates(["bitcoin", "ethereum"])
    assert rates == {}


def test_funding_fallback_okx_quando_binance_bloqueada():
    # Fixture shaped like the real OKX payload probed 2026-12-16
    # (BTC +0.0089%/8h); Binance answers 451 (region-blocked).
    from simulador.data import buscar_funding_rates_com_fonte

    def _get(url, params=None, timeout=None):
        if "binance.com" in url:
            return _Resp(451, {"code": 0, "msg": "restricted location"})
        assert "okx.com" in url and params["instId"] == "BTC-USDT-SWAP"
        return _Resp(200, {"code": "0", "data": [
            {"instId": "BTC-USDT-SWAP", "fundingRate": "0.0000888841863933"}]})

    with patch("requests.get", side_effect=_get):
        rates, fontes = buscar_funding_rates_com_fonte(["bitcoin"])
    assert rates == {"bitcoin": 0.0000888841863933}
    assert fontes == {"bitcoin": "okx"}


def test_funding_sem_fonte_nenhuma_devolve_vazio():
    from simulador.data import buscar_funding_rates_com_fonte
    with patch("requests.get", side_effect=Exception("blocked")):
        rates, fontes = buscar_funding_rates_com_fonte(["bitcoin", "solana"])
    assert rates == {} and fontes == {}


def test_funding_okx_rotulado_proxy_e_short_segue_suspenso():
    # The history row must name the proxy source, and measuring funding
    # must NOT reopen new shorts: funding_verificado stays False.
    carteira = _carteira_com_short()
    decisoes = aplicar_funding(carteira, {"bitcoin": 40000.0},
                               {"bitcoin": 0.0000888841863933},
                               fontes={"bitcoin": "okx"})
    assert "source: okx (proxy" in decisoes[0]["motivo"]
    assert "new shorts still suspended" in decisoes[0]["motivo"]
    assert Config().funding_verificado is False
