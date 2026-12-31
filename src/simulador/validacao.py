"""Honest validation toolkit — auxiliary diagnostics, never gate evidence.

Everything in this module looks at the PAST. A backtest, however
carefully sliced, cannot manufacture the live evidence the gate
requires (PORTAO.md, P1: >=30 live days and >=30 closed live trades,
beating the rulers in the same window). So every result produced here
carries ``ROTULO_AUXILIAR`` and ``evidencia_p1=False``, and nothing
here can approve a thesis, swap a thesis, or retune a parameter.
Its only jobs are to make self-deception harder:

- **Rolling segments** (walk-forward in the only sense available
  here): the theses have FROZEN parameters — nothing is fitted on a
  train slice — so a classic train/test walk-forward would be theatre.
  What is real is running the same frozen engine on consecutive,
  non-overlapping test windows, each scored only from closes before
  the window, and reporting how many windows were negative and how
  thin each window's sample is.
- **Purged folds with embargo** for labelled trades (entry day, exit
  day): a trade whose holding period overlaps the test fold, or sits
  inside the embargo after it, is removed from training. Applicable
  when someone one day fits something on trades; today it is the
  correct splitter kept ready and tested, not a claim that fitting
  happens.
- **Monte Carlo of the closed-trade sequence**: bootstrap (resample
  with replacement — "what if the same kind of trades happened
  again") and permutation (same trades, shuffled order — sequence /
  drawdown risk). Both ignore correlation between coins, cash
  constraints and regime change, and say so in the result.
- **Stressed costs** (default 2x every fee/slippage rate) and a
  **pessimistic shadow** fill provision (extra spread + slippage on
  every trade), run through the same live engine.
- **No-lookahead detector**: metamorphic test — multiply every price
  after a cut day by a large factor; any decision on or before the
  cut that changes was peeking at the future. Also strips the open
  day's live price (``preco_atual``) so validation only ever sees
  CLOSED candles.
- **Simplified PBO**: combinatorial selection disappointment across
  segments (pick the best variant in-sample, check whether it lands
  below the median out-of-sample). With a handful of segments this
  number is unstable; below the declared floors it refuses to answer
  instead of faking precision.

Parameters are ours, declared in ``ParametrosValidacao`` with their
reasons — no ready-made numbers imported from any paper. Fictitious
money only; this module reads series and results, it never touches
live state.
"""
from __future__ import annotations

import itertools
import math
import random
import statistics
from dataclasses import dataclass, replace
from datetime import datetime, timezone

from .backtest import rodar_backtest
from .config import Config
from .data import SeriePrecos
from .scoring import pontuar

ROTULO_AUXILIAR = (
    "AUXILIARY DIAGNOSTIC (past data): not P1 evidence, cannot approve "
    "or swap a thesis, cannot retune parameters. Live time is the only "
    "evidence the gate accepts."
)

_AQUECIMENTO_DIAS = 31  # the engine needs 31 closed days to score

# Declared work ceilings (2026-12-18, SPEED.md). No ceiling is not
# "fast", it is unbounded: each of these refused nothing and simply
# ran for as long as the input said. Every ceiling REFUSES
# explicitly -- nothing is silently truncated, subsampled or
# approximated -- and each is far above this project's real use
# (121-day snapshots, 3 rolling segments, tens of closed trades,
# 4 folds), so a refusal means the input left the diagnostic's
# honest range, not that a real run was cut short.
#
# - PBO enumerates every half-split: C(16,8)=12,870 splits x 20
#   variants measured 21s on a shared VM, C(20,10)=184,756 did not
#   finish in 60s, and two years of 30-day segments (n=24) is
#   2.7M splits. The ceiling is on splits x variants, the actual
#   work; above it the answer is a refusal naming the fix (fewer,
#   longer segments), never a sampled number wearing the same name.
# - Monte Carlo work is simulations x trades: the default 2,000 x
#   2,000 closed trades still fits (years of this simulator), while
#   2,000 x 5,000 did not finish in 60s shared.
# - Purged folds rescan every trade per fold; 100,000 folds over
#   1,000 trades did not finish in 30s and means nothing anyway --
#   more folds than trades, or over 1,000 folds, is refused.
MAX_TRABALHO_PBO = 400_000        # half-splits x variants
MAX_TRABALHO_MONTE_CARLO = 4_000_000  # simulations x closed trades
MAX_FOLDS = 1_000


