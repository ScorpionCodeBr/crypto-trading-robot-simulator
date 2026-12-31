"""Tournament theses added 2026-12-17 (teses_torneio.py, THESES.md).

Nine structurally different long-only sleeves next to the eleven live
models, which must stay untouched. Every thesis is tested for its
signal, its risk exit and its accounting; the shared guards (closed
candles only, no same-cycle re-entry, crash guard, reserve, governor,
fail-closed bad data, no churn on repeated prices) are tested once
and, where it matters, per thesis. Synthetic data only: these tests
prove the code does what the registry says, not that any thesis earns.
"""
import json
import math

import pytest

from simulador.agente import SLEEVES, VARIANTES, rodar_ciclo
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.portfolio import Carteira
from simulador.teses_torneio import (
    SLEEVES_TORNEIO, VARIANTES_TORNEIO, _pesos_com_teto, media, retorno,
    rsi, volatilidade_diaria,
)

AGORA = "2026-12-17T15:00:00+00:00"


def _s(moeda, fechamentos, atual=None):
    return SeriePrecos(moeda, list(fechamentos), fonte="sintetico",
                       preco_atual=atual)


def _rodar(series, variante, carteira=None, ciclo=1, governador=None):
    carteira = carteira or Carteira(Config())
    decisoes = rodar_ciclo(series, carteira, Config(), agora=AGORA,
                           variante=variante, ciclo=ciclo,
                           governador=governador)
    return carteira, decisoes


def _acoes(decisoes, acao):
    return [d for d in decisoes if d["acao"] == acao]


def _subindo(n=30, inicio=100.0, passo=1.01):
    return [inicio * passo ** i for i in range(n)]


def _caindo(n=30, inicio=100.0, passo=0.99):
    return [inicio * passo ** i for i in range(n)]


def _posicao(carteira, moeda="bitcoin", qtd=1.0, preco_medio=100.0, **meta):
    carteira.posicoes[moeda] = {"qtd": qtd, "preco_medio": preco_medio,
                                "ciclo_entrada": 1, **meta}
    carteira.caixa_usd -= qtd * preco_medio
    return carteira


# --- Registry and the untouched eleven ---------------------------------



def _dual_series(moeda, crescimento=1.005, ruido=0.0005, n=31):
    precos = []
    for i in range(n):
        perturbacao = 1 + ruido * ((i % 3) - 1)
        precos.append(100.0 * (crescimento ** i) * perturbacao)
    return _s(moeda, precos)


def test_dual_momentum_experimental_is_registered_but_not_a_normal_sleeve():
    assert "dual_momentum_risco" in VARIANTES
    assert VARIANTES["dual_momentum_risco"]["versao"] == "dual_momentum_risco-v1"
    assert VARIANTES["dual_momentum_risco"]["experimento_externo"] is True
    assert "dual_momentum_risco" not in SLEEVES_TORNEIO
    assert "dual_momentum_risco" not in SLEEVES
    criterio = VARIANTES_TORNEIO["dual_momentum_risco"]["criterio"]
    assert criterio == {
        "dias_minimos": 90, "fechados_minimos": 30,
        "drawdown_maximo_pct": 20.0,
        "exigir_retorno_positivo": True,
    }


def test_dual_momentum_rank_is_risk_adjusted_and_caps_five_positions():
    series = [_dual_series("bitcoin", crescimento=1.006, ruido=0.0005)]
    series += [
        _dual_series(f"stable{i}", crescimento=1.005, ruido=0.0005 + i*0.0001)
        for i in range(5)
    ]
    series += [_dual_series("noisy", crescimento=1.005, ruido=0.02)]
    carteira, decisoes = _rodar(series, "dual_momentum_risco", ciclo=1)
    assert len(carteira.posicoes) == 5
    assert "noisy" not in carteira.posicoes
    assert all(c["valor_usd"] == 1_600.0 for c in _acoes(decisoes, "compra"))
    assert carteira.caixa_usd >= 2_000.0 - 0.01


