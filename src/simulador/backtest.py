"""Backtest: runs the strategy day by day on the history.

- `rodar_backtest` — compatible with the previous version: same basic
  return, now with risk metrics and equity curve.
- `rodar_walk_forward` — splits the history into train (70%) and test
  (30%). If the strategy works in training and breaks in testing, it is a
  sign of overfitting: it memorised the past, it did not learn a general rule.

Closed-trade returns are used for the win rate: when the stop
sells a position, that trade's profit/loss is recorded.
"""
from __future__ import annotations

from .config import Config
from .data import SeriePrecos
from .metricas import calcular_metricas
from .portfolio import Carteira
from .scoring import pontuar


def _executar(series: list[SeriePrecos], config: Config, inicio: int, fim: int) -> dict:
    """Runs the strategy from day `inicio` to day `fim` (exclusive)."""
    carteira = Carteira(config=config)
    valor_inicial = config.capital_inicial
    curva = [valor_inicial]
    retornos_trades: list[float] = []

    for dia in range(inicio, fim):
        precos = {s.moeda: s.precos[dia] for s in series}
        carteira.verificar_stop(precos)
        # Re-evaluates every 7 days
        if dia % 7 == 0:
            for s in series:
                parcial = SeriePrecos(s.moeda, s.precos[: dia + 1])
                resultado = pontuar(parcial)
                if resultado["score"] >= config.score_minimo:
                    carteira.comprar(s.moeda, precos[s.moeda], resultado["score"])
        curva.append(carteira.valor_total(precos))

    # Win rate: calculated from sales against the average price recorded
    # on the buy trades. If there is no sale, it stays 0.
    retornos_trades = _retornos_de_vendas(carteira)
    precos_finais = {s.moeda: s.precos[fim - 1] for s in series}
    valor_final = carteira.valor_total(precos_finais)
    metricas = calcular_metricas(curva, retornos_trades)
    return {
        "capital_inicial": valor_inicial,
        "valor_final": valor_final,
        "retorno_pct": metricas["retorno_total_pct"],
        "drawdown_max_pct": metricas["drawdown_maximo_pct"],
        "sharpe": metricas["sharpe"],
        "sortino": metricas["sortino"],
        "win_rate_pct": metricas["win_rate_pct"],
        "cagr_pct": metricas["cagr_pct"],
        "num_trades": len(carteira.trades),
        "posicoes_finais": list(carteira.posicoes.keys()),
        "caixa_final": round(carteira.caixa_usd, 2),
        "trades": carteira.trades,
        "curva_patrimonio": curva,
        "metricas": metricas,
    }


def _retornos_de_vendas(carteira: Carteira) -> list[float]:
    """Return of each sale vs. the last buy of the same coin."""
    retornos: list[float] = []
    ultima_compra: dict[str, float] = {}
    for trade in carteira.trades:
        if trade.tipo == "compra":
            ultima_compra[trade.moeda] = trade.preco
        elif trade.tipo == "venda" and trade.moeda in ultima_compra:
            base = ultima_compra[trade.moeda]
            if base:
                retornos.append((trade.preco - base) / base)
    return retornos


def rodar_backtest(series: list[SeriePrecos], config: Config | None = None) -> dict:
    """Full backtest on the history. Keeps the v0.1 interface."""
    config = config or Config()
    dias = min(len(s.precos) for s in series)
    return _executar(series, config, inicio=31, fim=dias)


def rodar_walk_forward(
    series: list[SeriePrecos],
    config: Config | None = None,
    treino_pct: float = 0.7,
) -> dict:
    """Chronological train/test. The test starts where the train ends,
    using only data up to that day to score (no peeking at the future)."""
    config = config or Config()
    dias = min(len(s.precos) for s in series)
    corte = max(32, round(dias * treino_pct))
    treino = _executar(series, config, inicio=31, fim=corte)
    teste = _executar(series, config, inicio=corte, fim=dias)
    diferenca = round(teste["retorno_pct"] - treino["retorno_pct"], 2)
    return {
        "treino_pct": treino_pct,
        "corte_dia": corte,
        "treino": treino,
        "teste": teste,
        "diferenca_retorno_pct": diferenca,
        # If the test is much worse than the train, suspect overfitting.
        "aviso_overfitting": teste["retorno_pct"] < treino["retorno_pct"] - 10,
    }