@dataclass(frozen=True)
class ParametrosValidacao:
    """Declared, calibrated to this simulator — not copied thresholds.

    - ``min_trades_fechados=30``: the same floor the gate already uses
      for a live judgement (PORTAO.md). A diagnostic sample thinner
      than the live floor is labelled insufficient, never averaged
      into confidence.
    - ``min_trades_monte_carlo=10``: below this a bootstrap distribution
      is a reshuffle of anecdotes; the function refuses.
    - ``janela_teste_dias=30``: our recorded snapshots hold 121 daily
      closes (90 tradable days after warm-up); 30-day non-overlapping
      windows give 3 independent segments per snapshot — few, and the
      report says few, instead of overlapping windows pretending to
      be many samples.
    - ``embargo_dias=7``: the score's longest fast input is 7-day
      momentum, so a label within 7 days after a test fold still
      shares score inputs with it.
    - ``fator_custos_estressados=2.0``: doubling every rate covers a
      worse fee tier plus slippage twice the provision; 5x is offered
      in sensitivity runs as the absurd bound.
    - Pessimistic shadow: we have NO order-book data, so spread is a
      declared provision, not a measurement: 0.20% full spread
      (10 bp paid per side — deliberately wide for liquid coins,
      plausible for the thinner altcoins in the list) plus 0.30%
      extra slippage per trade for gaps and hourly cadence. Total
      +0.40% per trade on top of the base 0.15% long cost.
    - ``min_segmentos_pbo=4`` / ``min_variantes_pbo=3``: below that,
      selection disappointment has no resolution at all.
    """

    min_trades_fechados: int = 30
    min_trades_monte_carlo: int = 10
    janela_teste_dias: int = 30
    embargo_dias: int = 7
    fator_custos_estressados: float = 2.0
    shadow_spread_pct: float = 0.0020
    shadow_slippage_extra_pct: float = 0.0030
    min_segmentos_pbo: int = 4
    min_variantes_pbo: int = 3


PARAMETROS = ParametrosValidacao()


def _exigir_finitos(valores, nome: str) -> None:
    # Measured 2026-12-18: NaN segment returns made the PBO report a
    # serene 0.0% (NaN never lands below a median) and NaN trades made
    # every Monte Carlo percentile -100%. Corrupt input must be named,
    # never averaged into a diagnostic.
    if any(isinstance(v, bool) or not isinstance(v, (int, float))
           or not math.isfinite(v) for v in valores):
        raise ValueError(f"non-finite/non-numeric value in {nome}")


def _rotular(resultado: dict) -> dict:
    resultado["rotulo"] = ROTULO_AUXILIAR
    resultado["evidencia_p1"] = False
    resultado["pode_trocar_tese"] = False
    return resultado


def somente_candles_fechados(series: list[SeriePrecos]) -> list[SeriePrecos]:
    """Copy of the series with the open day's live price removed.

    ``SeriePrecos.precos`` are closed daily closes by contract and
    ``preco_atual`` is the still-open day. Validation must never see
    the open candle — not for scoring, not for execution — so it is
    stripped here rather than trusted away.
    """
    return [SeriePrecos(s.moeda, list(s.precos), fonte=s.fonte,
                        preco_atual=None) for s in series]


def amostra_suficiente(trades_fechados: int,
                       params: ParametrosValidacao = PARAMETROS) -> dict:
    ok = trades_fechados >= params.min_trades_fechados
    return _rotular({
        "trades_fechados": trades_fechados,
        "minimo": params.min_trades_fechados,
        "suficiente": ok,
        "leitura": ("sample reaches the declared floor (still only a "
                    "diagnostic)" if ok else
                    f"INSUFFICIENT SAMPLE: {trades_fechados} closed trades "
                    f"< {params.min_trades_fechados}; any average over this "
                    "is anecdote, not evidence"),
    })


# ---------------------------------------------------------------- segments

def walk_forward_rolante(series: list[SeriePrecos], variante: str = "controle",
                         config: Config | None = None,
                         params: ParametrosValidacao = PARAMETROS,
                         passo_dias: int | None = None) -> dict:
    """Frozen engine on consecutive test windows (see module docstring).

    Each window ``[a, b)`` is run as ``precos[a-31:b]`` through the
    public backtest, so scoring sees exactly the 31 closed days before
    the window and nothing after any decision day. Windows do not
    overlap unless the caller forces a smaller ``passo_dias`` — and
    then the result flags them as correlated.
    """
    series = somente_candles_fechados(series)
    config = config or Config()
    if not series:
        return _rotular({"variante": variante, "segmentos": [],
                         "num_segmentos": 0,
                         "leitura": "REFUSED: no series, no segments"})
    dias = min(len(s.precos) for s in series)
    janela = params.janela_teste_dias
    passo = janela if passo_dias is None else passo_dias
    if janela < 1 or passo < 1:
        # A negative step walked the window backwards through the
        # backtest until a slice crashed somewhere unrelated
        # (measured 2026-12-18); refuse the parameter by name.
        raise ValueError(f"janela_teste_dias and passo_dias must be "
                         f">= 1, got janela={janela}, passo={passo}")
    segmentos = []
    inicio = _AQUECIMENTO_DIAS
    while inicio + janela <= dias:
        fim = inicio + janela
        fatia = [SeriePrecos(s.moeda, s.precos[inicio - _AQUECIMENTO_DIAS:fim],
                             fonte=s.fonte) for s in series]
        r = rodar_backtest(fatia, config, variante=variante)
        segmentos.append({
            "inicio_dia": inicio, "fim_dia": fim,
            "retorno_pct": r["retorno_pct"],
            "drawdown_max_pct": r["drawdown_max_pct"],
            "trades": r["num_trades"],
            "trades_fechados": r["trades_fechados"],
            "taxas_usd": r["taxas_total_usd"],
            "amostra_suficiente": (
                r["trades_fechados"] >= params.min_trades_fechados),
        })
        inicio += passo
    retornos = [s["retorno_pct"] for s in segmentos]
    fechados = sum(s["trades_fechados"] for s in segmentos)
    return _rotular({
        "variante": variante,
        "metodo": ("rolling non-overlapping segments of the FROZEN engine; "
                   "nothing is fitted, so there is no train slice to leak"
                   if passo >= janela else
                   "OVERLAPPING rolling segments — correlated windows, "
                   "do not count them as independent samples"),
        "segmentos": segmentos,
        "num_segmentos": len(segmentos),
        "segmentos_positivos": sum(1 for r in retornos if r > 0),
        "segmentos_negativos": sum(1 for r in retornos if r < 0),
        "retorno_mediano_pct": (round(statistics.median(retornos), 2)
                                if retornos else None),
        "pior_segmento_pct": min(retornos) if retornos else None,
        "trades_fechados_total": fechados,
        # Measured 2026-12-18: with passo_dias=1 the same 26 closed
        # trades were counted in 61 overlapping windows as 496 and
        # the sample was declared sufficient. A sum over overlapping
        # windows is not a sample size, in either direction.
        "amostra": (amostra_suficiente(fechados, params)["leitura"]
                    if passo >= janela else
                    "INCONCLUSIVE SAMPLE: overlapping windows recount "
                    "the same closed trades, so trades_fechados_total "
                    "is not a sample size; run non-overlapping windows "
                    "for the floor check"),
        "limites": ("daily closes only (intra-day stops fire at the close); "
                    "survivor universe of coins still listed when recorded; "
                    "few segments per snapshot"),
    })