def test_dual_momentum_exits_immediately_when_btc_regime_breaks():
    carteira = Carteira(Config())
    for moeda in ("stable0", "stable1", "stable2"):
        _posicao(carteira, moeda, qtd=12.0, preco_medio=100.0)
    series = [_s("bitcoin", _caindo(31, passo=0.99))]
    series += [_dual_series(m, crescimento=1.005)
               for m in ("stable0", "stable1", "stable2")]
    _, decisoes = _rodar(series, "dual_momentum_risco", carteira, ciclo=2)
    assert not carteira.posicoes
    assert len(_acoes(decisoes, "venda")) == 3
    assert all("broad risk-off" in x["motivo"]
               for x in _acoes(decisoes, "venda"))


def test_dual_momentum_exits_asset_when_its_own_trend_breaks():
    carteira = _posicao(Carteira(Config()), "queda", qtd=10.0, preco_medio=100.0)
    series = [_dual_series("bitcoin", crescimento=1.006)]
    series += [_s("queda", _caindo(31, passo=0.998))]
    _, decisoes = _rodar(series, "dual_momentum_risco", carteira, ciclo=2)
    assert "queda" not in carteira.posicoes
    assert "asset risk-off" in _acoes(decisoes, "venda")[0]["motivo"]


def test_dual_momentum_missing_btc_regime_never_opens_new_positions():
    carteira, decisoes = _rodar(
        [_dual_series("candidate", crescimento=1.01)],
        "dual_momentum_risco", ciclo=1)
    assert not carteira.posicoes
    assert not _acoes(decisoes, "compra")
    assert any("regime unavailable" in x["motivo"] for x in decisoes)


def test_dual_momentum_only_rebalances_weekly_but_keeps_daily_exits():
    series = [_dual_series("bitcoin", crescimento=1.006)]
    series += [_dual_series(f"asset{i}", crescimento=1.005, ruido=0.0005+i*0.0002)
               for i in range(6)]
    carteira, _ = _rodar(series, "dual_momentum_risco", ciclo=1)
    before = dict(carteira.posicoes)
    changed = [_dual_series(f"new{i}", crescimento=1.02, ruido=0.0005)
               for i in range(6)]
    changed.insert(0, _dual_series("bitcoin", crescimento=1.006))
    _, decisoes = _rodar(changed, "dual_momentum_risco", carteira, ciclo=2)
    assert carteira.posicoes == before
    assert not _acoes(decisoes, "compra")
    assert not _acoes(decisoes, "venda")

def test_nove_teses_novas_apos_as_onze_vivas():
    assert len(SLEEVES_TORNEIO) == 9
    assert SLEEVES[:10] == ["take_profit", "reversao", "entrada_antecipada",
                            "so_long", "buy_and_hold", "dca", "tese_antiga",
                            "score_baixo", "momentum_forte",
                            "controle_saida_regime_candidato"]
    assert SLEEVES[10:] == SLEEVES_TORNEIO
    # The live thesis and rulers keep their exact frozen rules.
    assert VARIANTES["controle"] == {
        "versao": "controle-v2", "score_compra": 60.0, "score_venda": 55.0,
        "inverter": False, "take_profit_pct": 0.10, "permitir_short": False}
    assert VARIANTES["buy_and_hold"]["modo"] == "buy_and_hold"
    assert VARIANTES["dca"]["modo"] == "dca"


def test_toda_tese_tem_criterio_pre_registrado_e_e_long_only():
    for nome, p in VARIANTES_TORNEIO.items():
        assert p["permitir_short"] is False, nome
        assert p["versao"] == nome + "-v1"
        c = p["criterio"]
        assert c["dias_minimos"] >= 30, nome
        assert c.get("fechados_minimos") or c.get("eventos_minimos"), nome
        assert 0 < c["drawdown_maximo_pct"] <= 25, nome
        assert p["frequencia_esperada"], nome


