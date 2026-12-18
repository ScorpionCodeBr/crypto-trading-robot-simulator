"""Corrupt input must never become a decision (2026-12-18, front C).

The collectors and the wallet's own methods already refused corrupt
prices, but the agent's inline buys/sells, the rulers, funding and
the score asked nothing. Measured on the base: a NaN live price
bought a NaN position and sold an open long for NaN (deleting it),
a negative price bought a negative quantity -- a short while shorts
are suspended -- 0.0 crashed the cycle or sold for US$ 0, one NaN
close crashed scoring inside statistics, an all-negative series
scored 67.5, a NaN funding rate wrote NaN into the cash, and one
NaN snapshot first in the window blinded the risk governor to a
real -20% fall (max() with NaN is order-dependent).

Valid-input equivalence is proved outside this file (15,747
decisions across every thesis, byte-identical before/after); here
the valid paths are pinned too, so a guard that starts refusing
real markets fails loudly. Fictitious money only.
"""
from datetime import datetime, timedelta, timezone

import pytest

from simulador.agente import aplicar_funding, rodar_ciclo
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.governador import avaliar_governador
from simulador.portfolio import Carteira
from simulador.qualidade_dados import RECUSADA, avaliar_ciclo, avaliar_moeda
from simulador.scoring import pontuar
from simulador.teses_torneio import (media, rodar_ciclo_torneio, rsi,
                                     volatilidade_diaria)

C = Config()
NAN, INF = float("nan"), float("inf")
SUBINDO = [100 * 1.01 ** i for i in range(40)]
CAINDO = [200 * 0.99 ** i for i in range(40)]
CORROMPIDOS = [0.0, -50.0, NAN, INF, -INF, True, "100", 10 ** 400]
AGORA = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)


def _ciclo(preco_atual, pos=None, variante="controle", precos=None,
           caixa=10_000.0):
    car = Carteira(C)
    car.caixa_usd = caixa
    if pos:
        car.posicoes = {"bitcoin": dict(pos)}
    s = SeriePrecos("bitcoin", list(precos or SUBINDO),
                    preco_atual=preco_atual)
    d = rodar_ciclo([s], car, C, agora="2026-12-18T00:00:00+00:00",
                    variante=variante, ciclo=10)
    return d, car


# --- scoring -----------------------------------------------------------

@pytest.mark.parametrize("precos", [
    SUBINDO[:-1] + [NAN], SUBINDO[:20] + [INF] + SUBINDO[21:],
    SUBINDO[:20] + [0.0] + SUBINDO[21:], [-100.0] * 40, [True] * 40,
    ["100"] * 40, [None] * 40, [10 ** 400] * 40, [1e-308] * 39 + [1e308],
])
def test_historico_corrompido_nao_pontua(precos):
    r = pontuar(SeriePrecos("x", precos))
    assert r["score"] == 0.0 and r["motivo"].startswith("corrupt")


@pytest.mark.parametrize("kw", [{"volume_24h": INF}, {"liquidez_usd": INF},
                                {"volume_24h": NAN}, {"volume_24h": -1.0},
                                {"liquidez_usd": True},
                                {"volume_24h": "1e6"}])
def test_volume_ou_liquidez_corrompidos_sem_bonus(kw):
    assert pontuar(SeriePrecos("x", SUBINDO), **kw)["score"] == 0.0


def test_score_valido_exatamente_como_antes():
    r = pontuar(SeriePrecos("bitcoin", SUBINDO))
    assert r["score"] == 84.5 and r["momentum_7d_pct"] == 7.21
    assert pontuar(SeriePrecos("x", [100.0] * 40))["score"] == 67.5
    assert pontuar(SeriePrecos("x", SUBINDO), volume_24h=0.0,
                   liquidez_usd=0.0)["score"] == 70.0
    assert pontuar(SeriePrecos("x", SUBINDO[:10]))["motivo"] == \
        "too little data (<31 days)"


# --- agent inline paths and rulers -------------------------------------

@pytest.mark.parametrize("preco", CORROMPIDOS)
@pytest.mark.parametrize("variante", ["controle", "buy_and_hold", "dca"])
def test_preco_execucao_corrompido_nunca_compra(preco, variante):
    d, car = _ciclo(preco, variante=variante)
    assert [x["acao"] for x in d] == ["parado"]
    assert "invalid execution price" in d[0]["motivo"]
    assert car.caixa_usd == 10_000.0 and car.posicoes == {}


