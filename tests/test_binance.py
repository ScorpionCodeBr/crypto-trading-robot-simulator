"""Preços da Binance: API pública, sem login, sem chave. O preço é o
preço negociado na maior corretora — preço real de mercado."""
from unittest.mock import patch

from simulador.data import buscar_precos_binance


class _Resp:
    status_code = 200
    headers = {}

    def __init__(self, velas):
        self._velas = velas

    def json(self):
        return self._velas

    def raise_for_status(self):
        pass


def test_busca_fechamento_diario_por_simbolo():
    velas = [[0, "0", "0", "0", "100.0", "0"], [1, "0", "0", "0", "90.0", "0"]]
    with patch("requests.get", return_value=_Resp(velas)) as get, patch("time.sleep", return_value=None):
        series = buscar_precos_binance(["bitcoin"], dias=2)
    assert series[0].precos == [100.0, 90.0]
    assert "BTCUSDT" in get.call_args[1]["params"]["symbol"]


def test_pula_moeda_sem_simbolo():
    with patch("requests.get") as get, patch("time.sleep", return_value=None):
        series = buscar_precos_binance(["moeda-inexistente"], dias=2)
    assert series == []
    get.assert_not_called()