def test_indicadores_puros():
    f = [100.0] * 20 + [110.0]
    assert media(f, 21) == pytest.approx((2000 + 110) / 21)
    assert media(f, 22) is None
    assert retorno(f, 14) == pytest.approx(0.10)
    assert retorno([100.0] * 14, 14) is None
    assert rsi(_caindo()) == 0.0
    assert rsi(_subindo()) == 100.0
    assert rsi([100.0] * 30) == 50.0
    assert volatilidade_diaria([100.0] * 30, 20) is None  # flat: fail closed
    assert volatilidade_diaria(_subindo(), 20) is not None


def test_pesos_com_teto():
    pesos = _pesos_com_teto({"a": 10.0, "b": 1.0, "c": 1.0, "d": 1.0}, 0.4)
    assert pesos["a"] == 0.4
    assert sum(pesos.values()) == pytest.approx(1.0)
    assert pesos["b"] == pytest.approx(0.2)


# --- 1. Donchian --------------------------------------------------------

def test_donchian_compra_rompimento_com_taxa_do_config():
    carteira, d = _rodar([_s("bitcoin", [100.0] * 25 + [110.0])],
                         "rompimento_donchian")
    compras = _acoes(d, "compra")
    assert len(compras) == 1 and compras[0]["valor_usd"] == 800.0
    assert compras[0]["taxas_usd"] == Config().custo_trade(800.0) == 1.20
    assert carteira.caixa_usd == 9_200.0
    assert carteira.posicoes["bitcoin"]["qtd"] == pytest.approx(
        (800 - 1.20) / 110, abs=1e-6)


def test_donchian_sem_rompimento_e_sem_lookahead():
    # Intra-day spike to 150 with flat closes: the open candle is not
    # a signal, so nothing buys (closed-candle discipline, P0.2).
    carteira, d = _rodar([_s("bitcoin", [100.0] * 30, atual=150.0)],
                         "rompimento_donchian")
    assert not _acoes(d, "compra") and not carteira.posicoes


def test_donchian_saida_e_stop():
    carteira = _posicao(Carteira(Config()))
    _, d = _rodar([_s("bitcoin", [100.0] * 25 + [95.0])],
                  "rompimento_donchian", carteira, ciclo=50)
    assert _acoes(d, "venda") and "Donchian exit" in _acoes(d, "venda")[0]["motivo"]
    # Stop: live price 13% under the entry, closes still flat.
    carteira = _posicao(Carteira(Config()))
    _, d = _rodar([_s("bitcoin", [100.0] * 30, atual=87.0)],
                  "rompimento_donchian", carteira, ciclo=50)
    assert "stop" in _acoes(d, "venda")[0]["motivo"]
    assert carteira.cooldowns["bitcoin"] == 50
    assert not _acoes(d, "compra")  # no same-cycle re-entry


# --- 2. Crossover -------------------------------------------------------

def test_medias_compra_tendencia_e_vende_na_virada():
    carteira, d = _rodar([_s("bitcoin", _subindo())], "cruzamento_medias")
    assert len(_acoes(d, "compra")) == 1
    assert _acoes(d, "compra")[0]["valor_usd"] == 600.0
    carteira = _posicao(Carteira(Config()), preco_medio=70.0)
    _, d = _rodar([_s("bitcoin", _caindo())], "cruzamento_medias",
                  carteira, ciclo=50)
    assert _acoes(d, "venda")


def test_medias_banda_morta_nao_opera_mercado_lateral():
    carteira, d = _rodar([_s("bitcoin", [100.0, 100.2] * 15)],
                         "cruzamento_medias")
    assert not _acoes(d, "compra")


# --- 3. RSI -------------------------------------------------------------

def test_rsi_compra_sobrevendido_e_recusa_faca_caindo():
    carteira, d = _rodar([_s("bitcoin", _caindo(passo=0.99))], "rsi_reversao")
    assert len(_acoes(d, "compra")) == 1
    # Collapse: close far below the 21-day average is not "oversold".
    carteira, d = _rodar([_s("bitcoin", [100.0] * 20 + _caindo(10, 95.0, 0.92))],
                         "rsi_reversao")
    assert not _acoes(d, "compra")


