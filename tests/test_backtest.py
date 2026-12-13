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
