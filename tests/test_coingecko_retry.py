"""CoinGecko rate-limits calls (429): the cycle must wait and retry,
skip the coin if the limit persists, and never crash the workflow because of it."""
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


def test_pontos_intradiarios_viram_fechamentos_diarios():
    # Regression (adversarial review 2026-12-09): the fallback returns
    # intraday points for short windows; scoring them as daily closes
    # turned "7-day momentum" into 7 hours. Hourly points over 3 UTC
    # days must collapse to 3 daily closes (last point of each day).
    from simulador.data import _fechamentos_diarios

    hora_ms = 3_600_000
    pontos = [[d * 24 * hora_ms + h * hora_ms, 100.0 + d + h / 100]
              for d in range(3) for h in range(24)]
    assert _fechamentos_diarios(pontos) == [100.23, 101.23, 102.23]
    # Already-daily input passes through unchanged.
    diarios = [[d * 86_400_000, 50.0 + d] for d in range(5)]
    assert _fechamentos_diarios(diarios) == [50.0, 51.0, 52.0, 53.0, 54.0]


def test_fallback_entrega_serie_diaria():
    hora_ms = 3_600_000
    pontos = [[h * hora_ms, 100.0 + h] for h in range(72)]  # 3 days hourly
    with patch("requests.get", return_value=_Resp(200, prices=pontos)), patch(
        "time.sleep", return_value=None
    ):
        series = buscar_precos_coingecko(["bitcoin"], dias=3)
    assert series[0].precos == [123.0, 147.0, 171.0]