def test_rsi_saidas_rsi_tempo_e_stop():
    carteira = _posicao(Carteira(Config()), preco_medio=100.0)
    _, d = _rodar([_s("bitcoin", _subindo())], "rsi_reversao", carteira, ciclo=50)
    assert "RSI exit" in _acoes(d, "venda")[0]["motivo"]
    # Time stop: flat market (RSI 50), 14 days gone, no bounce.
    carteira = _posicao(Carteira(Config()))
    _, d = _rodar([_s("bitcoin", [100.0] * 30)], "rsi_reversao",
                  carteira, ciclo=1 + 14 * 24)
    assert "time stop" in _acoes(d, "venda")[0]["motivo"]
    # Tight -8% stop.
    carteira = _posicao(Carteira(Config()))
    _, d = _rodar([_s("bitcoin", [100.0] * 30, atual=91.0)], "rsi_reversao",
                  carteira, ciclo=50)
    assert "stop" in _acoes(d, "venda")[0]["motivo"]


# --- 4. Cross-sectional momentum ---------------------------------------

def _serie_retorno(moeda, retorno_14d):
    return _s(moeda, [100.0] * 19 + [100.0 * (1 + retorno_14d)])


def test_top5_so_os_cinco_positivos_mais_fortes_e_so_na_semana():
    series = [_serie_retorno(f"moeda{i}", r) for i, r in
              enumerate([0.30, 0.25, 0.20, 0.15, 0.10, 0.05, -0.10])]
    carteira, d = _rodar(series, "momentum_top5", ciclo=1)
    assert sorted(carteira.posicoes) == [f"moeda{i}" for i in range(5)]
    assert all(c["valor_usd"] == 1_200.0 for c in _acoes(d, "compra"))
    # Mid-week: no rebalance, whatever the ranking says.
    _, d = _rodar([_serie_retorno("outra", 0.90)], "momentum_top5",
                  carteira, ciclo=2)
    assert not _acoes(d, "compra") and not _acoes(d, "venda")


def test_top5_vende_quem_saiu_do_ranking():
    carteira = _posicao(Carteira(Config()), "velha", qtd=10.0)
    series = [_serie_retorno("velha", -0.05),
              _serie_retorno("nova", 0.20)]
    _, d = _rodar(series, "momentum_top5", carteira, ciclo=169)
    assert "velha" not in carteira.posicoes and "nova" in carteira.posicoes


# --- 5. Volatility target ----------------------------------------------

def _alternando(amplitude, n=30):
    return [100.0 * (1 + amplitude) if i % 2 else 100.0 for i in range(n)]


def test_volatilidade_alvo_escala_exposicao_e_respeita_teto():
    calma, _ = _rodar([_s("bitcoin", _alternando(0.002))],
                      "volatilidade_alvo")
    agitada, _ = _rodar([_s("bitcoin", _alternando(0.06))],
                        "volatilidade_alvo")
    investido_calma = 10_000 - calma.caixa_usd
    investido_agitada = 10_000 - agitada.caixa_usd
    assert investido_calma == pytest.approx(8_000, abs=1)   # 80% cap
    assert 0 < investido_agitada < 4_000                    # scaled down
    assert calma.caixa_usd >= 2_000 - 0.01                   # reserve floor


def test_volatilidade_alvo_banda_de_tolerancia_sem_churn():
    series = [_s("bitcoin", _alternando(0.06))]
    carteira, _ = _rodar(series, "volatilidade_alvo", ciclo=1)
    _, d = _rodar(series, "volatilidade_alvo", carteira, ciclo=169)
    assert not _acoes(d, "compra") and not _acoes(d, "venda")


# --- 6. Risk parity -----------------------------------------------------

