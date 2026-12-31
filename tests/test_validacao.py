"""Honest validation: diagnostics must refuse thin samples, detect
lookahead, stress costs — and never claim to be P1 evidence."""
from dataclasses import replace

import pytest

from simulador.config import Config
from simulador.data import SeriePrecos, gerar_dados_sinteticos
from simulador.validacao import (
    amostra_suficiente, config_custos_estressados,
    config_shadow_pessimista, decisoes_do_motor, detectar_lookahead,
    folds_purgados, monte_carlo_trades, pbo_simplificado,
    sensibilidade_custos, somente_candles_fechados, walk_forward_rolante,
    avaliar_sinais_futuros,
)

MOEDAS = ["bitcoin", "ethereum", "solana"]


def _series(dias=121):
    return gerar_dados_sinteticos(MOEDAS, dias=dias, seed=7)


def test_tudo_rotulado_auxiliar_nunca_p1():
    for r in (amostra_suficiente(3),
              monte_carlo_trades([0.05] * 3),
              pbo_simplificado({"a": [1.0], "b": [2.0]}),
              walk_forward_rolante(_series(), "buy_and_hold")):
        assert r["evidencia_p1"] is False
        assert r["pode_trocar_tese"] is False
        assert "AUXILIARY" in r["rotulo"]


def test_amostra_minima():
    assert amostra_suficiente(29)["suficiente"] is False
    assert amostra_suficiente(30)["suficiente"] is True
    assert "INSUFFICIENT" in amostra_suficiente(0)["leitura"]


def test_candle_aberto_removido():
    series = [SeriePrecos("bitcoin", [100.0] * 40, preco_atual=999999.0)]
    limpas = somente_candles_fechados(series)
    assert limpas[0].preco_atual is None
    assert series[0].preco_atual == 999999.0  # input untouched


def test_motor_real_sem_lookahead():
    series = _series(90)
    r = detectar_lookahead(
        lambda s: decisoes_do_motor(s, "controle"), series, dia_corte=60)
    assert r["lookahead_detectado"] is False
    assert r["decisoes_ate_o_corte"] > 0


def test_lookahead_detectado_em_funcao_trapaceira():
    # A cheat that decides on day 40 using the LAST price of the series.
    def trapaceira(series):
        return [{"dia": 40, "moeda": s.moeda,
                 "acao": "compra" if s.precos[-1] > s.precos[40] else "parado",
                 "preco": s.precos[40], "valor_usd": 400.0} for s in series]
    r = detectar_lookahead(trapaceira, _series(90), dia_corte=60, fator=5.0)
    assert r["lookahead_detectado"] is True
    assert r["primeira_divergencia"] is not None


def test_lookahead_pelo_candle_aberto_tambem_detectado():
    def usa_candle_aberto(series):
        return [{"dia": 40, "moeda": s.moeda, "acao": "compra",
                 "preco": s.preco_atual or s.precos[40],
                 "valor_usd": 1.0} for s in series]
    r = detectar_lookahead(usa_candle_aberto, _series(90), dia_corte=60)
    assert r["lookahead_detectado"] is True


def test_rolante_segmentos_nao_sobrepostos():
    r = walk_forward_rolante(_series(121), "buy_and_hold")
    assert r["num_segmentos"] == 3  # 31-61, 61-91, 91-121
    inicios = [s["inicio_dia"] for s in r["segmentos"]]
    assert inicios == [31, 61, 91]
    assert "non-overlapping" in r["metodo"]
    # Buy-and-hold closes nothing: sample must be called insufficient.
    assert "INSUFFICIENT" in r["amostra"]


def test_rolante_sobreposto_declarado_correlacionado():
    r = walk_forward_rolante(_series(121), "buy_and_hold", passo_dias=10)
    assert "OVERLAPPING" in r["metodo"]


def test_folds_purgados_com_embargo():
    trades = [{"dia_entrada": d, "dia_saida": d + 20, "id": d}
              for d in range(0, 100, 10)]
    folds = folds_purgados(trades, num_folds=4)
    assert len(folds) == 4
    for f in folds:
        for t in f["treino"]:
            # Training never touches the test window or its embargo.
            assert t["dia_saida"] < f["inicio_dia"] or \
                t["dia_entrada"] >= f["fim_dia"] + f["embargo_dias"]
    assert sum(f["purgados"] for f in folds) > 0
    with pytest.raises(ValueError):
        folds_purgados([{"dia_entrada": 10, "dia_saida": 5}])