def folds_purgados(trades: list[dict], num_folds: int = 4,
                   params: ParametrosValidacao = PARAMETROS) -> list[dict]:
    """Purged K-fold with embargo over labelled trades.

    ``trades`` items need ``dia_entrada`` and ``dia_saida``. Folds are
    chronological blocks of the timeline. For each test fold, training
    keeps only trades that END before the fold starts, or START at
    least ``embargo_dias`` after the fold ends — a holding period that
    touches the test window shares prices with it and is purged.
    """
    if isinstance(num_folds, bool) or not isinstance(num_folds, int) \
            or num_folds < 2:
        raise ValueError("num_folds must be an integer >= 2")
    if params.embargo_dias < 0:
        # A negative embargo reads training trades INTO the test
        # window -- the exact leak this splitter exists to prevent.
        raise ValueError(f"embargo_dias must be >= 0, got "
                         f"{params.embargo_dias}")
    for t in trades:
        _exigir_finitos([t["dia_entrada"], t["dia_saida"]], "trade days")
        if t["dia_saida"] < t["dia_entrada"]:
            raise ValueError(f"trade exits before it enters: {t}")
    if not trades:
        return []
    if num_folds > min(MAX_FOLDS, len(trades)):
        raise ValueError(
            f"num_folds={num_folds} above the declared ceiling "
            f"(min({MAX_FOLDS}, {len(trades)} trades)); folds thinner "
            f"than one trade judge nothing and the rescan is unbounded")
    lo = min(t["dia_entrada"] for t in trades)
    hi = max(t["dia_saida"] for t in trades)
    largura = max(1, (hi - lo + 1) / num_folds)
    folds = []
    for k in range(num_folds):
        a = lo + k * largura
        b = hi + 1 if k == num_folds - 1 else lo + (k + 1) * largura
        teste = [t for t in trades if a <= t["dia_entrada"] < b]
        ids_teste = {id(t) for t in teste}
        treino, purgados = [], 0
        for t in trades:
            if id(t) in ids_teste:
                continue
            if t["dia_saida"] < a or t["dia_entrada"] >= b + params.embargo_dias:
                treino.append(t)
            else:
                purgados += 1
        folds.append({"fold": k, "inicio_dia": a, "fim_dia": b,
                      "teste": teste, "treino": treino,
                      "purgados": purgados,
                      "embargo_dias": params.embargo_dias})
    return folds


# ---------------------------------------------------------------- lookahead

_EPOCA = datetime(2000, 1, 1, tzinfo=timezone.utc)


def decisoes_do_motor(series: list[SeriePrecos],
                      variante: str = "controle",
                      config: Config | None = None) -> list[dict]:
    """Backtest decisions with the decision day made explicit."""
    r = rodar_backtest(somente_candles_fechados(series), config or Config(),
                       variante=variante)
    saida = []
    for d in r["decisoes"]:
        quando = datetime.fromisoformat(d["quando"])
        saida.append({"dia": (quando - _EPOCA).days, "moeda": d["moeda"],
                      "acao": d["acao"], "preco": d["preco"],
                      "valor_usd": d["valor_usd"]})
    return saida


