"""A CoinGecko limita chamadas (429): o ciclo deve esperar e tentar de novo,
pular a moeda se o limite persistir, e nunca derrubar o workflow por isso."""
from unittest.mock import patch

from simulador.data import buscar_precos_coingecko


class _Resp:
    def __init__(self, status=200, prices=None, headers=None):
        self.status_code = status
        self.headers = headers or {}
        self._prices = prices or [[0, 100.0], [1, 101.0]]

    def json(self):
        return {"prices": self._prices}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception(f"HTTP {self.status_code}")


def test_tenta_de_novo_apos_429_e_consegue():
    chamadas = {"n": 0}

    def fake_get(*a, **k):
        chamadas["n"] += 1
        return _Resp(429, headers={"Retry-After": "0"}) if chamadas["n"] == 1 else _Resp(200)

    with patch("requests.get", side_effect=fake_get), patch("time.sleep", return_value=None):
        series = buscar_precos_coingecko(["bitcoin"], dias=2)
    assert len(series) == 1 and series[0].moeda == "bitcoin"


def test_pula_moeda_se_limite_persistir():
    with patch("requests.get", return_value=_Resp(429, headers={"Retry-After": "0"})), patch(
        "time.sleep", return_value=None
    ):
        series = buscar_precos_coingecko(["bitcoin"], dias=2)
    assert series == []
