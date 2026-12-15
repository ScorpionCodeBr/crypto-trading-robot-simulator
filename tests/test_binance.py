"""Binance prices: public API, no login, no key. The price is the
price traded on the largest exchange — real market price."""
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


def test_janela_historica_usa_endtime_sem_preco_atual():
    # Gate P1.2: disjoint earlier regime — closes ending at ate_ms,
    # no live price, endTime passed to Binance.
    dia = 86_400_000
    velas = [[i * dia, "0", "0", "0", str(100.0 + i), "0",
              (i + 1) * dia - 1] for i in range(3)]
    with patch("requests.get", return_value=_Resp(velas)) as get, \
            patch("time.sleep", return_value=None):
        series = buscar_precos_binance(["bitcoin"], dias=3,
                                       ate_ms=3 * dia - 1)
    assert series[0].precos == [100.0, 101.0, 102.0]
    assert series[0].preco_atual is None
    params = get.call_args[1]["params"]
    assert params["endTime"] == 3 * dia - 1
    assert params["limit"] == 3


def test_janela_historica_recusa_candle_apos_o_fim():
    # A candle closing after ate_ms would extend the window and
    # break disjointness — the coin is skipped, never trimmed in.
    dia = 86_400_000
    velas = [[0, "0", "0", "0", "100.0", "0", dia - 1],
             [dia, "0", "0", "0", "101.0", "0", 2 * dia - 1]]
    with patch("requests.get", return_value=_Resp(velas)), \
            patch("time.sleep", return_value=None):
        series = buscar_precos_binance(["bitcoin"], dias=2,
                                       ate_ms=dia - 1)
    assert series == []