def test_paridade_teto_por_moeda_e_freio_de_crash():
    series = [_s(f"moeda{i}", _alternando(0.01 + i * 0.01)) for i in range(10)]
    carteira, d = _rodar(series, "paridade_risco", ciclo=1)
    assert carteira.posicoes
    for c in _acoes(d, "compra"):
        assert c["valor_usd"] <= 1_000.01  # 10% cap of US$ 10,000
    assert carteira.caixa_usd >= 2_000 - 0.01
    # Crash brake between rebalances: 35% under the close of 7 days ago.
    moeda = sorted(carteira.posicoes)[0]
    f = list(series[0].precos)
    _, d = _rodar([_s(moeda, f, atual=f[-8] * 0.65)], "paridade_risco",
                  carteira, ciclo=2)
    assert moeda not in carteira.posicoes
    assert "crash brake" in _acoes(d, "venda")[0]["motivo"]


# --- 7. Smart cash ------------------------------------------------------

def test_caixa_risk_on_compra_cesta_risk_off_vende_tudo():
    series = [_s("bitcoin", _subindo()), _s("ethereum", [50.0] * 30),
              _s("solana", [20.0] * 30)]
    carteira, d = _rodar(series, "caixa_inteligente")
    assert sorted(carteira.posicoes) == ["bitcoin", "ethereum", "solana"]
    series = [_s("bitcoin", _caindo()), _s("ethereum", [50.0] * 30),
              _s("solana", [20.0] * 30)]
    _, d = _rodar(series, "caixa_inteligente", carteira, ciclo=100)
    assert not carteira.posicoes and len(_acoes(d, "venda")) == 3


def test_caixa_histerese_mantem_estado_e_emergencia_sai():
    # Flat regime coin: inside the band, cash stays cash.
    carteira, d = _rodar([_s("bitcoin", [100.0] * 30)], "caixa_inteligente")
    assert not carteira.posicoes and not _acoes(d, "compra")
    # Invested stays invested inside the band...
    carteira = _posicao(Carteira(Config()))
    _, d = _rodar([_s("bitcoin", [100.0] * 30)], "caixa_inteligente",
                  carteira, ciclo=50)
    assert "bitcoin" in carteira.posicoes
    # ...but an 11% intra-day crash of the regime coin exits now.
    _, d = _rodar([_s("bitcoin", [100.0] * 30, atual=89.0)],
                  "caixa_inteligente", carteira, ciclo=51)
    assert not carteira.posicoes
    assert "emergency" in _acoes(d, "venda")[0]["motivo"]


# --- 8. Dip tranches ----------------------------------------------------

def test_dca_queda_tranches_iguais_com_teto_sem_martingale():
    carteira, d = _rodar([_s("bitcoin", [100.0] * 29 + [85.0])], "dca_queda")
    assert _acoes(d, "compra")[0]["valor_usd"] == 400.0
    assert carteira.posicoes["bitcoin"]["tranches"] == 1
    # Another 10% down (closed): same fixed US$ 400, never doubled.
    _, d = _rodar([_s("bitcoin", [100.0] * 28 + [85.0, 76.5])], "dca_queda",
                  carteira, ciclo=100)
    assert _acoes(d, "compra")[0]["valor_usd"] == 400.0
    assert carteira.posicoes["bitcoin"]["tranches"] == 2
    # Ladder full: no fifth tranche, however cheap.
    carteira.posicoes["bitcoin"]["tranches"] = 4
    carteira.posicoes["bitcoin"]["preco_ultima_tranche"] = 76.5
    _, d = _rodar([_s("bitcoin", [100.0] * 28 + [76.5, 68.0])], "dca_queda",
                  carteira, ciclo=200)
    assert not _acoes(d, "compra")