def detectar_lookahead(executar, series: list[SeriePrecos], dia_corte: int,
                       fator: float = 3.0) -> dict:
    """Metamorphic no-lookahead test for any ``series -> decisions`` fn.

    Prices AFTER ``dia_corte`` are multiplied by ``fator`` (and the open
    candle is poisoned too). Decisions on or before the cut must be
    bit-for-bit the same; if one changes, the function used the future.
    """
    if not series:
        raise ValueError("lookahead check with no series")
    if (isinstance(fator, bool) or not isinstance(fator, (int, float))
            or not math.isfinite(fator) or fator <= 0 or fator == 1.0):
        raise ValueError(f"fator must be finite, positive and != 1, "
                         f"got {fator!r}; poisoning by 1.0 poisons nothing")
    dias = min(len(x.precos) for x in series)
    if isinstance(dia_corte, bool) or not isinstance(dia_corte, int) \
            or not 0 <= dia_corte < dias - 1:
        # Measured 2026-12-18: a cut at/after the last day (or fator
        # 1.0) poisoned no future price and a function openly reading
        # the last close passed as "no lookahead detected".
        raise ValueError(
            f"dia_corte={dia_corte!r} leaves no future to poison in "
            f"{dias} days; a vacuous check must not pass as a clean one")
    base = [d for d in executar(series) if d["dia"] <= dia_corte]
    envenenadas = []
    for s in series:
        precos = [p if i <= dia_corte else round(p * fator, 8)
                  for i, p in enumerate(s.precos)]
        envenenadas.append(SeriePrecos(s.moeda, precos, fonte=s.fonte,
                                       preco_atual=999999.0))
    depois = [d for d in executar(envenenadas) if d["dia"] <= dia_corte]
    if not base and not depois:
        return _rotular({
            "dia_corte": dia_corte, "fator": fator,
            "decisoes_ate_o_corte": 0, "lookahead_detectado": None,
            "primeira_divergencia": None,
            "leitura": ("INCONCLUSIVE: no decision on or before the cut, "
                        "so nothing was checked; move the cut or use a "
                        "series the engine actually trades")})
    detectado = base != depois
    primeira = None
    if detectado:
        for x, y in itertools.zip_longest(base, depois):
            if x != y:
                primeira = {"original": x, "com_futuro_envenenado": y}
                break
    return _rotular({
        "dia_corte": dia_corte, "fator": fator,
        "decisoes_ate_o_corte": len(base),
        "lookahead_detectado": detectado,
        "primeira_divergencia": primeira,
        "leitura": ("LOOKAHEAD: a decision before the cut changed when only "
                    "the future changed" if detectado else
                    "no lookahead detected at this cut (one cut is a check, "
                    "not a proof for every day)"),
    })


# ---------------------------------------------------------------- costs

def config_custos_estressados(config: Config | None = None,
                              fator: float = PARAMETROS.fator_custos_estressados
                              ) -> Config:
    """Every fee/slippage rate multiplied by ``fator``; rules untouched."""
    if (isinstance(fator, bool) or not isinstance(fator, (int, float))
            or not math.isfinite(fator) or fator < 0):
        raise ValueError(f"cost fator must be finite and >= 0, got "
                         f"{fator!r}; negative fees mint money per trade")
    c = config or Config()
    return replace(c, taxa_spot_pct=c.taxa_spot_pct * fator,
                   taxa_futures_pct=c.taxa_futures_pct * fator,
                   slippage_pct=c.slippage_pct * fator,
                   gas_usd=c.gas_usd * fator)


def config_shadow_pessimista(config: Config | None = None,
                             params: ParametrosValidacao = PARAMETROS) -> Config:
    """Base fees + declared adverse-fill provision on every trade.

    Half the spread is paid per side; extra slippage covers gaps at
    hourly cadence. It is a provision, not a book measurement — we
    record no order book, and inventing maker fills would be fiction
    inside fiction.
    """
    _exigir_finitos([params.shadow_spread_pct,
                     params.shadow_slippage_extra_pct], "shadow provision")
    if params.shadow_spread_pct < 0 or params.shadow_slippage_extra_pct < 0:
        raise ValueError("shadow spread/slippage provisions must be >= 0")
    c = config or Config()
    extra = params.shadow_spread_pct / 2 + params.shadow_slippage_extra_pct
    return replace(c, slippage_pct=c.slippage_pct + extra)


def sensibilidade_custos(series: list[SeriePrecos], variante: str = "controle",
                         config: Config | None = None,
                         fatores: tuple = (1.0, 2.0, 5.0),
                         params: ParametrosValidacao = PARAMETROS) -> dict:
    """Same engine, same data, base / stressed / pessimistic-shadow costs."""
    series = somente_candles_fechados(series)
    config = config or Config()
    cenarios = {}
    for f in fatores:
        cfg = config if f == 1.0 else config_custos_estressados(config, f)
        r = rodar_backtest(series, cfg, variante=variante)
        cenarios[f"custos_{f:g}x"] = {
            "retorno_pct": r["retorno_pct"], "taxas_usd": r["taxas_total_usd"],
            "trades": r["num_trades"], "trades_fechados": r["trades_fechados"],
            "drawdown_max_pct": r["drawdown_max_pct"]}
    r = rodar_backtest(series, config_shadow_pessimista(config, params),
                       variante=variante)
    cenarios["shadow_pessimista"] = {
        "retorno_pct": r["retorno_pct"], "taxas_usd": r["taxas_total_usd"],
        "trades": r["num_trades"], "trades_fechados": r["trades_fechados"],
        "drawdown_max_pct": r["drawdown_max_pct"],
        "provisao_extra_por_trade_pct": round(
            (params.shadow_spread_pct / 2
             + params.shadow_slippage_extra_pct) * 100, 3)}
    base = cenarios.get("custos_1x", {})
    return _rotular({
        "variante": variante, "cenarios": cenarios,
        "sobrevive_2x": (cenarios["custos_2x"]["retorno_pct"] > 0
                         if "custos_2x" in cenarios else None),
        "leitura": ("a result that only exists at 1x costs is a fee "
                    "assumption, not an edge; decisions may also change "
                    "slightly with cash, which is part of the stress"),
        "amostra": amostra_suficiente(base.get("trades_fechados", 0),
                                      params)["leitura"],
    })