@pytest.mark.parametrize("preco", CORROMPIDOS)
def test_preco_corrompido_nunca_vende_nem_apaga_posicao(preco):
    d, car = _ciclo(preco, pos={"qtd": 2.0, "preco_medio": 150.0},
                    precos=CAINDO, caixa=9_000.0)
    assert [x["acao"] for x in d] == ["parado"]
    assert car.caixa_usd == 9_000.0
    assert car.posicoes == {"bitcoin": {"qtd": 2.0, "preco_medio": 150.0}}


def test_negativo_nao_vira_short_disfarcado_e_valido_compra():
    _, car = _ciclo(-50.0)
    assert car.posicoes == {}          # was {"qtd": -7.988}
    d, car = _ciclo(SUBINDO[-1])
    assert d[0]["acao"] == "compra" and car.posicoes["bitcoin"]["qtd"] > 0


def test_fechamentos_nan_param_o_ciclo_sem_derrubar():
    d, car = _ciclo(140.0, precos=[NAN] * 40)
    assert d[0]["acao"] == "parado" and "corrupt" in d[0]["motivo"]
    assert car.caixa_usd == 10_000.0


def test_serie_duplicada_descansa_a_moeda():
    car = Carteira(C)
    d = rodar_ciclo([SeriePrecos("bitcoin", SUBINDO, preco_atual=SUBINDO[-1]),
                     SeriePrecos("bitcoin", CAINDO, preco_atual=1.0)],
                    car, C, agora="t", variante="controle", ciclo=10)
    assert [x["acao"] for x in d] == ["parado"]
    assert "duplicate" in d[0]["motivo"] and car.posicoes == {}


@pytest.mark.parametrize("pos", [{"qtd": 1.0, "preco_medio": 0.0},
                                 {"qtd": NAN, "preco_medio": 100.0},
                                 {"qtd": "1", "preco_medio": 100.0}])
def test_posicao_corrompida_mantida_nunca_negociada(pos):
    d, car = _ciclo(SUBINDO[-1], pos=pos)
    assert [x["acao"] for x in d] == ["parado"]
    assert "corrupt open position" in d[0]["motivo"]
    assert "bitcoin" in car.posicoes and car.caixa_usd == 10_000.0


# --- funding -----------------------------------------------------------

@pytest.mark.parametrize("rates,precos,horas", [
    ({"bitcoin": NAN}, {"bitcoin": 100.0}, 1.0),
    ({"bitcoin": INF}, {"bitcoin": 100.0}, 1.0),
    ({"bitcoin": True}, {"bitcoin": 100.0}, 1.0),
    ({"bitcoin": 0.001}, {"bitcoin": NAN}, 1.0),
    ({"bitcoin": 0.001}, {"bitcoin": 100.0}, -1000.0),
    ({"bitcoin": 0.001}, {"bitcoin": 100.0}, NAN),
])
def test_funding_corrompido_nao_toca_no_caixa(rates, precos, horas):
    car = Carteira(C)
    car.posicoes = {"bitcoin": {"qtd": -8.0, "preco_medio": 100.0}}
    assert aplicar_funding(car, precos, rates, horas=horas) == []
    assert car.caixa_usd == 10_000.0


def test_funding_valido_como_antes():
    car = Carteira(C)
    car.posicoes = {"bitcoin": {"qtd": -8.0, "preco_medio": 100.0}}
    d = aplicar_funding(car, {"bitcoin": 100.0}, {"bitcoin": 0.0008})
    assert len(d) == 1 and car.caixa_usd == 10_000.08


# --- wallet ------------------------------------------------------------

def test_score_nan_nao_compra_nem_abre_short():
    car = Carteira(C)
    assert car.comprar("bitcoin", 100.0, NAN) is False
    assert car.abrir_short("bitcoin", 100.0, NAN) is False
    assert car.comprar("bitcoin", True, 80.0) is False
    assert car.comprar("bitcoin", 10 ** 400, 80.0) is False
    assert car.posicoes == {} and car.comprar("bitcoin", 100.0, 80.0)