def test_dca_queda_stop_da_tese_e_alvo():
    carteira = _posicao(Carteira(Config()), tranches=4,
                        preco_ultima_tranche=85.0)
    _, d = _rodar([_s("bitcoin", [100.0] * 30, atual=79.0)], "dca_queda",
                  carteira, ciclo=50)
    assert "stop" in _acoes(d, "venda")[0]["motivo"]  # -20% thesis stop
    carteira = _posicao(Carteira(Config()), tranches=2,
                        preco_ultima_tranche=90.0)
    _, d = _rodar([_s("bitcoin", [100.0] * 30, atual=116.0)], "dca_queda",
                  carteira, ciclo=50)
    assert "dip ladder exit" in _acoes(d, "venda")[0]["motivo"]
    # Coins outside the declared large-cap list never enter the ladder.
    carteira, d = _rodar([_s("dogecoin", [100.0] * 29 + [70.0])], "dca_queda")
    assert not _acoes(d, "compra")


# --- 9. Trailing trend --------------------------------------------------

def test_trailing_entra_deixa_correr_e_para_no_trailing():
    carteira, d = _rodar([_s("bitcoin", _subindo())], "tendencia_trailing")
    assert len(_acoes(d, "compra")) == 1
    pico = carteira.posicoes["bitcoin"]["maior_fechamento"]
    # +30% intra-day: no take-profit (the thesis), peak NOT raised by
    # the open candle.
    _, d = _rodar([_s("bitcoin", _subindo(), atual=pico * 1.30)],
                  "tendencia_trailing", carteira, ciclo=50)
    assert not _acoes(d, "venda")
    assert carteira.posicoes["bitcoin"]["maior_fechamento"] == pico
    # 13% below the highest close: trailing stop.
    _, d = _rodar([_s("bitcoin", _subindo(), atual=pico * 0.87)],
                  "tendencia_trailing", carteira, ciclo=51)
    assert "trailing stop" in _acoes(d, "venda")[0]["motivo"]


# --- Shared guards / adversarial ---------------------------------------

@pytest.mark.parametrize("variante", SLEEVES_TORNEIO)
def test_dados_ruins_falham_fechado_sem_quebrar(variante):
    carteira = _posicao(Carteira(Config()))
    series = [_s("bitcoin", [100.0] * 29 + [math.nan]),
              _s("ethereum", []),
              _s("solana", [100.0] * 29 + [math.inf]),
              _s("cardano", [100.0] * 29 + [0.0]),
              _s("ripple", [100.0] * 5)]  # too short for every indicator
    _, d = _rodar(series, variante, carteira, ciclo=169)
    assert not _acoes(d, "compra") and not _acoes(d, "venda")
    assert "bitcoin" in carteira.posicoes  # never sold at a guessed price


@pytest.mark.parametrize("variante", SLEEVES_TORNEIO)
def test_nenhuma_tese_abre_short_em_queda(variante):
    series = [_s(m, _caindo(passo=0.97))
              for m in ("bitcoin", "ethereum", "solana", "binancecoin")]
    carteira, d = _rodar(series, variante, ciclo=1)
    assert not _acoes(d, "short")
    assert all(p["qtd"] > 0 for p in carteira.posicoes.values())


def _mercado_misto():
    series = [_s("bitcoin", _subindo(35, passo=1.012)),
              _s("ethereum", [100.0] * 34 + [84.0]),
              _s("solana", _caindo(35, passo=0.992)),
              _s("binancecoin", _alternando(0.03, 35))]
    series += [_s(f"moeda{i}", _subindo(35, 50.0 + i, 1.004 + i * 0.001))
               for i in range(8)]
    series += [_s(f"queda{i}", _caindo(35, 80.0 + i, 0.994))
               for i in range(4)]
    return series


@pytest.mark.parametrize("variante", SLEEVES_TORNEIO)
def test_sem_churn_precos_repetidos_nao_geram_trades(variante):
    series = _mercado_misto()
    carteira, primeira = _rodar(series, variante, ciclo=1)
    # Same prices again (same cycle, next hour, next week): the sleeve
    # already holds what its rule wants, so fees must not bleed.
    for ciclo in (1, 2, 3, 169):
        _, d = _rodar(series, variante, carteira, ciclo=ciclo)
        assert not _acoes(d, "compra") and not _acoes(d, "venda"), \
            (variante, ciclo, d)