# ---------------------------------------------------------------- Monte Carlo

def _percentil(ordenados: list[float], q: float) -> float:
    i = min(len(ordenados) - 1, max(0, round(q * (len(ordenados) - 1))))
    return round(ordenados[i], 2)


def _curva_de_trades(retornos: list[float], fracao: float) -> tuple[float, float]:
    valor, pico, pior = 1.0, 1.0, 0.0
    for r in retornos:
        valor *= max(0.0, 1.0 + fracao * r)
        pico = max(pico, valor)
        pior = max(pior, (pico - valor) / pico if pico else 0.0)
    return (valor - 1.0) * 100, pior * 100


def monte_carlo_trades(retornos_fechados: list[float],
                       fracao_capital_por_trade: float = 0.04,
                       simulacoes: int = 2000, seed: int = 20261217,
                       params: ParametrosValidacao = PARAMETROS) -> dict:
    """Bootstrap + permutation of closed-trade returns (fractions, e.g.
    0.10 = +10% on the position). ``fracao_capital_por_trade`` defaults
    to the live 4% slice. Deterministic for a given seed.

    Declared blindness: trades are treated as independent and
    sequential — in reality 20 coins crash together, cash is shared,
    and regimes change. Read the bad percentiles as a FLOOR on how bad
    it can get, not a forecast.
    """
    if isinstance(simulacoes, bool) or not isinstance(simulacoes, int) \
            or simulacoes < 1:
        raise ValueError(f"simulacoes must be an integer >= 1, got {simulacoes!r}")
    _exigir_finitos(retornos_fechados, "closed-trade returns")
    if (isinstance(fracao_capital_por_trade, bool)
            or not isinstance(fracao_capital_por_trade, (int, float))
            or not math.isfinite(fracao_capital_por_trade)
            or not 0.0 < fracao_capital_por_trade <= 1.0):
        raise ValueError(f"fracao_capital_por_trade must be in (0, 1], "
                         f"got {fracao_capital_por_trade!r}; a negative "
                         f"fraction inverts every trade's sign")
    n = len(retornos_fechados)
    if simulacoes * n > MAX_TRABALHO_MONTE_CARLO:
        return _rotular({
            "trades_fechados": n, "simulacoes": 0, "resultado": None,
            "leitura": (f"REFUSED: {simulacoes} simulations x {n} trades "
                        f"above the declared work ceiling "
                        f"({MAX_TRABALHO_MONTE_CARLO}); ask for fewer "
                        f"simulations -- nothing was truncated or "
                        f"subsampled in silence")})
    if n < params.min_trades_monte_carlo:
        return _rotular({
            "trades_fechados": n, "simulacoes": 0, "resultado": None,
            "leitura": (f"REFUSED: {n} closed trades < "
                        f"{params.min_trades_monte_carlo}; a distribution "
                        "over anecdotes would be fake precision")})
    rng = random.Random(seed)
    boot_ret, boot_dd, perm_dd = [], [], []
    for _ in range(simulacoes):
        amostra = [retornos_fechados[rng.randrange(n)] for _ in range(n)]
        r, dd = _curva_de_trades(amostra, fracao_capital_por_trade)
        boot_ret.append(r)
        boot_dd.append(dd)
        embaralhados = list(retornos_fechados)
        rng.shuffle(embaralhados)
        perm_dd.append(_curva_de_trades(embaralhados,
                                        fracao_capital_por_trade)[1])
    boot_ret.sort(); boot_dd.sort(); perm_dd.sort()
    return _rotular({
        "trades_fechados": n, "simulacoes": simulacoes, "seed": seed,
        "fracao_capital_por_trade": fracao_capital_por_trade,
        "amostra": amostra_suficiente(n, params)["leitura"],
        "bootstrap_retorno_pct": {
            "p5": _percentil(boot_ret, .05), "p25": _percentil(boot_ret, .25),
            "mediana": _percentil(boot_ret, .5),
            "p75": _percentil(boot_ret, .75), "p95": _percentil(boot_ret, .95),
            "prob_negativo_pct": round(
                sum(1 for r in boot_ret if r < 0) / simulacoes * 100, 1)},
        "bootstrap_drawdown_pct": {"mediana": _percentil(boot_dd, .5),
                                   "p95": _percentil(boot_dd, .95)},
        "permutacao_drawdown_pct": {"mediana": _percentil(perm_dd, .5),
                                    "p95": _percentil(perm_dd, .95),
                                    "pior": round(perm_dd[-1], 2)},
        "limites": ("independent sequential CLOSED trades assumed; "
                    "correlation, shared cash, regime change and the "
                    "mark-to-market of positions still open ignored — "
                    "measured 2026-12-17 on a recorded snapshot, the "
                    "bootstrap drawdown p95 was about half the actual "
                    "curve drawdown. Bad tails are understated"),
    })


