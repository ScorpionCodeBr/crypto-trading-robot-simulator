"""Adversarial hunt 2026-12-18: offline backtest/validation/metrics
and third-party price parsers. Every case was executed against the
base first; the comments carry what the base actually did."""
import pytest

from simulador.backtest import rodar_backtest, rodar_walk_forward
from simulador.data import (SeriePrecos, _fechamentos_e_atual,
                            _separar_candle_aberto, gerar_dados_sinteticos)
from simulador.metricas import calcular_metricas, cagr_pct, sharpe, sortino
from simulador.validacao import (ParametrosValidacao,
                                 config_custos_estressados,
                                 detectar_lookahead, folds_purgados,
                                 monte_carlo_trades, pbo_simplificado,
                                 retornos_fechados_das_decisoes,
                                 walk_forward_rolante)

NAN = float("nan")
DIA = 86_400_000
up = lambda n: [100.0 * 1.01 ** i for i in range(n)]  # noqa: E731


def test_unequal_series_refused_not_start_aligned():
    # Base: the 40-day coin was paired with the other's FIRST 40 days
    # and the recent 50 days vanished, reporting a normal backtest.
    with pytest.raises(ValueError, match="different lengths"):
        rodar_backtest([SeriePrecos("bitcoin", up(90)),
                        SeriePrecos("ethereum", up(90)[50:])])


def test_duplicate_short_empty_and_corrupt_series_refused():
    # Base: duplicate collapsed in the price dict; 20 days reported
    # 0.0% for a run that never happened; NaN/zero crashed deep in
    # statistics/the engine; True scored as a US$ 1 price.
    casos = [[SeriePrecos("bitcoin", up(60)), SeriePrecos("bitcoin", up(60))],
             [SeriePrecos("bitcoin", up(20))], [],
             [SeriePrecos("bitcoin", up(40) + [NAN] + up(19))],
             [SeriePrecos("bitcoin", [100.0] * 40 + [0.0] + [100.0] * 19)],
             [SeriePrecos("bitcoin", [True] * 60)]]
    for caso in casos:
        with pytest.raises(ValueError):
            rodar_backtest(caso)


def test_walk_forward_empty_test_and_bad_pct_refused():
    # Base: 0.99 on 40 days left an empty test at 0.0%; 1.5 IndexError.
    for pct in (0.99, 1.5, 0.0, NAN):
        with pytest.raises(ValueError):
            rodar_walk_forward([SeriePrecos("bitcoin", up(40))],
                               treino_pct=pct)


def test_constant_regime_is_not_overfitting():
    # Base: +1%/day for 400 days, buy-and-hold, nothing fitted, was
    # flagged overfitting because 249 train days compound more than
    # 120 test days. The warning compares 30-day equivalents now.
    r = rodar_walk_forward([SeriePrecos("bitcoin", up(400))],
                           variante="buy_and_hold")
    assert r["aviso_overfitting"] is False
    assert r["retorno_treino_30d_pct"] > r["retorno_teste_30d_pct"] > 0


def test_metrics_undefined_is_none_and_nan_refused():
    # Base: an always-rising curve got Sortino 0.0 ("bad"), exact
    # constant growth Sharpe 0.0, negative final value crashed CAGR
    # with a complex root, NaN crashed inside statistics.
    assert sortino([100.0, 110.0, 119.0, 133.0]) is None
    assert sortino([100.0, 100.0, 100.0]) == 0.0
    assert sharpe([100.0, 110.0, 121.0]) is None
    assert cagr_pct([100.0] + [50.0] * 400 + [-10.0], 401) is None
    with pytest.raises(ValueError):
        calcular_metricas([100.0, NAN, 120.0])


def test_lookahead_check_cannot_pass_vacuously():
    # Base: a function openly reading the last close passed with the
    # cut past the end or fator=1.0; zero decisions also "passed".
    cheat = lambda ss: [{"dia": 10, "moeda": "b", "acao": "compra",  # noqa: E731
                         "preco": ss[0].precos[-1], "valor_usd": 1}]
    s = [SeriePrecos("bitcoin", [100.0 + i for i in range(60)])]
    for corte, fator in ((999, 3.0), (59, 3.0), (30, 1.0), (-1, 3.0)):
        with pytest.raises(ValueError):
            detectar_lookahead(cheat, s, dia_corte=corte, fator=fator)
    r = detectar_lookahead(lambda ss: [], s, dia_corte=30)
    assert r["lookahead_detectado"] is None
    assert detectar_lookahead(cheat, s, dia_corte=30)["lookahead_detectado"]


