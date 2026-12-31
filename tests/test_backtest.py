from simulador.backtest import rodar_backtest, rodar_walk_forward
from simulador.data import gerar_dados_sinteticos


def test_backtest_mantem_chaves_antigas_e_adiciona_metricas():
    series = gerar_dados_sinteticos(["bitcoin", "ethereum"], dias=90)
    resultado = rodar_backtest(series)
    for chave in ("capital_inicial", "valor_final", "retorno_pct",
                  "drawdown_max_pct", "num_trades", "posicoes_finais", "trades"):
        assert chave in resultado
    for chave in ("sharpe", "sortino", "win_rate_pct", "cagr_pct", "metricas"):
        assert chave in resultado


def test_walk_forward_divide_treino_e_teste():
    series = gerar_dados_sinteticos(["bitcoin", "ethereum"], dias=90)
    wf = rodar_walk_forward(series)
    assert "treino" in wf and "teste" in wf
    assert wf["corte_dia"] == 63  # 70% of 90
    assert isinstance(wf["aviso_overfitting"], bool)
    assert "diferenca_retorno_pct" in wf


def test_backtest_nunca_zera_caixa_nem_fura_reserva():
    # Regression (C2): re-buying open positions weekly drove the
    # backtest cash to US$ 0.00, breaking the 20% reserve. With the
    # cap/reserve enforced in Carteira.comprar, the final cash can
    # never sit below the reserve floor.
    series = gerar_dados_sinteticos(
        ["bitcoin", "ethereum", "solana", "cardano", "chainlink"],
        dias=180, seed=7)
    resultado = rodar_backtest(series)
    assert resultado["caixa_final"] >= 2_000.0


def test_backtest_usa_motor_do_agente_e_e_deterministico():
    # Gate P0.1: same input -> identical output, and the engine is
    # agente.rodar_ciclo (variant rules apply: reversao inverts).
    series = gerar_dados_sinteticos(["bitcoin", "ethereum"], dias=120, seed=3)
    a = rodar_backtest(series, variante="controle")
    b = rodar_backtest(series, variante="controle")
    assert a["motor"].startswith("agente.rodar_ciclo")
    assert a["versao"] == "controle-v2"
    assert a["valor_final"] == b["valor_final"]
    assert a["num_trades"] == b["num_trades"]
    assert a["decisoes"] == b["decisoes"]


def test_backtest_sem_funding_nao_abre_short():
    # Gate P0.3 inside the backtest too: no verified funding, no new
    # shorts — even for a variant allowed to short.
    series = gerar_dados_sinteticos(
        ["bitcoin", "ethereum", "binancecoin", "solana"], dias=180, seed=11)
    resultado = rodar_backtest(series, variante="tese_antiga")
    assert all(d["acao"] != "short" for d in resultado["decisoes"])


def test_comparacao_tres_numeros_mesmo_periodo():
    # Gate P0.4: thesis, buy-and-hold and DCA over the same period,
    # same engine. DCA buys weekly (168 hourly cycles), B&H once.
    from simulador.backtest import rodar_comparacao
    series = gerar_dados_sinteticos(["bitcoin", "ethereum"], dias=120, seed=5)
    comp = rodar_comparacao(series, variante="controle")
    assert comp["periodo_dias"] == 120 - 31
    for chave in ("tese", "buy_and_hold", "dca"):
        assert comp[chave]["capital_inicial"] == 10_000.0
        assert len(comp[chave]["curva_patrimonio"]) == comp["periodo_dias"] + 1
    assert comp["buy_and_hold"]["num_trades"] == 2  # one buy per coin
    # 89 days = 12 weekly DCA buys per coin (days 0,7,...,77)
    assert comp["dca"]["num_trades"] == 2 * 13


def test_backtest_variante_desconhecida_falha():
    import pytest
    series = gerar_dados_sinteticos(["bitcoin"], dias=60)
    with pytest.raises(ValueError):
        rodar_backtest(series, variante="nao_existe")


def test_backtest_atrasado_usa_fechamento_seguinte_sem_vazamento_no_sinal(monkeypatch):
    import simulador.backtest as modulo
    series = gerar_dados_sinteticos(["bitcoin", "ethereum"], dias=90, seed=19)
    original = modulo.rodar_ciclo
    vistos = []

    def observar(parcial, *args, **kwargs):
        vistos.append((
            len(parcial[0].precos),
            parcial[0].precos[-1],
            parcial[0].preco_atual,
        ))
        return original(parcial, *args, **kwargs)

    monkeypatch.setattr(modulo, "rodar_ciclo", observar)
    resultado = modulo.rodar_backtest(series, execucao_atrasada=True)
    assert vistos[0][0] == 31
    assert vistos[0][1] == series[0].precos[30]
    assert vistos[0][2] == series[0].precos[31]
    assert resultado["execucao_atrasada"] is True
    assert "next daily close" in resultado["modelo_execucao"]


def test_comparacao_e_walk_forward_respeitam_o_mesmo_modelo_de_execucao():
    from simulador.backtest import rodar_comparacao
    series = gerar_dados_sinteticos(["bitcoin", "ethereum"], dias=120, seed=23)
    comp = rodar_comparacao(series, execucao_atrasada=True)
    assert comp["tese"]["execucao_atrasada"] is True
    assert comp["buy_and_hold"]["execucao_atrasada"] is True
    assert comp["dca"]["execucao_atrasada"] is True
    wf = rodar_walk_forward(series, execucao_atrasada=True)
    assert wf["execucao_atrasada"] is True
    assert wf["treino"]["execucao_atrasada"] is True
    assert wf["teste"]["execucao_atrasada"] is True


def test_backtest_recusa_tipo_invalido_para_execucao_atrasada():
    import pytest
    series = gerar_dados_sinteticos(["bitcoin"], dias=60)
    with pytest.raises(ValueError, match="must be bool"):
        rodar_backtest(series, execucao_atrasada="yes")