# ---------------------------------------------------------------- PBO-lite

def pbo_simplificado(retornos_por_variante: dict[str, list[float]],
                     params: ParametrosValidacao = PARAMETROS) -> dict:
    """Selection disappointment across segments (declared PBO equivalent).

    For every way to split the segments in half, pick the variant with
    the best mean return in-sample and check whether it lands below
    the median out-of-sample. This is the combinatorial idea behind
    PBO with mean segment return instead of Sharpe and very few
    segments — a smoke alarm for "we picked the winner of the past",
    NOT a precise probability. Below the floors it refuses.
    """
    for nome, valores in retornos_por_variante.items():
        _exigir_finitos(valores, f"segment returns of {nome}")
    variantes = sorted(retornos_por_variante)
    comprimentos = {len(v) for v in retornos_por_variante.values()}
    if len(comprimentos) > 1:
        raise ValueError("every variant needs the same number of segments")
    n = comprimentos.pop() if comprimentos else 0
    if n < params.min_segmentos_pbo or len(variantes) < params.min_variantes_pbo:
        return _rotular({
            "pbo_pct": None, "segmentos": n, "variantes": len(variantes),
            "leitura": (f"REFUSED: {n} segments / {len(variantes)} variants "
                        f"below the floors ({params.min_segmentos_pbo}/"
                        f"{params.min_variantes_pbo}); a PBO here would be "
                        "a coin flip wearing a lab coat")})
    metade = n // 2
    combinacoes = math.comb(n, metade)
    if combinacoes * len(variantes) > MAX_TRABALHO_PBO:
        return _rotular({
            "pbo_pct": None, "segmentos": n, "variantes": len(variantes),
            "combinacoes": combinacoes,
            "leitura": (f"REFUSED: {combinacoes} half-splits x "
                        f"{len(variantes)} variants above the declared "
                        f"work ceiling ({MAX_TRABALHO_PBO}); enumeration "
                        f"grows exponentially in segments, so use fewer, "
                        f"longer segments -- a sampled split set would be "
                        f"a different diagnostic and is not faked here")})
    decepcoes = total = 0
    for dentro in itertools.combinations(range(n), metade):
        fora = [i for i in range(n) if i not in dentro]
        media_in = {v: statistics.mean(retornos_por_variante[v][i]
                                       for i in dentro) for v in variantes}
        escolhida = max(variantes, key=lambda v: media_in[v])
        media_out = {v: statistics.mean(retornos_por_variante[v][i]
                                        for i in fora) for v in variantes}
        mediana = statistics.median(media_out.values())
        total += 1
        if media_out[escolhida] < mediana:
            decepcoes += 1
    return _rotular({
        "pbo_pct": round(decepcoes / total * 100, 1),
        "combinacoes": total, "segmentos": n, "variantes": len(variantes),
        "leitura": ("share of splits where the in-sample winner landed "
                    "below the out-of-sample median; ~50% = selection was "
                    "noise. Few segments => unstable; no threshold here "
                    "approves anything"),
    })


def retornos_fechados_das_decisoes(decisoes: list[dict]) -> list[dict]:
    """Closed-trade price returns reconstructed from recorded decisions.

    Tracks the weighted entry per coin (the theses do not pyramid; the
    DCA ruler does, hence weighted). A ``venda`` closes whatever is
    open — long or short — and the return is the price move only,
    exactly as the backtest win rate measures it; fees live in the
    cost ruler, not hidden inside the return. A sell with no tracked
    entry (history started mid-position) is skipped, never guessed.
    """
    abertas: dict[str, dict] = {}
    fechados = []
    for d in decisoes:
        acao, moeda, preco = d.get("acao"), d.get("moeda"), d.get("preco")
        if acao not in ("compra", "short", "venda") or moeda is None:
            continue
        # Measured 2026-12-18: a NaN entry price produced a NaN closed
        # return (poisoning Monte Carlo/Kelly downstream) and a
        # negative price a -210% "return". Recorded corruption is
        # named, never reconstructed into a trade.
        _exigir_finitos([preco], f"recorded {acao} price of {moeda}")
        if preco <= 0:
            raise ValueError(f"recorded {acao} of {moeda} at price {preco}")
        if d.get("valor_usd") is not None:
            _exigir_finitos([d["valor_usd"]], f"recorded {acao} value")
        if acao in ("compra", "short"):
            sinal = 1 if acao == "compra" else -1
            qtd = abs(float(d.get("valor_usd", 0.0))) / preco or 1.0
            atual = abertas.get(moeda)
            if atual and atual["sinal"] == sinal:
                total = atual["qtd"] + qtd
                atual["preco_medio"] = (
                    atual["preco_medio"] * atual["qtd"] + preco * qtd) / total
                atual["qtd"] = total
            elif atual:
                # A short over an open long (or the reverse) with no
                # closing sell: the old code silently overwrote the
                # open position and its trade vanished from the sample.
                raise ValueError(
                    f"{moeda}: {acao} over an open opposite position "
                    f"with no closing venda; the recorded history is "
                    f"inconsistent and no return is guessed from it")
            else:
                abertas[moeda] = {"sinal": sinal, "preco_medio": preco,
                                  "qtd": qtd, "quando": d.get("quando", "")}
        elif acao == "venda" and moeda in abertas:
            pos = abertas.pop(moeda)
            entrada = pos["preco_medio"]
            retorno = ((preco - entrada) / entrada if pos["sinal"] > 0
                       else (entrada - preco) / entrada)
            fechados.append({"moeda": moeda, "retorno": round(retorno, 6),
                             "preco_entrada": entrada, "preco_saida": preco,
                             "quando_entrada": pos["quando"],
                             "quando_saida": d.get("quando", ""),
                             "short": pos["sinal"] < 0})
    return fechados


