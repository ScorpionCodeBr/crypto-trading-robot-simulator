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