def test_custos_2x_exatos_e_regras_intactas():
    c = Config()
    s = config_custos_estressados(c, 2.0)
    assert s.taxa_spot_pct == c.taxa_spot_pct * 2
    assert s.taxa_futures_pct == c.taxa_futures_pct * 2
    assert s.slippage_pct == c.slippage_pct * 2
    assert s.custo_trade(400.0) == round(c.custo_trade(400.0) * 2, 2)
    assert s.max_por_moeda_pct == c.max_por_moeda_pct
    assert s.stop_loss_pct == c.stop_loss_pct
    assert c.taxa_spot_pct == 0.001  # original untouched


def test_sensibilidade_2x_paga_mais_taxa_e_shadow_pior_que_base():
    r = sensibilidade_custos(_series(121), "buy_and_hold")
    base, dobro = r["cenarios"]["custos_1x"], r["cenarios"]["custos_2x"]
    assert dobro["taxas_usd"] == pytest.approx(base["taxas_usd"] * 2, abs=0.05)
    assert dobro["retorno_pct"] <= base["retorno_pct"]
    sombra = r["cenarios"]["shadow_pessimista"]
    assert sombra["taxas_usd"] > base["taxas_usd"]
    assert sombra["provisao_extra_por_trade_pct"] == 0.4
    assert r["evidencia_p1"] is False


def test_shadow_pessimista_provisao_declarada():
    c = Config()
    s = config_shadow_pessimista(c)
    assert s.slippage_pct == pytest.approx(c.slippage_pct + 0.004)
    assert s.taxa_spot_pct == c.taxa_spot_pct


def test_monte_carlo_recusa_amostra_fina_e_eh_deterministico():
    assert monte_carlo_trades([0.1, -0.05])["resultado"] is None
    retornos = [0.10, -0.15, 0.05, 0.08, -0.04] * 8
    a = monte_carlo_trades(retornos, simulacoes=500)
    b = monte_carlo_trades(retornos, simulacoes=500)
    assert a == b  # same seed, same numbers
    boot = a["bootstrap_retorno_pct"]
    assert boot["p5"] <= boot["mediana"] <= boot["p95"]
    assert a["permutacao_drawdown_pct"]["pior"] >= \
        a["permutacao_drawdown_pct"]["mediana"]
    assert "understated" in a["limites"]


def test_monte_carlo_tudo_perda_nao_inventa_ganho():
    r = monte_carlo_trades([-0.10] * 30, simulacoes=200)
    assert r["bootstrap_retorno_pct"]["p95"] < 0
    assert r["bootstrap_retorno_pct"]["prob_negativo_pct"] == 100.0


def test_pbo_recusa_poucos_segmentos_e_mede_decepcao():
    assert pbo_simplificado({"a": [1, 2], "b": [0, 0],
                             "c": [0, 0]})["pbo_pct"] is None
    # 'a' always best everywhere: selection never disappoints.
    r = pbo_simplificado({"a": [5.0] * 6, "b": [1.0] * 6, "c": [0.0] * 6})
    assert r["pbo_pct"] == 0.0
    # Winner flips by half: picking the past winner disappoints often.
    r = pbo_simplificado({"a": [9, 9, 9, -9, -9, -9],
                          "b": [-9, -9, -9, 9, 9, 9],
                          "c": [0.0] * 6})
    assert r["pbo_pct"] > 0
    with pytest.raises(ValueError):
        pbo_simplificado({"a": [1, 2, 3], "b": [1, 2]})


def test_config_estressada_nao_liga_shorts():
    # Adversarial: cost stress must never flip the funding gate.
    assert config_custos_estressados(Config(), 2).funding_verificado is False
    assert config_shadow_pessimista(Config()).funding_verificado is False
    assert replace(Config(), funding_verificado=True).funding_verificado


