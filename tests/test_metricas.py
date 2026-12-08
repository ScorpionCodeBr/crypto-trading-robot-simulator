from simulador.metricas import (
    calcular_metricas,
    drawdown_maximo_pct,
    retorno_total_pct,
    sharpe,
    win_rate_pct,
)


def test_retorno_total():
    assert retorno_total_pct([100, 110]) == 10.0
    assert retorno_total_pct([100]) == 0.0


def test_drawdown():
    assert drawdown_maximo_pct([100, 120, 90]) == 25.0
    assert drawdown_maximo_pct([100, 110, 120]) == 0.0


def test_sharpe_zero_sem_variacao():
    assert sharpe([100, 100, 100]) == 0.0


def test_sharpe_positivo_em_alta_constante_com_ruido():
    valores = [100 * (1.01 ** i) for i in range(30)]
    assert sharpe(valores) > 0


def test_win_rate():
    assert win_rate_pct([0.1, -0.05, 0.2]) == 66.67
    # With no closed trade, the value is None — 0% would say they all lost.
    assert win_rate_pct([]) is None


def test_calcular_metricas_tem_todas_as_chaves():
    metricas = calcular_metricas([100, 110, 105, 120], [0.1, -0.05])
    for chave in ("retorno_total_pct", "drawdown_maximo_pct", "sharpe",
                  "sortino", "win_rate_pct", "cagr_pct"):
        assert chave in metricas
