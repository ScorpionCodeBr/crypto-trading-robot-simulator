# Simulated robot cohort — pre-registration (2026-12-18)

Written **before the first live cycle**, by the owner's dated order of
2026-12-18: every useful thesis of the simulator operating simulated
through the robot path, with a future results report. Fictitious
money only. No key, no account, no real order, no mainnet, new shorts
suspended. **No model has proved anything yet**, and this cohort does
not change that sentence by existing.

## What it is, and what it is not

A **new, separate, dated sample** running beside the live P1 sample,
never instead of it. Each hourly cycle, after the live wallets have
decided, traded and persisted, every cohort wallet runs:

```
intent-first emission (the real decision code, on a planning copy)
  -> per intent, in decision order:
       guard projection -> the thesis's own pre-trade limits, judged
       against the real book at that instant
       -> faithful simulated execution -> ledger entry or refusal
  -> strategy state only from what filled
  -> cycle reconciliation -> one atomic line on the tape
```

- It is **not P1 and not P2**, not testnet, and not evidence that any
  thesis works. It measures what the robot path — intents, limits,
  faithful costs, refusals — does to the same hypotheses.
- It is **not the live switch**. The dated decision of 2026-12-18
  (intent-first only at the next sample, never mid-P1) stands whole;
  `INTENCAO_PRIMEIRO_ATIVO_NO_VIVO` and `ATIVO_NO_VIVO` stay `False`
  about the P1 sample, and **ruler R02 stays open by that decision**.
  The live decision path is unedited; the cycle imports the cohort
  lazily in one block after persistence, behind a fail-safe, and a
  cycle with and without the cohort is proven identical outside
  `state/coorte_robo/` (`tests/test_coorte_equivalencia.py`, same
  criterion as the speed front: byte for byte except the live code's
  own wall-clock stamps).
- The venue is **faithful simulated execution** (`execucao_simulada`),
  never the R19 mock (infinite liquidity, scripted fills, no fee —
  right for rehearsing an adapter chain, wrong for an economic
  result). No new network call: the cohort consumes the series,
  funding and top-of-book the cycle already collected.

## The roster: 12 theses + 2 rulers, 14 wallets

One representative per hypothesis, not one per threshold. The live
family is mostly one idea — a 0–100 score — at different thresholds;
that measures thresholds, not hypotheses, and it is expensive in
exactly the currency that matters here (see multiple comparisons).
Threshold duplicates (`so_long`, `score_baixo`, `momentum_forte`,
`entrada_antecipada`, `tese_antiga`) keep running live and stay out;
candidates discarded by a criterion registered before their
evaluation stay discarded; the ten rejected candidates of THESES.md
(market making, funding arbitrage, grid, martingale, pairs, Kelly as
a strategy, TWAP/VWAP as a thesis, long-window classics, indicator
soup, cross-venue arbitrage) are not resurrected — the hourly data
cannot price them honestly, and invented fills would produce a
beautiful, false report.

| id | Hypothesis in one sentence |
|---|---|
| `controle` | A composite 0–100 score at or above 60 with positive 7-day momentum keeps rising enough to pay fees; the P1 thesis. |
| `reversao` | A very low composite score marks exhaustion that reverts, with no target and no deadline. Rare signal, long window. |
| `controle_saida_regime_candidato` | Bigger size only with the regime in favour, and every long sold when the median momentum turns negative. |
| `rompimento_donchian` | Breaking the 20-day closing high predicts continuation; exit at the 10-day low. |
| `cruzamento_medias` | SMA7 vs SMA21 state with a dead band captures trend without whipsaw. |
| `rsi_reversao` | RSI14 at or below 30, outside a free fall, reverts fast; time stop included. |
| `momentum_top5` | Relative strength: only the five strongest 14-day risers, rebalanced weekly. |
| `volatilidade_alvo` | No direction signal: size one coin to a daily volatility target. |
| `paridade_risco` | Allocation, not timing: always 75% invested, inverse-volatility weights, crash brake. |
| `caixa_inteligente` | One regime switch moves the whole basket between invested and 100% cash. |
| `dca_queda` | Equal dip tranches with a hard cap buy cheap without martingale. |
| `tendencia_trailing` | Enter strength and let the winner run: exit 12% below the best close since entry. |
| `buy_and_hold`, `dca` | **Rulers, not theses**, inside the cohort through the same robot path — same birth, same window, same costs. Never candidates, never counted in the number of hypotheses. |

US$ 10,000 fictitious per wallet, one common birth, cycle 1 for all,
the same series for every wallet in a cycle, parameters frozen as
registered in `agente.VARIANTES` (a changed rule is a new version, a
new wallet, a new clock; a version drifting under a running wallet
stops that thesis, named). Ids are validated loudly — the live
fallback would otherwise run `controle` in silence under a typo's
name. No thesis stops, switches or is retuned because of an
intermediate reading; stopping losers early is survivorship bias.