def test_overlapping_windows_do_not_manufacture_a_sample():
    # Base: passo_dias=1 recounted 26 closed trades as 496 and
    # declared the sample sufficient; passo_dias=0 silently meant 30.
    s = gerar_dados_sinteticos(
        ["bitcoin", "ethereum", "solana", "cardano", "chainlink"],
        dias=121, seed=7)
    r = walk_forward_rolante(s, passo_dias=1)
    assert r["trades_fechados_total"] >= 30
    assert r["amostra"].startswith("INCONCLUSIVE SAMPLE")
    with pytest.raises(ValueError):
        walk_forward_rolante(s, passo_dias=0)


def test_nan_and_inverting_inputs_refused_in_diagnostics():
    # Base: NaN PBO 0.0%, NaN Monte Carlo all -100%, negative fraction
    # inverted every trade, negative fees minted money, a negative
    # embargo trained inside the test window.
    with pytest.raises(ValueError):
        pbo_simplificado({"a": [NAN] * 6, "b": [1.0] * 6, "c": [0.0] * 6})
    with pytest.raises(ValueError):
        monte_carlo_trades([NAN] * 20, simulacoes=10)
    with pytest.raises(ValueError):
        monte_carlo_trades([0.1] * 20, fracao_capital_por_trade=-0.04,
                           simulacoes=10)
    with pytest.raises(ValueError):
        config_custos_estressados(fator=-2.0)
    with pytest.raises(ValueError):
        folds_purgados([{"dia_entrada": i * 10, "dia_saida": i * 10 + 5}
                        for i in range(8)], 2,
                       ParametrosValidacao(embargo_dias=-100))


def test_recorded_decisions_corruption_and_flip_refused():
    # Base: NaN entry -> NaN return downstream; a short over an open
    # long silently erased the long from the sample.
    with pytest.raises(ValueError):
        retornos_fechados_das_decisoes([
            {"acao": "compra", "moeda": "b", "preco": NAN, "valor_usd": 100},
            {"acao": "venda", "moeda": "b", "preco": 110.0}])
    with pytest.raises(ValueError, match="opposite"):
        retornos_fechados_das_decisoes([
            {"acao": "compra", "moeda": "b", "preco": 100.0, "valor_usd": 100},
            {"acao": "short", "moeda": "b", "preco": 90.0, "valor_usd": 100},
            {"acao": "venda", "moeda": "b", "preco": 80.0}])


def test_fallback_close_is_latest_point_not_list_order():
    # Base: unsorted answer made the 11.0 morning point the close.
    fechados, _ = _fechamentos_e_atual(
        [[0, 10.0], [DIA // 2, 20.0], [1000, 11.0], [DIA, 30.0]],
        agora_ms=2 * DIA)
    assert fechados == [20.0, 30.0]
    with pytest.raises(ValueError):
        _fechamentos_e_atual([[0, NAN]], agora_ms=2 * DIA)


def test_klines_out_of_order_duplicate_short_nan_refused():
    # Base: duplicate day at 999 became the last close; a short
    # candle crashed the cycle with IndexError; "NaN" flowed in.
    v = lambda d, c: [d * DIA, 0, 0, 0, str(c), 0, (d + 1) * DIA - 1]  # noqa: E731
    for velas in ([v(1, 20), v(0, 10), v(0, 999)], [[0, 1]], [v(0, "NaN")],
                  [v(0, -5)]):
        with pytest.raises(ValueError):
            _separar_candle_aberto(velas, agora_ms=3 * DIA)


def test_valid_parser_inputs_unchanged():
    # Equivalence guard for the live path (passes on the base too):
    # sorted klines/points parse exactly as before.
    v = lambda d, c: [d * DIA, 0, 0, 0, str(c), 0, (d + 1) * DIA - 1]  # noqa: E731
    assert _separar_candle_aberto(
        [v(0, 100.12345), v(1, 101.0), v(2, 999.0)],
        agora_ms=2 * DIA + DIA // 2) == ([100.1235, 101.0], 999.0)
    pontos = [[d * DIA + h * 3_600_000, 100.0 + d + h / 100]
              for d in range(4) for h in range(24)]
    assert _fechamentos_e_atual(pontos, 3 * DIA + 12 * 3_600_000) == (
        [100.23, 101.23, 102.23], 103.23)