def test_governador_pausa_compras_mas_nao_vendas():
    carteira, d = _rodar([_s("bitcoin", _subindo())], "cruzamento_medias",
                         governador={"pausar_compras": True})
    assert not _acoes(d, "compra")
    carteira = _posicao(Carteira(Config()), preco_medio=70.0)
    _, d = _rodar([_s("bitcoin", _caindo())], "cruzamento_medias", carteira,
                  ciclo=50, governador={"pausar_compras": True})
    assert _acoes(d, "venda")


def test_reserva_e_guarda_de_crash():
    # Crash in progress: signal on closes, live price 10% under the
    # last close — no entry into the fall.
    carteira, d = _rodar([_s("bitcoin", [100.0] * 25 + [110.0], atual=99.0)],
                         "rompimento_donchian")
    assert not _acoes(d, "compra")
    # Reserve: many simultaneous breakouts can never spend the 20%.
    series = [_s(f"moeda{i}", [100.0] * 25 + [110.0]) for i in range(20)]
    carteira, d = _rodar(series, "rompimento_donchian")
    assert carteira.caixa_usd >= 2_000 - 0.01
    assert len(carteira.posicoes) == 10  # 10 x 8% = the 80% envelope


def test_nascimento_registrado_no_primeiro_ciclo():
    _, d = _rodar([_s("bitcoin", [100.0] * 30)], "rsi_reversao", ciclo=1)
    nasc = [x for x in d if "sleeve born" in x["motivo"]]
    assert len(nasc) == 1 and nasc[0]["quando"] == AGORA
    assert "rsi_reversao-v1" in nasc[0]["motivo"]
    _, d = _rodar([_s("bitcoin", [100.0] * 30)], "rsi_reversao", ciclo=2)
    assert not [x for x in d if "sleeve born" in x["motivo"]]


def test_demo_nascimento_em_copia_sem_tocar_existentes(tmp_path):
    """The live caller, on a synthetic copy: new sleeves are born by
    code with US$ 10,000 and a birth row; an existing wallet's files
    stay byte-for-byte identical."""
    from simulador.main import _rodar_uma_tese

    existente = tmp_path / "state" / "estado.json"
    existente.parent.mkdir(parents=True)
    existente.write_text(json.dumps(
        {"caixa_usd": 9_500.0, "posicoes": {"bitcoin": {"qtd": 0.01,
                                                        "preco_medio": 90_000.0}},
         "ciclos": 305, "trades": 11}), encoding="utf-8")
    antes = existente.read_bytes()
    series = _mercado_misto()
    for nome in SLEEVES_TORNEIO:
        base = tmp_path / "state" / "sleeves" / nome
        _rodar_uma_tese(series, Config(), base / "estado.json",
                        base / "historico.csv", base / "evolucao.csv",
                        nome, {}, AGORA)
        estado = json.loads((base / "estado.json").read_text(encoding="utf-8"))
        assert estado["ciclos"] == 1, nome
        assert estado["caixa_usd"] <= 10_000.0, nome
        historico = (base / "historico.csv").read_text(encoding="utf-8")
        assert "sleeve born" in historico and AGORA in historico, nome
        assert (base / "evolucao.csv").exists(), nome
        # Second cycle continues the same wallet, never rebirths it.
        _rodar_uma_tese(series, Config(), base / "estado.json",
                        base / "historico.csv", base / "evolucao.csv",
                        nome, {}, "2026-12-17T16:00:00+00:00")
        estado = json.loads((base / "estado.json").read_text(encoding="utf-8"))
        assert estado["ciclos"] == 2, nome
        assert (base / "historico.csv").read_text(
            encoding="utf-8").count("sleeve born") == 1, nome
    assert existente.read_bytes() == antes