# ---------------------------------------------------------------- predictive signal study (descriptive, never a gate)

def _resumo_sinais_futuros(amostras: list[dict], taxa_lado: float) -> dict:
    """Summarise forward outcomes after a signal, net of round-trip costs."""
    if not amostras:
        return {
            "observacoes": 0, "ativos": 0,
            "retorno_bruto_medio_pct": None,
            "retorno_bruto_mediano_pct": None,
            "retorno_liquido_medio_pct": None,
            "retorno_liquido_mediano_pct": None,
            "acerto_liquido_pct": None, "p05_liquido_pct": None,
            "p95_liquido_pct": None,
        }
    brutos = [float(x["retorno_bruto"]) for x in amostras]
    liquidos = [(1.0 - taxa_lado) * (1.0 + r) * (1.0 - taxa_lado) - 1.0
                for r in brutos]
    _exigir_finitos(brutos, "forward gross returns")
    _exigir_finitos(liquidos, "forward net returns")
    ordenados = sorted(liquidos)
    return {
        "observacoes": len(amostras),
        "ativos": len({x["moeda"] for x in amostras}),
        "retorno_bruto_medio_pct": round(statistics.mean(brutos) * 100, 3),
        "retorno_bruto_mediano_pct": round(statistics.median(brutos) * 100, 3),
        "retorno_liquido_medio_pct": round(statistics.mean(liquidos) * 100, 3),
        "retorno_liquido_mediano_pct": round(statistics.median(liquidos) * 100, 3),
        "acerto_liquido_pct": round(
            sum(1 for r in liquidos if r > 0) / len(liquidos) * 100, 2),
        "p05_liquido_pct": round(ordenados[round((len(ordenados)-1)*0.05)] * 100, 3),
        "p95_liquido_pct": round(ordenados[round((len(ordenados)-1)*0.95)] * 100, 3),
    }


