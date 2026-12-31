# The tournament: every live thesis, ruler and criterion

*Portuguese version: [THESES.pt-BR.md](THESES.pt-BR.md). Code:
`src/simulador/agente.py` (the first eleven models) and
`src/simulador/teses_torneio.py` (the nine added 2026-12-17). The gate
that governs all of them is `PORTAO.md`.*

Paper trading only. Every model has its own fictional US$ 10,000
wallet in a dollar stablecoin, pays the same fees (spot taker plus a
slippage provision, single source in `config.py`), keeps a 20%
stablecoin reserve floor, uses no leverage, and opens no new shorts
while funding is unverified (gate P0.3). Nothing here is financial
advice and nothing promises profit. Most theses will probably lose to
the rulers; measuring that honestly is the point.

## Why nine theses were added on 2026-12-17

The first eleven models are mostly one idea — a hand-built 0–100
score — at different thresholds, plus two rulers. That measures
thresholds, not hypotheses, and several sleeves barely trade (the
regime-exit candidate had 0 trades in its first 35 cycles), so their
samples grow too slowly to judge. The nine new sleeves are
structurally different classic hypotheses: breakout, crossover,
mean reversion, relative momentum, volatility sizing, allocation,
regime switching, dip tranches and a trailing exit. The eleven live
models were **not** changed, reordered or restarted: changing them
would break their running sample.

## Separate research sidecar (pre-registered 2026-12-31)

`dual_momentum_risco-v1` is registered in code for an isolated research sample, but deliberately excluded from the ordinary `SLEEVES_TORNEIO` roster and from this document's nine live tournament wallets. It is run only under `state/coorte_dual_momentum/`, with its own single-thesis wallet and same-window buy-and-hold/DCA rulers. Its frozen strategy and criteria are in [DUAL_MOMENTUM_EXPERIMENT.md](DUAL_MOMENTUM_EXPERIMENT.md). It is not part of the original 12-thesis `ROBOT_COHORT.md`, does not count as P1/P2 evidence, and cannot switch the control thesis.

## The eleven original models

| Model | Rule in one line |
|---|---|
| `controle-v2` (main) | Score ≥ 60 buys (7-day momentum ≥ +2%), < 55 sells, +10% take-profit, long only |
| `take_profit-v2` | Same long side, sells < 50, restricted short (suspended in code) |
| `reversao-v1` | Buys score ≤ 35, sells ≥ 65 |
| `entrada_antecipada-v2` | Buys ≥ 75, sells < 50, restricted short (suspended) |
| `so_long-v1` | Buys ≥ 75, sells < 50, never shorts |
| `tese_antiga-v1` | The pre-swap control, frozen as a counterfactual |
| `score_baixo-v1` | Loose entry ≥ 50, sells < 45, +10% take-profit |
| `momentum_forte-v1` | Control plus 7-day momentum ≥ +5% to buy |
| `buy_and_hold-v1` (ruler) | 4% × 20 coins once, never sells, no stop |
| `dca-v1` (ruler) | 0.4% per coin per week, never sells |
| `controle_saida_regime_candidato-v1` | 8% slices, buys only while the median 7-day momentum is ≥ 0, sells all longs when it turns negative |

Their frozen parameters and criteria live in `agente.VARIANTES` and
`PORTAO.md`; three discarded backtest-only candidates also stay in the
code as records and never run live.

## Rules common to the nine new theses

- **Closed candles only.** Signals read closed daily closes; the
  still-open day's price only executes, checks stops and values the
  wallet. A signal can change only when a candle closes — no
  lookahead, no intra-day churn.
- **The data window is 40 daily closes**, because that is what the
  live cycle fetches and widening it would silently change the old
  score's volatility and break the eleven running samples. Every
  indicator therefore needs at most 30 closes. Classic long windows
  (50/200-day averages, 55-day channels, 12-month momentum) are
  honestly out of reach; these are the classic shapes at the largest
  size the data allows.