**The short thesis.** `take_profit` is the one useful representative
of "trend plus a restricted short only in a strong fall", and without
its short leg it is `controle` at another threshold, not an idea. It
enters only after verified funding (the clock can complete
2026-12-23 21:00 UTC if every cycle stays covered; completing it
opens nothing by itself) **and** a dated owner decision, with its own
birth and window, never retrofitted into this cohort, funding applied
from a verified source, the short leg also judged alone, and the
multiple-comparison count rising to 13. Cohort v1 refuses a short
opening explicitly, even if the live funding flag ever flips.

## Execution, limits and refusals

- **Faithful costs.** Real mid and spread from the top-of-book the
  cycle recorded; taker fee only (slippage is in the price, never
  charged twice); modelled square-root impact and adverse latency
  drift; minimum notional; every fill labelled simulated.
- **Declared limits, frozen in the manifest at birth.** Depth is
  `None` — the thinner top-of-book side is often a few dollars, and
  using it as available depth would fabricate absurd partial fills,
  so v1 has practically no partial fill. Impact uses an assumed 24h
  volume, because the cycle series carries none. No tick/step grid,
  no timeout (unknown without a venue to ask would be theatre), no
  queue. The result is "the robot with these declared costs", never
  "what a venue would have given".
- **Ledger glue.** A close is sized by exact quantity and never sells
  above its target, nor leaves dust when the mid sits above the
  decision price; an opening never debits above the committed dollars,
  fee included, to the cent (`coorte_livro.py`, tested adversarially).
  `preco_medio` keeps the live convention, because the thesis's stops
  read it.
- **Pre-trade limits against the real book.** Each intent is judged by
  its own thesis's derived limits (`limites_pre_trade.py`) with the
  cash and exposures left by the fills before it in the same cycle.
  The robot will refuse trades the simulator made — a position that
  appreciated past its entry cap plus a new tranche, the 10% daily
  loss limit, mid deviation. That is the measurement, not a defect,
  and every refusal is recorded by stage and counted in the report.
  Reduce-only closes are never trapped by caps, the reserve or the
  kill switch. One non-reconciling intent (the tournament dust trim,
  a dated queue item) refuses itself, never the stop beside it; the
  dust is neither paid nor invented, and a repeated refused trim
  stays visible as counted refusals.
- **Kill switch.** `state/coorte_robo/KILL` stops openings in every
  thesis (unreadable = stopped); closes always pass.
  `SIMULADOR_COORTE_ROBO=0` disables the block entirely.

## Birth, state, idempotence

Birth happens by code, never by hand, on the first eligible hourly
cycle after publication: primary-source series with a recorded book.
Demo or synthetic data never runs the cohort. A later fallback cycle
without a book operates with the declared assumed spread (4 bps),
every fill labelled `suposto_sem_livro` and counted — continuity with
a label, not a silent gap or an invented measurement.

`state/coorte_robo/manifesto.json` freezes the birth, roster, versions,
criteria and execution assumptions. Each wallet keeps
`ciclos.jsonl` — one atomic line per cycle, fills, refusals and the
wallet after, flush+fsync, the single commit point — and an
`estado.json` cache that is never trusted over the tape. A crash
mid-append cuts the half line and redoes the cycle once; a cycle key
already on the tape is a named no-op; a duplicate arriving under the
live guard's minimum interval (`ciclo_idempotente.py`) advances
nothing, so a cycle the live wallets refuse cannot move the cohort's
DCA clock. Fail-safe in layers: the cohort exploding never ends the
live cycle, and one thesis exploding never takes the other thirteen.
Replay — capital plus every fill — must reproduce cash to the cent
and quantities to six decimals, and the report checks it.

Measured speed (2026-12-18, shared VM under load, local fixture cycle,
no network, three runs each): median 3.10 s without the cohort,
4.22 s with it — **about +1.1 s, zero network**, against an hourly
window and roughly 32 s of hosted cycle work. Nothing that grows is
read whole in a cycle: the book and each tape are read by bounded
tails. The report reads everything, on demand, outside the cycle.

## Multiple comparisons: one of twelve will look good

If each thesis had a 5% chance of "passing" by luck and they were
independent, the chance at least one passes by luck is
`1 - 0.95^12 = 46.0%` (48.7% with a thirteenth short thesis; 64.2% if
all 20 live models ran as theses — the concrete cost of the duplicates
left out). An honest per-thesis alpha, Bonferroni-style, is
`0.05/12 ≈ 0.004`, not 0.05. They are not independent either: the
trend family and the reversion family move together, so three trend
theses winning in a rise is one regime fact, not three confirmations.
PORTAO.md already records that "the best sleeve chosen after seeing
the results, without multiple-comparison correction" is not evidence.
The report therefore always prints all twelve together with this
account, the rulers in the same window, and the PBO diagnostic
(`validacao.pbo_simplificado`, 30-day non-overlapping segments) —
or its own refusal while the sample is thin. There is no
Bonferroni/Holm, FDR or deflated Sharpe in the repository; that gap
is stated, and no language of "significant" is allowed before such a
correction exists.

## Criteria, registered now

