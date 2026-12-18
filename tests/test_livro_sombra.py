"""Shadow top-of-book: measured spread, gaps as rows, sample untouched."""
import csv
import json

from simulador.data import SeriePrecos
from simulador.livro_sombra import (SPREAD_SUPOSTO_PCT,
                                    registrar_livro_sombra, resumo_livro)

AGORA = "2026-12-18T01:00:00+00:00"


class _Resp:
    def __init__(self, dados, status=200, headers=None):
        self._dados, self.status_code = dados, status
        self.headers = headers or {}

    def json(self):
        return self._dados

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _series():
    return [SeriePrecos("bitcoin", [100.0], fonte="binance",
                        preco_atual=100.0),
            SeriePrecos("ethereum", [10.0], fonte="binance",
                        preco_atual=10.0)]


def _livro():
    return [{"symbol": "BTCUSDT", "bidPrice": "99.99", "bidQty": "2",
             "askPrice": "100.01", "askQty": "3"},
            {"symbol": "ETHUSDT", "bidPrice": "9.99", "bidQty": "100",
             "askPrice": "10.01", "askQty": "50"}]


def _linhas(caminho):
    with caminho.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_spread_medido_e_uma_chamada_so(tmp_path):
    chamadas = []

    def http_get(url, params, timeout):
        chamadas.append((url, params, timeout))
        return _Resp(_livro())

    caminho = tmp_path / "livro.csv"
    r = registrar_livro_sombra(_series(), caminho, AGORA, http_get=http_get)
    assert r["ok"] == 2 and r["lacunas"] == 0 and len(chamadas) == 1
    assert json.loads(chamadas[0][1]["symbols"]) == ["BTCUSDT", "ETHUSDT"]
    btc, eth = _linhas(caminho)
    assert float(btc["mid"]) == 100.0
    assert float(btc["spread_bps"]) == 2.0          # 0.02 / 100
    assert float(eth["spread_bps"]) == 20.0         # thin coin, wider
    assert float(btc["profundidade_topo_usd"]) == 199.98
    assert float(btc["desvio_mid_vs_execucao_pct"]) == 0.0


def test_lacuna_e_livro_cruzado_sao_linhas_nomeadas(tmp_path):
    dados = [{"symbol": "BTCUSDT", "bidPrice": "101", "bidQty": "1",
              "askPrice": "100", "askQty": "1"}]    # crossed; ETH absent
    caminho = tmp_path / "livro.csv"
    r = registrar_livro_sombra(_series(), caminho, AGORA,
                               http_get=lambda *a, **k: _Resp(dados))
    assert r["ok"] == 0 and r["lacunas"] == 2
    estados = {l["moeda"]: l["estado"] for l in _linhas(caminho)}
    assert estados == {"bitcoin": "recusado", "ethereum": "ausente"}
    assert all(l["spread_pct"] == "" for l in _linhas(caminho))


def test_429_e_418_nao_tentam_de_novo_e_registram_a_lacuna(tmp_path):
    for status in (429, 418):
        chamadas = []

        def http_get(*a, **k):
            chamadas.append(1)
            return _Resp([], status=status, headers={"Retry-After": "60"})

        caminho = tmp_path / f"livro{status}.csv"
        r = registrar_livro_sombra(_series(), caminho, AGORA,
                                   http_get=http_get)
        assert len(chamadas) == 1 and r["lacunas"] == 2 and r["ok"] == 0


def test_demo_e_fallback_nao_abrem_rede(tmp_path):
    def http_get(*a, **k):
        raise AssertionError("shadow book must not call the network here")

    for fonte in ("sintetico", "coingecko", "desconhecida"):
        series = [SeriePrecos("bitcoin", [1.0], fonte=fonte)]
        r = registrar_livro_sombra(series, tmp_path / "l.csv", AGORA,
                                   http_get=http_get)
        assert r["gravadas"] == 0
    assert not (tmp_path / "l.csv").exists()


def test_mesmo_ciclo_nao_duplica_e_resumo_conta_cobertura(tmp_path):
    caminho = tmp_path / "livro.csv"
    get = lambda *a, **k: _Resp(_livro())  # noqa: E731
    registrar_livro_sombra(_series(), caminho, AGORA, http_get=get)
    r = registrar_livro_sombra(_series(), caminho, AGORA, http_get=get)
    assert r["gravadas"] == 0 and len(_linhas(caminho)) == 2
    resumo = resumo_livro(caminho)
    assert resumo["ciclos"] == 1
    assert resumo["moedas"]["bitcoin"]["spread_mediano_bps"] == 2.0
    assert resumo["moedas"]["bitcoin"]["mediano_vs_suposto"] == 0.5
    assert resumo_livro(tmp_path / "nada.csv")["ciclos"] == 0


def test_valores_invalidos_recusados_sem_correcao(tmp_path):
    dados = [{"symbol": "BTCUSDT", "bidPrice": "nan", "bidQty": "1",
              "askPrice": "100", "askQty": "1"},
             {"symbol": "ETHUSDT", "bidPrice": "0", "bidQty": "-1",
              "askPrice": "10", "askQty": "1"}]
    r = registrar_livro_sombra(_series(), tmp_path / "l.csv", AGORA,
                               http_get=lambda *a, **k: _Resp(dados))
    assert r["ok"] == 0 and r["lacunas"] == 2


def test_suposicao_e_a_mesma_da_execucao_fiel():
    # The number is duplicated so the live cycle never imports faithful
    # execution (ATIVO_NO_VIVO=False); this test is the pin.
    from simulador.execucao_simulada import CondicoesMercado
    assert CondicoesMercado(preco_medio=1.0).spread_pct == SPREAD_SUPOSTO_PCT


def test_qualidade_sombra_conta_moedas_nao_a_linha_do_ciclo(tmp_path):
    # Regression: the _ciclo summary row inflated the refused-coin count.
    from simulador.sombra_ciclo import registrar_qualidade_sombra
    limpa = SeriePrecos("bitcoin", [100.0 + i for i in range(40)],
                        fonte="binance", preco_atual=139.0)
    r = registrar_qualidade_sombra([limpa], tmp_path / "q.csv", AGORA)
    assert r["recusadas_ou_quarentena"] == 0