def avaliar_sinais_futuros(
    series: list[SeriePrecos],
    config: Config | None = None,
    horizontes: tuple[int, ...] = (1, 3, 7, 14),
    min_observacoes: int = 30,
) -> dict:
    """Measure realised returns AFTER signals; descriptive only, never a gate.

    Signal features use closed closes through day t. The entry proxy is the
    next daily close (t+1), and the exit is t+1+h. This avoids pretending
    we could trade at close t after learning that close. Each asset is
    sampled every h days to reduce serial overlap; assets remain correlated.

    This is not a portfolio backtest: cash constraints, stops, intraday
    OHLC, book depth, market impact and actual fills are not modelled.
    Configured proportional spot fee + slippage is charged on both sides.
    Fixed gas is refused because it is not a common proportional cost.
    """
    series = somente_candles_fechados(series)
    config = config or Config()
    if not isinstance(series, (list, tuple)) or not series:
        raise ValueError("forward signal study requires at least one price series")
    if not isinstance(horizontes, (list, tuple)) or not horizontes:
        raise ValueError("horizons must be a non-empty tuple/list of positive integers")
    if (isinstance(min_observacoes, bool) or not isinstance(min_observacoes, int)
            or min_observacoes < 1):
        raise ValueError("min_observations must be a positive integer")
    hs = []
    for h in horizontes:
        if isinstance(h, bool) or not isinstance(h, int) or h < 1:
            raise ValueError(f"invalid forward horizon {h!r}; expected a positive integer")
        hs.append(h)
    if len(set(hs)) != len(hs):
        raise ValueError(f"duplicate forward horizons: {hs}")
    moedas = [getattr(s, "moeda", None) for s in series]
    if any(not isinstance(m, str) or not m.strip() for m in moedas):
        raise ValueError("every price series must have a non-empty coin name")
    if len(set(moedas)) != len(moedas):
        raise ValueError(f"duplicate coin series in forward study: {moedas}")
    tamanhos = {s.moeda: len(s.precos) for s in series}
    if len(set(tamanhos.values())) != 1:
        raise ValueError(
            f"series with different lengths {tamanhos}; unequal histories cannot "
            "be aligned honestly from daily arrays")
    dias = next(iter(tamanhos.values()))
    if dias < 32 + max(hs):
        raise ValueError(
            f"{dias} daily closes are insufficient: need at least "
            f"{32 + max(hs)} for scoring warm-up, delayed entry and forward horizon")
    fontes = {getattr(s, "fonte", "desconhecida") for s in series}
    if len(fontes) > 1:
        raise ValueError(f"mixed price sources {sorted(map(str, fontes))}; use one source")
    if config.gas_usd != 0:
        raise ValueError("fixed gas is not modelled by this percentage diagnostic")
    taxa_lado = config.taxa_pct("long")
    if not math.isfinite(taxa_lado) or taxa_lado < 0 or taxa_lado >= 1:
        raise ValueError("spot fee + slippage must be finite and in [0, 100%)")
    for s in series:
        if not isinstance(s.precos, (list, tuple)):
            raise ValueError(f"{s.moeda}: daily closes must be a list/tuple")
        _exigir_finitos(s.precos, f"daily closes of {s.moeda}")
        if any(p <= 0 for p in s.precos):
            raise ValueError(f"{s.moeda}: every daily close must be positive")

    from .agente import VARIANTES
    score_minimo = float(VARIANTES["controle"]["score_compra"])
    momentum_minimo_pct = float(config.ganho_minimo_pct * 100.0)
    resultados = {}
    for h in hs:
        todos, controle = [], []
        faixas = {
            "<= -10%": [], "(-10%, -2%]": [], "(-2%, 2%]": [],
            "(2%, 5%]": [], "(5%, 10%]": [], "> 10%": [],
        }
        por_ativo = {}
        for s in series:
            dados_ativo = []
            # Index 30 contains 31 closed closes; entry is t+1, exit is t+1+h.
            for indice in range(30, dias - h - 1, h):
                historico = SeriePrecos(
                    s.moeda, list(s.precos[:indice + 1]),
                    fonte=s.fonte, preco_atual=None)
                sinal = pontuar(historico)
                if "momentum_7d_pct" not in sinal:
                    continue
                momentum = float(sinal["momentum_7d_pct"])
                entrada = float(s.precos[indice + 1])
                saida = float(s.precos[indice + 1 + h])
                bruto = saida / entrada - 1.0
                if not math.isfinite(bruto):
                    raise ValueError(f"{s.moeda}: non-finite forward return at index {indice}")
                linha = {
                    "moeda": s.moeda, "indice_sinal": indice,
                    "score": float(sinal["score"]),
                    "momentum_7d_pct": momentum, "retorno_bruto": bruto,
                }
                todos.append(linha)
                dados_ativo.append(linha)
                if linha["score"] >= score_minimo and momentum >= momentum_minimo_pct:
                    controle.append(linha)
                if momentum <= -10.0:
                    faixas["<= -10%"].append(linha)
                elif momentum <= -2.0:
                    faixas["(-10%, -2%]"].append(linha)
                elif momentum <= 2.0:
                    faixas["(-2%, 2%]"].append(linha)
                elif momentum <= 5.0:
                    faixas["(2%, 5%]"].append(linha)
                elif momentum <= 10.0:
                    faixas["(5%, 10%]"].append(linha)
                else:
                    faixas["> 10%"].append(linha)
            por_ativo[s.moeda] = {
                "observacoes": len(dados_ativo),
                "sinais_controle": sum(
                    1 for x in dados_ativo
                    if x["score"] >= score_minimo
                    and x["momentum_7d_pct"] >= momentum_minimo_pct),
            }
        resumo_todos = _resumo_sinais_futuros(todos, taxa_lado)
        resumo_controle = _resumo_sinais_futuros(controle, taxa_lado)
        resultados[str(h)] = {
            "horizonte_dias": h,
            "todos_os_sinais": resumo_todos,
            "regra_controle": {
                "criterio": (
                    f"score >= {score_minimo:g} and 7-day momentum >= "
                    f"{momentum_minimo_pct:g}%"),
                **resumo_controle,
                "amostra_descritiva_suficiente": (
                    resumo_controle["observacoes"] >= min_observacoes),
            },
            "faixas_momentum": [{
                "faixa_momentum_7d": nome,
                **_resumo_sinais_futuros(linhas, taxa_lado),
            } for nome, linhas in faixas.items()],
            "por_ativo": por_ativo,
        }
    return _rotular({
        "metodo": (
            "signal from closed closes through t; proxy entry at close t+1; "
            "exit at close t+1+h; non-overlapping samples per asset/horizon; "
            "spot proportional fee + slippage on both sides"),
        "periodo_fechamentos_diarios": dias,
        "ativos": list(moedas),
        "fonte_precos": next(iter(fontes)),
        "horizontes": resultados,
        "limites": (
            "descriptive, not a portfolio backtest or forecast; cross-asset "
            "observations remain correlated; multiple horizons and momentum "
            "buckets create multiple comparisons; daily OHLC, stop path, depth "
            "and market impact are unavailable; equal-length arrays do not "
            "prove identical timestamps; survivorship and universe bias may remain"),
    })