def test_retornos_fechados_reconstruidos_sem_chutar():
    from simulador.validacao import retornos_fechados_das_decisoes
    decisoes = [
        {"acao": "venda", "moeda": "orfa", "preco": 10.0, "valor_usd": 1.0},
        {"acao": "compra", "moeda": "a", "preco": 100.0, "valor_usd": 400.0},
        {"acao": "venda", "moeda": "a", "preco": 110.0, "valor_usd": 440.0},
        {"acao": "short", "moeda": "b", "preco": 100.0, "valor_usd": 800.0},
        {"acao": "venda", "moeda": "b", "preco": 90.0, "valor_usd": 80.0},
    ]
    fechados = retornos_fechados_das_decisoes(decisoes)
    assert [f["retorno"] for f in fechados] == [0.10, 0.10]
    assert fechados[1]["short"] is True


def test_estudo_forward_mede_resultado_depois_do_sinal_e_desconta_ida_e_volta():
    prices = [100.0 * (1.01 ** i) for i in range(100)]
    s = SeriePrecos("bitcoin", prices, fonte="sintetico")
    r = avaliar_sinais_futuros([s], horizontes=(1, 7))
    assert r["evidencia_p1"] is False
    assert r["pode_trocar_tese"] is False
    one_day = r["horizontes"]["1"]
    assert one_day["todos_os_sinais"]["observacoes"] > 30
    assert one_day["regra_controle"]["observacoes"] > 0
    assert one_day["regra_controle"]["retorno_liquido_medio_pct"] > 0
    assert one_day["regra_controle"]["acerto_liquido_pct"] == 100.0
    assert "proxy entry at close t+1" in r["metodo"]


def test_estudo_forward_nao_usa_preco_aberto_no_sinal_ou_no_resultado():
    prices = [100.0 * (1.005 ** i) for i in range(90)]
    normal = SeriePrecos("bitcoin", prices, fonte="sintetico")
    with_live = SeriePrecos("bitcoin", prices, fonte="sintetico",
                            preco_atual=1_000_000_000.0)
    assert (
        avaliar_sinais_futuros([normal], horizontes=(1, 3))
        == avaliar_sinais_futuros([with_live], horizontes=(1, 3))
    )


def test_estudo_forward_separa_faixas_e_expoe_comparacoes_multiplas():
    prices = [100.0 * (1.003 ** i) for i in range(100)]
    r = avaliar_sinais_futuros([
        SeriePrecos("bitcoin", prices, fonte="sintetico"),
        SeriePrecos("ethereum", [100.0 * (1.002 ** i) for i in range(100)],
                    fonte="sintetico"),
    ], horizontes=(1,))
    bloco = r["horizontes"]["1"]
    total_faixas = sum(x["observacoes"] for x in bloco["faixas_momentum"])
    assert total_faixas == bloco["todos_os_sinais"]["observacoes"]
    assert bloco["regra_controle"]["criterio"].startswith("score >= ")
    assert "multiple comparisons" in r["limites"]


def test_estudo_forward_recusa_fontes_mistas_series_desalinhadas_e_custo_fixo():
    a = SeriePrecos("bitcoin", [100.0 + i for i in range(80)], fonte="binance")
    b = SeriePrecos("ethereum", [100.0 + i for i in range(79)], fonte="coingecko")
    with pytest.raises(ValueError, match="different lengths"):
        avaliar_sinais_futuros([a, b], horizontes=(1,))
    b = SeriePrecos("ethereum", [100.0 + i for i in range(80)], fonte="coingecko")
    with pytest.raises(ValueError, match="mixed price sources"):
        avaliar_sinais_futuros([a, b], horizontes=(1,))
    with pytest.raises(ValueError, match="fixed gas"):
        avaliar_sinais_futuros([a], Config(gas_usd=1.0), horizontes=(1,))


def test_estudo_forward_recusa_horizonte_duplicado_e_historico_curto():
    s = SeriePrecos("bitcoin", [100.0 + i for i in range(40)], fonte="sintetico")
    with pytest.raises(ValueError, match="duplicate forward horizons"):
        avaliar_sinais_futuros([s], horizontes=(1, 1))
    with pytest.raises(ValueError, match="insufficient"):
        avaliar_sinais_futuros([s], horizontes=(14,))
