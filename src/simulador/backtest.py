"""Backtest: roda a estratégia dia a dia no histórico.

- `rodar_backtest` — compatível com a versão anterior: mesmo retorno
  básico, agora com métricas de risco e curva de patrimônio.
- `rodar_walk_forward` — divide o histórico em treino (70%) e teste
  (30%). Se a estratégia funciona no treino e quebra no teste, é sinal
  de overfitting: ela decorou o passado, não aprendeu uma regra geral.

Retornos de trades fechados são usados para o win rate: quando o stop
vende uma posição, o lucro/prejuízo daquele trade é registrado.
"""
from __future__ import annotations

from .config import Config
from .data import SeriePrecos
from .metricas import calcular_metricas
from .portfolio import Carteira
from .scoring import pontuar


def _executar(series: list[SeriePrecos], config: Config, inicio: int, fim: int) -> dict:
    """Roda a estratégia do dia `inicio` até o dia `fim` (exclusivo)."""
    carteira = Carteira(config=config)
    valor_inicial = config.capital_inicial
    curva = [valor_inicial]
    retornos_trades: list[float] = []

    for dia in range(inicio, fim):
        precos = {s.moeda: s.precos[dia] for s in series}
        carteira.verificar_stop(precos)
        # Reavalia a cada 7 dias
        if dia % 7 == 0:
            for s in series:
                parcial = SeriePrecos(s.moeda, s.precos[: dia + 1])
                resultado = pontuar(parcial)
                if resultado["score"] >= config.score_minimo:
                    carteira.comprar(s.moeda, precos[s.moeda], resultado["score"])
        curva.append(carteira.valor_total(precos))

    # Win rate: calcula a partir das vendas com o preço médio registrado
    # nos trades de compra. Se não houver venda, fica 0.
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
    """Retorno de cada venda vs. a última compra da mesma moeda."""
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
    """Backtest completo no histórico. Mantém a interface da v0.1."""
    config = config or Config()
    dias = min(len(s.precos) for s in series)
    return _executar(series, config, inicio=31, fim=dias)


def rodar_walk_forward(
    series: list[SeriePrecos],
    config: Config | None = None,
    treino_pct: float = 0.7,
) -> dict:
    """Treino/teste cronológico. O teste começa onde o treino termina,
    usando só dados até aquele dia para pontuar (sem olhar o futuro)."""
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
        # Se o teste for muito pior que o treino, desconfie de overfitting.
        "aviso_overfitting": teste["retorno_pct"] < treino["retorno_pct"] - 10,
    }