@pytest.mark.parametrize("inicio", ["3", NAN, True, 3.5])
def test_cooldown_corrompido_falha_fechado_sem_crash(inicio):
    car = Carteira(C)
    car.cooldowns = {"bitcoin": inicio}
    assert car.em_cooldown("bitcoin", 10) is True
    assert car.cooldown_restante("bitcoin", 10) == C.cooldown_pos_stop_ciclos


# --- governor ----------------------------------------------------------

@pytest.mark.parametrize("pontos", [
    [(AGORA - timedelta(hours=2), NAN), (AGORA - timedelta(hours=1), 10_000.0)],
    [(AGORA - timedelta(hours=2), 10_000.0), (AGORA - timedelta(hours=1), NAN)],
    [(AGORA - timedelta(hours=2), INF), (AGORA - timedelta(hours=1), 10_000.0)],
    [(AGORA - timedelta(hours=2), True), (AGORA - timedelta(hours=1), 10_000.0)],
])
def test_snapshot_corrompido_nao_cega_o_governador(pontos):
    r = avaliar_governador(pontos, 8_000.0, AGORA, C)
    assert r["pausar_compras"] is True and r["drawdown_24h_pct"] == -20.0


@pytest.mark.parametrize("valor", [NAN, INF, True, "8000", None])
def test_valor_total_corrompido_pausa_compras(valor):
    assert avaliar_governador([], valor, AGORA, C)["pausar_compras"] is True


# --- data quality ------------------------------------------------------

def test_qualidade_bool_e_inteiro_gigante_recusados():
    assert avaliar_moeda(SeriePrecos("x", [True] * 40,
                                     preco_atual=True)).estado == RECUSADA
    assert avaliar_moeda(SeriePrecos("x", [10 ** 400] * 40)).estado == RECUSADA


def test_qualidade_duplicada_nao_esconde_corrompida():
    boa = SeriePrecos("a", [100.0 + i for i in range(40)], preco_atual=140.0)
    outra = SeriePrecos("b", [100.0 + i for i in range(40)], preco_atual=140.0)
    q = avaliar_ciclo([SeriePrecos("a", [NAN] * 40), boa, outra], modo="ativo")
    assert q.por_moeda["a"].estado == RECUSADA and not q.negociavel("a")


# --- tournament indicators and state -----------------------------------

def test_indicadores_janela_corrompida_ou_vazia():
    assert media([1.0, 2.0, 3.0], 0) is None
    assert media([100.0] * 39 + [NAN], 21) is None
    assert volatilidade_diaria([0.0] * 40, 20) is None
    assert rsi([100.0] * 39 + [NAN]) is None
    assert rsi([100.0] * 40) == 50.0          # flat stays flat


@pytest.mark.parametrize("pico", [NAN, INF])
def test_trailing_pico_corrompido_nao_vende_nem_morre(pico):
    car = Carteira(C)
    car.posicoes = {"bitcoin": {"qtd": 1.0, "preco_medio": 100.0,
                                "maior_fechamento": pico}}
    d = rodar_ciclo_torneio(
        [SeriePrecos("bitcoin", SUBINDO, preco_atual=SUBINDO[-1])],
        car, C, "t", "tendencia_trailing", ciclo=10)
    assert all(x["acao"] != "venda" for x in d)
    assert car.posicoes["bitcoin"]["maior_fechamento"] == SUBINDO[-1]


def test_torneio_stop_preco_medio_zero_sem_crash():
    car = Carteira(C)
    car.posicoes = {"bitcoin": {"qtd": 1.0, "preco_medio": 0.0}}
    rodar_ciclo_torneio([SeriePrecos("bitcoin", SUBINDO,
                                     preco_atual=SUBINDO[-1])],
                        car, C, "t", "cruzamento_medias", ciclo=10)
    assert "bitcoin" in car.posicoes and car.caixa_usd == 10_000.0


@pytest.mark.parametrize("variante", ["controle", "buy_and_hold"])
def test_fatia_abaixo_da_precisao_nao_gasta_caixa_por_zero_moedas(variante):
    precos = [1e9 * 1.01 ** i for i in range(40)]
    d, car = _ciclo(1.47e9, variante=variante, precos=precos)
    assert [x["acao"] for x in d] == ["parado"]
    assert car.caixa_usd == 10_000.0 and car.posicoes == {}