Success, all legs, only after the floor: beat `buy_and_hold` **and**
`dca` of the cohort itself in the same window since birth, net of all
fees paid and of the hypothetical fee to close everything, with
maximum drawdown at or below the thesis's ceiling. Two readings,
registered now: **strong** = that plus a positive net return;
**defensive** = beats the rulers while losing money (useful as a
brake, not a profit thesis). **Discard:** floor reached and any leg
fails — discarded as a candidate, no retune under the same version.
The window's regime is classified only by the buy-and-hold ruler's net
return. Thirty to ninety days is one or two regimes, so passing a
floor means **eligible for consideration** under PORTAO.md, never
proved, never an automatic switch, never real money. Intermediate
readings are descriptive: value, fees, drawdown, closes, distance to
the floor, all twelve together, no winner.

Floors are the theses' own registered floors, raised to 30 closed
positions where the measured frequency allows it (a closed position
is a fill that zeroed it; a rebalance trim is not a closed trade):

| Thesis | Floor | Max drawdown | Note |
|---|---|---|---|
| `controle` | 30 days and 30 closes | 20% | The closes probably rule the clock, not the days. |
| `reversao` | 90 days and 30 closes | 20% | Under 30 closes in 180 days: inconclusive by rarity, not success or failure. |
| `controle_saida_regime_candidato` | 30 days and 30 closes, and also beat `controle` | 20% | Its registered extra leg stays. |
| `rompimento_donchian` | 30 days and 30 closes | 20% | Measured frequency says months, not 30 days. |
| `cruzamento_medias` | 30 days and 30 closes | 20% | |
| `rsi_reversao` | 30 days and 30 closes | 15% | The fastest, and the one that pays the most fees. |
| `momentum_top5` | 60 days and 30 closes | 20% | Weekly; a close is not a trim. |
| `tendencia_trailing` | 30 days and 30 closes | 20% | |
| `volatilidade_alvo` | 60 days and 6 events | 15% | One coin, no signal. |
| `paridade_risco` | 60 days and 8 events | 25% | Always invested: in a crash it loses by design. |
| `caixa_inteligente` | 60 days and 3 regime flips | 15% | If the regime does not flip three times, there is no verdict. |
| `dca_queda` | 90 days and 6 closes | 20% | 30 closes would take years and only pretend rigour; thin sample declared. |

`take_profit`, if it ever enters: 30 days and 30 closes with longs and
shorts counted separately, verified funding applied cycle by cycle,
drawdown at most 20%, the short leg also judged alone.

## The report

```
PYTHONPATH=src python -m simulador.relatorio_coorte [--state state] [--json]
```

Read-only, Portuguese for a non-technical reader. Total value first,
fees paid plus closing beside it; per thesis, net value, fidelity
costs and the accumulated delta versus the live ideal, closes,
drawdown, exposure, refusals by stage, versus the cohort's own rulers
in percentage points, versus the same thesis live since birth with
the warning on the same line (different wallets at the starting
point, so not a clean counterfactual — the clean execution number is
the delta versus ideal plus the refusals the live engine never had),
age, health and replay, and a verdict that is "cedo demais" (too
early), with the distance, until a floor is reached. Before the first
live cycle it says honestly that the cohort has not been born yet.

The judge is honest about its own evidence (2026-12-18, each case
proved on a hostile synthetic tape before the fix, in
`tests/test_relatorio_coorte_juiz_honesto.py`). A verdict exists only
on the same window — wallet, both rulers and any registered extra leg
at the cohort's last cycle; a wallet stopped 50 days early, a
divergent replay, a duplicated cycle key (15 real closes counted
twice crossed the floor with the replay still "ok"), an out-of-order
tape or a thesis with no registered criterion is named "sem veredito",
never eligible and never discarded either, because bad evidence is
not a result. The criteria applied are the ones frozen in the
manifest at birth, not whatever the code says today (an old manifest
without them falls back to the code with that declared; any
manifest-versus-code difference is named in the health). Non-finite
numbers are refused at the parse, one unreadable wallet is a named
problem beside a standing report — its place in the total is the
initial capital as a labelled placeholder, not a measurement — a
truncated final line is named and ignored read-only, and the
multiple-comparison account is derived from the manifest's roster,
not hard-coded. None of this touches the roster, the parameters, the
execution or the live sample; it only refuses to judge what the tape
cannot support.

Future readings ride the mechanisms that already exist: the committed
`state/` is read by the improvement loop and the hourly monitor, and
the cycle alert already watches the live cycle the cohort rides on.
Wiring the cohort into the panel or the self-assessment is a later
slice, named in the loop queue, not silently assumed here.

## Limits, in one place

Partial fidelity, declared above. The plan assumes full fills at
reference prices inside the planning copy; re-judging every intent
against the real book is the mitigation, and intra-cycle re-planning
is a named future slice. A repeated dust-trim refusal can freeze one
rebalance for weeks, counted and visible. Birth is a single instant
in a single regime: months of cohort are still one sample, and the
cohort does not accelerate the calendar — it only makes the calendar
measure the right path. State grows by fourteen lines an hour, tens of
megabytes a year, named for the future rotation decision.