- **Anti-churn:** a coin sold this cycle is never bought back in the
  same cycle; stops start a cooldown; no buy while the live price is
  more than 7% below the last close (a crash in progress is not an
  entry); weekly theses trade only on their weekly cycle and only
  outside a tolerance band. Repeating a cycle with the same prices
  trades nothing — tested for all nine.
- **Fail closed:** NaN, infinity, a non-positive or missing price
  skips the coin that cycle; a held position is never sold at a
  guessed price. The risk governor pauses new buys after a >10% fall
  from the 24-hour peak; sells and stops never pause.
- **Born by code:** the first cycle of a sleeve starts it from the
  fictional US$ 10,000 and writes a birth row (date, version,
  capital) into its history. No state file is created by hand.
- **Parameters are classic values fixed before the first live
  cycle.** No parameter grid was run. A trade-count diagnostic on the
  five recorded snapshots (below) was run afterwards only to prove
  measurable frequency, and no parameter was changed in response.

## The nine new theses (all `-v1`, long only)

| Thesis | Hypothesis and frozen parameters | What distinguishes it | Judgement floor |
|---|---|---|---|
| `rompimento_donchian` | Buy a 20-day closing high, sell a 10-day closing low; 8% per coin; −12% stop | Pure price breakout; no score, no average, no target | ≥30 days, ≥15 closed, DD ≤20% |
| `cruzamento_medias` | SMA7 vs SMA21 with a 0.5% dead band each way, close above the long average to enter; 6%; −12% stop | Trend state, not a weighted score; hysteresis against whipsaw | ≥30 days, ≥20 closed, DD ≤20% |
| `rsi_reversao` | Simple RSI14 ≤ 30 and close not >25% below SMA21; exit RSI ≥ 55, 14-day time stop, −8% stop; 5% | Oversold with a knife filter and a deadline; the old reversal has neither | ≥30 days, ≥30 closed, DD ≤15% |
| `momentum_top5` | Weekly: hold only the 5 strongest positive 14-day returns, 12% each, US$ 300 band; −12% stop | Relative strength — coins compete; a score lets all 20 pass at once | ≥60 days, ≥20 closed, DD ≤20% |
| `volatilidade_alvo` | Bitcoin only; exposure = 1.2% target daily vol ÷ 20-day realised vol, capped at 80%; weekly, US$ 250 band | No direction signal at all; tests sizing alone | ≥60 days, ≥6 adjustments, DD ≤15% |
| `paridade_risco` | Always 75% invested, inverse-volatility weights, 10% cap per coin, −30%/7-day crash brake; weekly, US$ 150 band | Allocation, not timing; the only always-invested thesis besides the rulers | ≥60 days, ≥8 rebalances, DD ≤25% |
| `caixa_inteligente` | One switch (bitcoin vs its 21-day average, 1% hysteresis, 14-day return) moves an equal basket (3.75% × 20) between invested and 100% cash; −10% intra-day emergency exit | Whole-wallet regime; the regime candidate still picks coins by score | ≥60 days, ≥3 regime flips, DD ≤15% |
| `dca_queda` | Four large-cap coins; equal 4% tranches, at most 4, first ≥10% below the 30-day high, each next 10% lower; +15% exit, −20% thesis stop | Fixed-size dip ladder with a hard cap and a stop — never doubled, not martingale | ≥90 days, ≥6 closed, DD ≤20% |
| `tendencia_trailing` | Enter >2% above SMA21 with positive 7-day return; exit 12% below the highest close since entry or a broken average; 6% | The opposite exit to the fixed +10% take-profit: let winners run | ≥30 days, ≥20 closed, DD ≤20% |

Expected frequencies are declared per thesis in the code. Measured
trade counts on the five recorded 121-day snapshots (90 backtest days
each, daily cycles; the live agent checks stops hourly, so live counts
will differ) — buys/sells per snapshot, and fees:

| Thesis | Buys | Sells | Fees (US$) |
|---|---|---|---|
| `rompimento_donchian` | 17–29 | 17–22 | 41–58 |
| `cruzamento_medias` | 20–44 | 20–37 | 37–68 |
| `rsi_reversao` | 40–84 | 40–79 | 61–115 |
| `momentum_top5` | 18–33 | 21–29 | 66–111 |
| `volatilidade_alvo` | 4–5 | 3–6 | 20–25 |
| `paridade_risco` | 31–36 | 10–14 | 18–22 |
| `caixa_inteligente` | 20–93 | 20–75 | 22–92 |
| `dca_queda` | 9–18 | 2–5 | 8–17 |
| `tendencia_trailing` | 32–50 | 31–47 | 58–81 |

Every thesis trades at a measurable rhythm without fee churn, except
by design the slow ones (`volatilidade_alvo`, `dca_queda`), whose
floors are in events and longer windows instead of closed trades.
These counts prove frequency only; they are not evidence of profit,
the snapshots share one surviving 20-coin universe, and no return
from them was used to pick a parameter.

## How a thesis wins or is discarded

A thesis is judged only after its floor above (live days **and**
sample). Success — eligibility for consideration under `PORTAO.md`,
never an automatic swap and never real money — requires all of:

1. beating buy-and-hold **and** DCA over the **same window from the
   sleeve's own birth**, net of every fee paid and of the hypothetical
   closing fee on open positions;
2. maximum drawdown at or below its registered cap.

Failing any leg after the floor means the thesis is discarded, not
retuned under the same version. A changed rule is a new version with
its own wallet and clock.

Honest limits of the judging itself, registered now:

- The live ruler wallets were born earlier, so their headline returns
  are **not** the comparison. The collector that does the real one
  exists since the 2026-12-17 integration
  (`python -m simulador.julgamento_torneio`,
  `src/simulador/julgamento_torneio.py`): the ruler histories record
  every coin's execution price every cycle, so both rulers are re-run
  through the same live cycle code on that committed price tape, from
  each sleeve's birth row to its latest cycle, net of every fee and of
  the hypothetical closing fee on all three wallets. It gives no
  verdict before the floor, and after the floor only eligibility for
  consideration -- never a winner, never a swap, never P1. Closed
  positions are reconstructed from quantities (a rebalance trim is not
  a closed trade) and a birth instant missing from the tape refuses
  eligibility instead of approximating the window.
- For rebalancing theses a `venda` row can be a partial trim and for
  `caixa_inteligente` a basket burst, so raw sell counts and win
  rates are not closed-trade statistics for them — hence event floors.
- 30–90 days is one or two regimes. Passing a floor makes a thesis
  eligible for consideration, not proven; gate P1/P2 in `PORTAO.md`
  still governs anything beyond paper.
- Twenty models compared at once will produce a lucky winner by
  chance. The pre-registered floors, the two rulers and the drawdown
  caps reduce that; they do not eliminate multiple-comparison luck,
  and the winner's margin must be read with that in mind.

## Rejected candidates, and why

| Candidate | Reason |
|---|---|
| Market making (inventory/spread models) | Maker fills and queue position cannot be simulated from hourly prices; the profit would be invented |
| Funding-rate arbitrage | Funding is not verified and new shorts are suspended (P0.3); any carry would be a made-up number |
| Cross-venue arbitrage | Needs capital, accounts and transfers on several venues; outside a one-feed paper simulator |
| Grid trading | Path-dependent fills between hourly checks are unobserved, spacing must beat ~0.30% round-trip fees, and a capped grid is the dip ladder with a worse exit; uncapped, it is martingale in disguise |
| Martingale / doubling DCA | Unbounded size into a fall; the adopted ladder is equal, capped and stopped |
| Long-only pairs / "market neutral" | True neutrality needs a short leg (suspended); long-only relative strength is already `momentum_top5` |
| Fractional Kelly sizing | Needs a measured edge; none of these theses has one yet, so Kelly would size noise. Revisit only after a thesis passes its floor |
| TWAP/VWAP execution | US$ 10,000 in liquid coins does not move a book; slicing would add fees and complexity |
| Long-window classics (SMA 50/200, 12-month momentum) | The live window is 40 closes and widening it would change the eleven running models; revisit only with a separate data path that leaves them untouched |
| Indicator soups (MACD + bands + volume filters…) | More knobs than sample; each sleeve tests one hypothesis so a failure says something |
