"""Gate P0.2 — closed-candle discipline.

The in-progress UTC day must never be scored as a finished daily
close: its "close" moves every hour, so the same score would mean
different things at different hours and could never be re-run.
`SeriePrecos.precos` holds closed closes only; the open day's live
price travels in `preco_atual` and is what execution, stops and
valuation use (`preco_execucao`) — a stop that waited for the daily
close would be up to 24h late.
"""
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from simulador.agente import rodar_ciclo
from simulador.config import Config
from simulador.data import (SeriePrecos, _fechamentos_e_atual,
                            buscar_precos_binance, buscar_precos_coingecko)
from simulador.portfolio import Carteira
from simulador.scoring import pontuar

DIA_MS = 86_400_000


class _Resp:
    status_code = 200
    headers = {}

    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        pass


def _vela(dia, fechamento, fecha_em=None):
    # Binance kline: [open_time, o, h, l, close, volume, close_time]
    return [dia * DIA_MS, "0", "0", "0", str(fechamento), "0",
            (dia + 1) * DIA_MS - 1 if fecha_em is None else fecha_em]


def test_binance_open_candle_is_not_scored_but_is_live_price():
    # Days 0..2 finished, day 3 still open at "now" (midday day 3):
    # the open candle's price (999) must not enter precos.
    velas = [_vela(0, 100.0), _vela(1, 101.0), _vela(2, 102.0),
             _vela(3, 999.0)]
    agora = 3 * DIA_MS + DIA_MS // 2
    with patch("requests.get", return_value=_Resp(velas)) as get, \
            patch("time.sleep", return_value=None):
        series = buscar_precos_binance(["bitcoin"], dias=3, agora_ms=agora)
    assert series[0].precos == [100.0, 101.0, 102.0]
    assert series[0].preco_atual == 999.0
    assert series[0].preco_execucao == 999.0
    # One extra candle requested, so `dias` closed closes survive
    # dropping the open one.
    assert get.call_args[1]["params"]["limit"] == 4


def test_binance_all_candles_closed():
    velas = [_vela(0, 100.0), _vela(1, 101.0)]
    agora = 5 * DIA_MS  # long after day 1 closed
    with patch("requests.get", return_value=_Resp(velas)), \
            patch("time.sleep", return_value=None):
        series = buscar_precos_binance(["bitcoin"], dias=2, agora_ms=agora)
    assert series[0].precos == [100.0, 101.0]
    assert series[0].preco_atual == 101.0


def test_coingecko_today_is_live_price_not_a_close():
    hora = 3_600_000
    pontos = [[d * DIA_MS + h * hora, 100.0 + d + h / 100]
              for d in range(4) for h in range(24)]
    agora = 3 * DIA_MS + 12 * hora  # midday of day 3
    fechados, atual = _fechamentos_e_atual(pontos, agora)
    assert fechados == [100.23, 101.23, 102.23]
    assert atual == 103.23  # last point seen today, not a close

    with patch("requests.get",
               return_value=_Resp({"prices": pontos})), \
            patch("time.sleep", return_value=None):
        series = buscar_precos_coingecko(["bitcoin"], dias=3,
                                         agora_ms=agora)
    assert series[0].precos == [100.23, 101.23, 102.23]
    assert series[0].preco_atual == 103.23


def test_score_ignores_live_price():
    # Same closed history, wildly different live price: same score.
    precos = [100.0 + i * 0.5 for i in range(40)]
    calma = SeriePrecos("bitcoin", list(precos), fonte="binance",
                        preco_atual=precos[-1])
    disparada = SeriePrecos("bitcoin", list(precos), fonte="binance",
                            preco_atual=precos[-1] * 3)
    assert pontuar(calma)["score"] == pontuar(disparada)["score"]


def test_execution_and_stop_use_live_price_not_last_close():
    # Long bought at 100 (closed closes flat at 100); the open day
    # crashes to 80 live: the stop must fire THIS cycle at 80, not
    # wait for today's close.
    serie = SeriePrecos("bitcoin", [100.0] * 40, fonte="binance",
                        preco_atual=80.0)
    carteira = Carteira(Config())
    carteira.caixa_usd = 9000.0
    carteira.posicoes = {"bitcoin": {"qtd": 10.0, "preco_medio": 100.0}}
    decisoes = rodar_ciclo([serie], carteira, Config(),
                           variante="controle", ciclo=1)
    vendas = [d for d in decisoes if d["acao"] == "venda"]
    assert vendas and vendas[0]["preco"] == 80.0
    assert "bitcoin" not in carteira.posicoes


def test_hand_built_series_executes_at_last_close():
    serie = SeriePrecos("bitcoin", [100.0, 101.0])
    assert serie.preco_atual is None
    assert serie.preco_execucao == 101.0
    assert SeriePrecos("bitcoin", []).preco_execucao is None
