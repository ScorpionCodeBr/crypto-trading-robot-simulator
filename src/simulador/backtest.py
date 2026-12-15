"""Backtest: the SAME engine as the live agent (gate P0.1, PORTAO.md).

Until 2026-12-15 this module was a second, divergent engine: long-only,
weekly re-evaluation, score >= config.score_minimo, no shorts, no
take-profit, no score-sell, no governor, no rulers. Its numbers could
not be compared with the live agent's, and headline results produced
by it were not reproducible from the live rules (adversarial review
2026-12-09). That engine is gone.

Now every backtest day runs `agente.rodar_ciclo` — the exact cycle
function the 24/7 agent runs — on the price series truncated at that
day's close (no peeking at the future), with the same thesis variant,
the same fees, the same risk governor (judged on the backtest's own
value history, as the live governor is judged on evolucao.csv) and
the same funding rule (no verified funding => no new shorts, P0.3).

Cadence, stated honestly: the live agent cycles hourly, scoring closed
daily closes only and executing at the open day's live price
(P0.2); the backtest cycles once per daily close, at a fixed hour,
scoring up to that day's (finished) close and executing at it.
The cycle NUMBER still advances 24 per day, so time-based rules keep
their live meaning: the 3-cycle post-stop cooldown expires within the
day (as it does live), and the DCA ruler buys every 168 cycles =
weekly. What the backtest cannot see is intra-day price movement —
it only has daily closes, so a stop that would have fired mid-day
fires at that day's close instead. That is a data limit, not a rule
difference.

- `rodar_backtest` — one thesis variant over the history.
- `rodar_comparacao` — the three-number report (gate P0.4): the thesis
  and the buy-and-hold and DCA rulers over the SAME period, from the
  same command, same engine, same fees.
- `rodar_walk_forward` — train (70%) / test (30%) split of the same
  engine. If the strategy works in training and breaks in testing, it
  is a sign of overfitting: it memorised the past, it did not learn a
  general rule.

Closed-trade returns (for the win rate) are measured against the
position's average entry price at the moment of closing, net of the
price move only; fees are reported separately in `taxas_total_usd`.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .agente import VARIANTES, rodar_ciclo
from .config import Config
from .data import SeriePrecos
from .governador import avaliar_governador
from .metricas import calcular_metricas
from .portfolio import Carteira, Trade
from .portao import MARCA_PNL_SHORT_PROVISORIO

# Fixed synthetic epoch for backtest timestamps: deterministic output
# for deterministic input (reproducibility is the whole point, P0.1).
_EPOCA = datetime(2000, 1, 1, tzinfo=timezone.utc)
_ACOES_TRADE = ("compra", "venda", "short")


def _executar(series: list[SeriePrecos], config: Config, inicio: int,
              fim: int, variante: str = "controle") -> dict:
    """Runs `variante` from day `inicio` to day `fim` (exclusive),
    one live-engine cycle per daily close."""
    if variante not in VARIANTES:
        raise ValueError(
            f"unknown variant {variante!r}; known: {sorted(VARIANTES)}")
    carteira = Carteira(config=config)
    valor_inicial = config.capital_inicial
    curva = [valor_inicial]
    pontos: list[tuple[datetime, float]] = []
    decisoes: list[dict] = []
    retornos_fechados: list[float] = []

    for dia in range(inicio, fim):
        parcial = [SeriePrecos(s.moeda, s.precos[: dia + 1], fonte=s.fonte)
                   for s in series]
        precos = {s.moeda: s.precos[dia] for s in series}
        agora_dt = _EPOCA + timedelta(days=dia)
        # Governor judged exactly as live: value history before the
        # cycle, current value at today's prices. Rulers ignore it
        # inside rodar_ciclo, as they do live.
        governador = avaliar_governador(
            pontos, carteira.valor_total(precos), agora_dt, config)
        posicoes_antes = {m: dict(p) for m, p in carteira.posicoes.items()}
        ciclo = (dia - inicio) * 24 + 1  # hour index: see module docstring
        do_dia = rodar_ciclo(
            parcial, carteira, config,
            agora=agora_dt.isoformat(), funding_rates=None,
            variante=variante, ciclo=ciclo, governador=governador)
        for d in do_dia:
            if d["acao"] == "venda" and d["moeda"] in posicoes_antes:
                entrada = posicoes_antes[d["moeda"]]["preco_medio"]
                if entrada:
                    if posicoes_antes[d["moeda"]]["qtd"] < 0:
                        retornos_fechados.append(
                            (entrada - d["preco"]) / entrada)
                    else:
                        retornos_fechados.append(
                            (d["preco"] - entrada) / entrada)
        decisoes.extend(do_dia)
        valor = carteira.valor_total(precos)
        curva.append(valor)
        pontos.append((agora_dt, valor))

    precos_finais = {s.moeda: s.precos[fim - 1] for s in series}
    valor_final = carteira.valor_total(precos_finais)
    metricas = calcular_metricas(curva, retornos_fechados)
    trades = [
        Trade(d["moeda"], d["acao"], d["preco"], d["valor_usd"], d["motivo"])
        for d in decisoes if d["acao"] in _ACOES_TRADE
    ]
    # Gate P0.3: if any short opened, the return/final value contain
    # short P&L with no funding term — flag it and carry the mark.
    # (Today new shorts are suspended, so this stays False; the flag
    # is what keeps a future shorting variant honest automatically.)
    pnl_short_provisorio = any(d["acao"] == "short" for d in decisoes)
    return {
        "variante": variante,
        "versao": VARIANTES[variante].get("versao", variante),
        "motor": "agente.rodar_ciclo (same as live)",
        # Gate P0.2: which source each coin's prices came from, so a
        # headline number names its provenance ("desconhecida" when
        # the recorded data does not say).
        "fontes_preco": {s.moeda: s.fonte for s in series},
        "capital_inicial": valor_inicial,
        "valor_final": valor_final,
        "retorno_pct": metricas["retorno_total_pct"],
        "drawdown_max_pct": metricas["drawdown_maximo_pct"],
        "sharpe": metricas["sharpe"],
        "sortino": metricas["sortino"],
        "win_rate_pct": metricas["win_rate_pct"],
        "cagr_pct": metricas["cagr_pct"],
        "num_trades": len(trades),
        "trades_fechados": len(retornos_fechados),
        "taxas_total_usd": round(
            sum(d["taxas_usd"] for d in decisoes
                if d["acao"] in _ACOES_TRADE), 2),
        "pnl_short_provisorio": pnl_short_provisorio,
        "marca_pnl_short": (MARCA_PNL_SHORT_PROVISORIO
                            if pnl_short_provisorio else ""),
        "posicoes_finais": list(carteira.posicoes.keys()),
        "caixa_final": round(carteira.caixa_usd, 2),
        "trades": trades,
        "decisoes": decisoes,
        "curva_patrimonio": curva,
        "metricas": metricas,
    }


def rodar_backtest(series: list[SeriePrecos], config: Config | None = None,
                   variante: str = "controle") -> dict:
    """Full backtest of one thesis variant on the history, live engine."""
    config = config or Config()
    dias = min(len(s.precos) for s in series)
    return _executar(series, config, inicio=31, fim=dias, variante=variante)


def rodar_comparacao(series: list[SeriePrecos], config: Config | None = None,
                     variante: str = "controle") -> dict:
    """The three-number report (gate P0.4): thesis vs buy-and-hold vs
    DCA, same period, same engine, same fees, one command.

    DCA method (documented, as P0.4 requires): buys 0.4% of the initial
    capital in every coin once a week (every 168 hourly cycles),
    never sells, same 20% stablecoin reserve floor — see
    agente.DCA_PCT_POR_MOEDA / DCA_CICLOS_ENTRE_COMPRAS. Buy-and-hold:
    buys max_por_moeda_pct of capital in every coin once, never sells.
    """
    config = config or Config()
    dias = min(len(s.precos) for s in series)
    return {
        "periodo_dias": dias - 31,
        "tese": _executar(series, config, 31, dias, variante),
        "buy_and_hold": _executar(series, config, 31, dias, "buy_and_hold"),
        "dca": _executar(series, config, 31, dias, "dca"),
    }


def rodar_walk_forward(
    series: list[SeriePrecos],
    config: Config | None = None,
    treino_pct: float = 0.7,
    variante: str = "controle",
) -> dict:
    """Chronological train/test on the live engine. The test starts
    where the train ends, using only data up to that day to score
    (no peeking at the future)."""
    config = config or Config()
    dias = min(len(s.precos) for s in series)
    corte = max(32, round(dias * treino_pct))
    treino = _executar(series, config, inicio=31, fim=corte, variante=variante)
    teste = _executar(series, config, inicio=corte, fim=dias, variante=variante)
    diferenca = round(teste["retorno_pct"] - treino["retorno_pct"], 2)
    return {
        "variante": variante,
        "treino_pct": treino_pct,
        "corte_dia": corte,
        "treino": treino,
        "teste": teste,
        "diferenca_retorno_pct": diferenca,
        "pnl_short_provisorio": bool(
            treino["pnl_short_provisorio"]
            or teste["pnl_short_provisorio"]),
        "marca_pnl_short": (MARCA_PNL_SHORT_PROVISORIO
                            if (treino["pnl_short_provisorio"]
                                or teste["pnl_short_provisorio"]) else ""),
        # If the test is much worse than the train, suspect overfitting.
        "aviso_overfitting": teste["retorno_pct"] < treino["retorno_pct"] - 10,
    }
