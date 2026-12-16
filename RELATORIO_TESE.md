# Thesis report — for the agent itself to understand what it is testing

> This report is written for myself, the agent. It is not for the
> user to invest based on. It is so I don't forget what I
> believe, what I have already proven, what I have already gotten
> wrong, and what is still left to test. Updated on 2026-12-09. Each
> cycle, `state/autoavaliacao.md` is regenerated with the current
> numbers; this file holds the thesis.

## Update 2026-12-15 — headline numbers re-run on recorded data (gate P0.1)

The old +3.92% / 14-trades number below predates the unified engine
and is **unverified/superseded**. Re-run with the live cycle function
on recorded Binance closes
(`data/recorded/binance-20coins-121d-2026-12-15.json`, 20 coins,
31 warm-up + 90 days, one offline command — see `PORTAO.md` P0.1):
controle-v2 **+5.82%**, 118 trades, max drawdown 7.88%, fees
US$ 71.70; buy-and-hold −28.77%; weekly DCA −32.29%; walk-forward
train +6.74% / test −0.75%. Honest reading: a crash window where
holding cash beats the rulers by construction, and the
out-of-sample slice is negative. This proves the measurement is
reproducible; it does not prove the thesis. P1 still needs 30+ live
days, 30+ closed trades and two disjoint regimes. The second
disjoint window (2026-04-17..2026-08-15, also falling) lost −3.66%
vs buy-and-hold −16.57% / DCA −7.81% (Sharpe −1.27), so P1.2 is not
met. A pre-registered diagnostic sweep for the first non-falling
regime (rule in `PORTAO.md`, chosen by the buy-and-hold ruler alone
before the thesis ran: 2025-12-17..2026-04-16 BH −24.04% and
2025-08-18..2025-12-16 BH −37.32% rejected, 2025-04-19..2025-08-17
BH +19.59% selected) then ran the thesis once in that rally:
+5.34% (272 trades, fees US$ 164.11, drawdown 14.05%, Sharpe 0.87,
walk-forward train −4.71% / test +7.10%) vs buy-and-hold +19.59%
and DCA +22.80%. Honest reading: the long leg gains in a rally but
captures only about a quarter of the ruler — it loses less in falls
and keeps up in neither regime. That is diagnostic input for the
next thesis version, not gate progress; P1.2 stays unmet.

**Short P&L marking (gate P0.3, 2026-12-15):** controle-v2 never
shorts (`permitir_short=False`), so the +5.82% above contains no
short P&L. Every other number in this report — and every live
return — that contains short P&L is marked, in every report that
shows it (self-assessment, financial report, backtest result and
HTML, CLI prints): Short P&L in this result is provisional — funding
term unknown (gate P0.3, `PORTAO.md`): the Binance futures funding
endpoint is region-blocked from the cloud runner, funding was never
measured or applied, and new shorts are suspended until a funding source
is verified.

## The thesis, in one sentence

Coins in an uptrend, with positive momentum, relevant volume, and
controlled volatility tend to keep rising in the short term — enough
to pay the fees and leave a profit, as long as I only enter with a
high score and exit quickly when the thesis breaks.

## Hypotheses I am testing

| # | Hypothesis | How I know if it is true |
|---|---|---|
| H1 | Score >= 75 separates strong coins from weak ones | Trades with score >= 75 earn more than average |
| H2 | 7-day momentum predicts short-term gain | Expected gain >= 2% materializes in most trades |
| H3 | Binance fees are the real cost (spot 0.1%, futures 0.05%, slippage 0.05%, no gas) | No profitable trade turns into a loss because of a forgotten fee |
| H4 | 15% stop and selling with score < 50 cap the loss | No position loses much more than 15% |
| H5 | Keeping 20% in USDC protects without leaving money idle | The cash rotates: sales return to USDC and fund the next buy |
| H6 | Daily price is enough to decide every 1 hour | Decisions do not change in a relevant way with intraday price |

## Wins — what already worked, with evidence

1. **The code really runs 24/7.** First live cycle verified
   on 2026-12-06 02:55: 16 seconds, 5 coins idle, cash US$ 10,000.
2. **Fees modeled as in the real market.** Before: swap 0.3% +
   slippage 0.5% + US$ 2 gas (DEX model). Since 2026-12-06, by the
   owner's decision: Binance fees, the same as the real robot (spot
   taker 0.1%, futures taker 0.05%, slippage 0.05%, zero gas). Tests:
   `custo_total_trade(1000, "long") == 1.5` and
   `custo_total_trade(1000, "short") == 1.0`.
   Note: the 4 shorts opened in cycle 2 (2026-12-06 07:47) still
   paid the old model (US$ 8.40 each, US$ 33.60 in total) — that is
   historical fact and was not rewritten. Since 2026-12-06, funding
   on futures shorts is ALSO modeled: each cycle the agent fetches
   the real funding rate from the Binance public API (`premiumIndex`,
   `lastFundingRate`, no key) and adds it to the cash — positive rate:
   the short receives; negative: the short pays. A short can stay
   open indefinitely, and funding is charged forever, every
   8h. Known limitation: Binance blocks this endpoint by region; when
   the server cannot reach the API, the cycle records
   "funding não apurado" in the history and charges nothing, instead
   of inventing a rate. Also fixed: `trades_total` in the state and
   in the evolution is now the accumulated total of the whole history,
   not just the cycle's (before it showed 0 in cycles with no new trade).
3. **The agent knows how to stay idle.** In the first real cycles, all
   scores stayed between 67 and 73, below 75 — it did not buy just
   to buy. Staying idle is also a decision, and it is recorded.
4. **Anti-scam filters the obvious.** Liquidity < US$ 10 thousand,
   volume < US$ 1 thousand, pair less than 1 day old, and moves >
   ±500% are rejected.
5. **Walk-forward exists to catch me lying.** 70% train / 30% test
   with an overfitting warning.
6. **The cash is now USDC, the 6th coin.** Initial capital US$ 10,000
   in USDC, minimum reserve 20%, up to 16% per coin, up to 80%
   invested. Sale money returns to USDC and can be used again.

## Mistakes — what already went wrong, with evidence

1. **The strategy lost 48.35% in the real 90-day backtest**
   (drawdown 53.7%, Sharpe −0.99). The synthetic backtest said
   +38.84%. Lesson: synthetic data proves nothing; the recent real
   market was falling, and trend-following in a falling market buys
   the top and sells the bottom. Theses H1/H2 are **in doubt**, not
   proven.
2. **I did not compare with other bots.** I did not test mean
   reversion, grid, DCA, or buy-and-hold on the same data. I cannot
   say this is the best idea. Comparison pending.
3. **Daily price to decide every 15 minutes is incoherent.**
   The cycle runs every 15 minutes, but the price I use is daily.
   H6 is probably false. Intraday price is missing.
   Update 2026-12-06: the interval was changed from 15 min to 1h —
   the incoherence shrinks (24 looks at the same daily price instead
   of 96), but H6 stays in doubt until intraday price arrives in
   Phase 1.
4. **There is no take-profit.** I only sell at the stop or when the
   score falls. A 20% gain can turn into 0% before I sell.
5. **News does not enter the decision.** A hack or a regulation can
   crash a coin before the score reacts. Today news is, at most, a
   manual brake — it is not in the code.
6. **A bug I made myself:** the cycle asked for 30 days of price, but
   the score needs 31. Result: no signal, with no clear explanation.
   Fixed by asking for 40 days. Lesson: record the reason for staying
   idle.

## What I still don't know

- Whether score >= 75 is the best cutoff, or whether 70 or 80 work
  better.
- Whether 7-day momentum is better than 3 or 14 days.
- Whether the strategy wins in a bull market and only loses in a
  bear market (and, in that case, whether I should stay 100% in USDC
  in a falling market).
- How much news would change the result, and whether it can be
  inferred without turning into guesswork.

## Next tests, in order

1. Compare over the same 90-day period: this strategy vs. buy-and-hold
   vs. DCA vs. mean reversion.
2. Add take-profit (e.g. sell half at +10%).
3. Test intraday price (if the source allows it).
4. Add news as a brake: pause buys on grave news.
5. If the comparison shows another strategy wins, swap the thesis —
   and record the swap here, with date and reason, instead of hiding
   the mistake.

## 7-day final report — the cycle that repeats

Every 7 days, I write a final report of the whole thesis, which
repeats indefinitely. Each report always has these 3 parts:

1. **Reasons for the gain or loss over these 7 days** — with numbers,
   saying which hypothesis was right or wrong and why.
2. **What should be changed in the future** — in priority order,
   to improve the project, with what to test first.
3. **The new version of the thesis** — if some hypothesis was
   refuted, what the new thesis is and what it expects to improve.

That way, each cycle improves the project based on the previous
cycle, repeatedly. The final report is delivered to the user every
7 days.

## Rule for myself

Every time a trade closes at a loss, I note in
`state/autoavaliacao.md` which hypothesis failed. Every time I change
a rule, I note here what changed, why, and what I expect to improve.
I never erase a mistake from the list — I fix the thesis.

## Thesis comparison — real 90-day backtest (06/12/2026)

Real Binance prices, last 90 days (~07/Sep–06/Dec/2026), daily
decision, Binance fees (long 0.15%, short 0.10%), US$ 10,000 initial.
The market plunged ~40% in the window — a crash period, not a neutral one.

| Variant | Return | Max drawdown | Sharpe | Win rate | Trades |
|---|---|---|---|---|---|
| Current thesis (controle) | +3.92% | 8.45% | 0.79 | 50.0% (7/14) | 14 |
| + regime filter (SMA50) | +3.92% | 8.45% | 0.79 | 50.0% | 14 |
| + stretched-move guard | +3.92% | 8.45% | 0.79 | 50.0% | 14 |
| + 10% take-profit (half) | +2.68% | 6.96% | 0.65 | 66.7% (16/24) | 24 |
| Mean reversion | −9.58% | 16.77% | −1.51 | 0.0% (0/4) | 4 |
| Buy-and-hold (6 coins) | −40.63% | 50.65% | −3.35 | — | 0 |

Walk-forward 70/30: controle −3.53% in train, +7.08% in test
(no apparent overfitting, but the result depends on the final stretch
of the fall). Take-profit: −3.04% / +6.63%. Reversion: 0 trades in
train, −9.58% in test.

Conclusions: (1) the current thesis was the best in this window, but
with only 14 trades and Sharpe 0.79 — that is not validation; (2) the
regime filter and stretched-move guard were INERT (0 actionable
blocks — the score already embeds trend), discarded as sleeves;
(3) take-profit is the only real trade-off (less return, less
drawdown, more wins); (4) mean reversion was refuted in this window.

CORRECTION: the −48% backtest cited earlier used another engine (long
only, score ≥60, weekly) and another period — it is NOT comparable
with these numbers and must not be cited as a result of the current
thesis.

## Parallel live theses — sleeves (06/12/2026)

Owner's decision (06/12): run 3 theses at the same time, in the same
cycle and on the same prices, each with its own virtual US$ 10,000
wallet and its files in `state/sleeves/<nome>/` (state, history,
evolution). Controle keeps running in `state/` as always.

- `controle`: the current thesis (score ≥75 buys, <50 sells, short
  BTC/ETH/BNB/SOL).
- `take_profit`: same as controle + takes the gain at +10% (long)
  or −10% in price (short), closing the whole position.
- `reversao`: buys when score ≤35 (oversold), sells when score ≥65,
  never opens short. Refuted in the backtest, but tested live to
  confirm or refute it for good.

The live comparison decides: if a sleeve proves better over a
relevant period, the thesis switches to it — and the switch is
recorded here.

## 2 more sleeves — early entry and long-only (06/12/2026)

Owner's request: more theses in parallel, using what we have already
learned.
- `entrada_antecipada`: same as controle, but buys with score >= 65
  (instead of 75) and sells below 45. Tests the main criticism of
  the current thesis: entering late, after the move already happened.
- `so_long`: same as controle, but never opens short. Isolates the
  question "do shorts help or hurt?" — in the 90-day backtest the
  gain came almost entirely from shorts, but live the shorts are
  losing; this sleeve shows the other side of the coin.

The 5 sleeves now: controle, take_profit, reversao,
entrada_antecipada, so_long. Each with its own virtual US$ 10,000
wallet in `state/sleeves/<nome>/`.

## Thesis swap — controle becomes take_profit (07/12/2026)

Conditional check ordered by the owner on 06/12/2026 at 21:46
(-03): 3 hours later, check whether the controle thesis got worse
and, if so, swap it for a better thesis. Double condition: (a)
controle below the baseline; (b) some sleeve above controle.

Baseline (06/12/2026 21:36 -03, controle cycle 54 / sleeve cycle 19):
controle US$ 9,902.55 (-0.97%); take_profit US$ 10,025.23 (+0.25%);
reversao US$ 9,932.46 (-0.68%).

State verified on 07/12/2026 00:46 (-03), controle cycle 58 /
sleeve cycle 23 (last cycle 23:54 -03):
- controle: US$ 9,877.04 (-1.23%) — WORSENED by US$ 25.51 vs. the
  baseline. Condition (a) true.
- take_profit: US$ 10,000.36 (+0.00%) — above controle. Condition
  (b) true.
- reversao: US$ 9,992.17 (-0.08%) — also above controle.
- entrada_antecipada: US$ 9,949.40 (-0.51%) — above controle.
- so_long: US$ 10,000.00 (0.00%) — above controle, but below
  take_profit.

Decision: SWAP. The winning thesis is the sleeve with the highest
total value: **take_profit (US$ 10,000.36)**. Controle now copies
exactly the take_profit parameters in `VARIANTES["controle"]` in
`src/simulador/agente.py`: score_compra 75, score_venda 50,
inverter False, **take_profit_pct 0.10** (was 0.0), permitir_short
True. Only take_profit_pct changes — everything else was already
equal. Controle's wallet (4 shorts open in BTC, ETH, SOL, and BNB,
cash US$ 13,166.40) was preserved; only the rules for the next
decisions change. The sleeves keep running in parallel for the next
comparison.

What I expect to improve: taking the gain at +10% (long) or
-10% in price (short) instead of waiting for the score to fall — in
the 90-day backtest, take-profit had a 66.7% win rate (16/24) and
maximum drawdown 6.96%, vs. 50.0% (7/14) and 8.45% for controle.
Tests updated for the new thesis (66 tests passing).

## Cooldown after a stop — 3 cycles (09/12/2026)

Incident (controle cycle 116, 09/12/2026 10:34 -03): the BTC short
opened 06/12 at US$ 44,807.62 hit its +10% stop at US$ 49,613.91
(+10.7%), realized loss ~US$ 85.81 — and in the SAME cycle the agent
opened a new BTC short at US$ 49,613.91, because the score was still
low (31.6) and the 7-day momentum still negative. The stop was
re-entered at once, 10.7% worse. That is the rule working as written,
not an execution error — but it is a bad rule: the score uses daily
prices, so one hour later the signal is essentially the same, and
re-entering right after a 10% move against the position just chases
the same move at a worse price.

Rule (approved by the owner 09/12/2026): after a stop fires, the coin
rests for **3 cycles (3 hours)** — the stop cycle plus the next two —
before it can be traded again, long or short. The cooldown is stored
per coin in `estado.json` (`cooldowns: {coin: cycle}`), so it survives
across cycles, and it is recorded as a "parado" decision in
`historico.csv` so the history shows why the agent waited.
Take-profit closes do NOT start a cooldown, only stops do.
Implementation: `Config.cooldown_pos_stop_ciclos = 3`,
`Carteira.verificar_stop(precos, ciclo)` records the stop cycle,
`Carteira.em_cooldown(moeda, ciclo)` gates every new opening in
`rodar_ciclo`. 5 new tests, 73 passing.

Same fix, same batch: the stop close itself used to move only the
cash — no "venda" row reached `historico.csv`, so the trade count
(4→5, should have been 6) and the accumulated fees (US$ 34.40,
should have been US$ 35.28) missed it. `verificar_stop` now returns
one event per stop and `rodar_ciclo` records it as a "venda"
decision (2 regression tests).

## Thesis swap — the three losing theses replaced (09/12/2026)

Order from the owner (09/12/2026 ~15:53 -03): replace EVERY thesis
that is losing money with new ideas that might generate real gains.

Live state at the decision (cycle 122, 09/12/2026 18:37 UTC):
- controle: US$ 9,775.91 (-2.24%) — LOSING, replaced.
- take_profit: US$ 9,901.07 (-0.99%) — LOSING, replaced.
- reversao: US$ 10,189.92 (+1.90%) — PROFITABLE, kept as is.
- entrada_antecipada: US$ 9,850.00 (-1.50%) — LOSING, replaced.
- so_long: US$ 10,000.00 (0.00%, no positions) — NOT losing, kept as is.

Why they were losing: the shorts. The market turned up hard in 3
days (BTC ~US$ 44.8k -> ~US$ 50.8k, +13%), and the old theses kept
shorting into the rally — the BTC short stopped out at +10% twice
(09/12 10:34 and 12:36, -US$ 85.81 and -US$ 80.11) and was reopened
both times. The losses are small and the window is 3 days: that is
NOT a verdict on the old theses by itself. The swap was ordered
anyway, so the new theses were picked by backtest evidence — and the
evidence is reported honestly below, including where it is weak.

### How the new theses were picked — 120-day backtest, real engine

NOT the old `backtest.py` (long-only, weekly, no shorts, no
take-profit). A new harness (kept in the goal's hidden files, NOT in
the repo) runs the REAL agent — `rodar_ciclo` + `VARIANTES` — cycle
by cycle over real Binance daily candles (data-api.binance.vision),
with expanding price windows, because the score needs 31+ days of
history. 120 closed candles, 11/08–08/12/2026 (the forming candle of
09/12 was excluded: it is not a close). The window covers both
regimes: the rise (BTC 63.6k -> 86.6k), the crash (86.6k -> 43.1k)
and the start of the rally (43.1k -> 47.3k). Decisions from day 30.
Walk-forward 70/30: train days 30–83, test days 84–119, fresh
US$ 10,000 wallet at the test start. Funding NOT modeled (Binance
futures API region-blocked), as in the live agent. Same data, same
fees (long 0.15%, short 0.10%) for every variant.

| Variant | Full | Train | Test | Max DD | Trades | Win rate |
|---|---|---|---|---|---|---|
| Old controle (= old take_profit) | +4.92% | -3.09% | +8.90% | 8.97% | 53 | 60.0% (15/25) |
| Old entrada_antecipada | -3.55% | -4.08% | +5.80% | 11.82% | 36 | 31.3% |
| Buy-and-hold (6 coins) | -38.37% | -4.35% | -35.77% | 50.63% | 0 | — |
| **New controle (trend60_tp_v55)** | **-0.67%** | **+0.60%** | **-1.28%** | 10.40% | 24 | 33.3% |
| **New take_profit (hibrido)** | **-1.41%** | **+1.34%** | **-2.17%** | 11.65% | 28 | 41.7% |
| **New entrada_antecipada (short_restrito_notp)** | **-1.74%** | **-2.11%** | **+0.37%** | 8.50% | 14 | 40.0% |
| trend60_tp (runner-up) | -1.24% | +1.34% | -2.00% | 10.94% | 20 | 40.0% |
| trend65_tp | -1.67% | -1.09% | 0.00% | 9.29% | 16 | 37.5% |
| short_restrito (with take-profit) | -3.90% | -3.18% | -0.17% | 10.20% | 22 | 33.3% |
| trend60 (no take-profit) | -5.11% | -2.53% | -2.00% | 11.11% | 12 | 16.7% |
| Dip-buy, momentum floor -2% | 0.00% | 0.00% | 0.00% | 0.00% | 0 | — (never traded) |
| Dip-buy, momentum floor -5% | -8.05% | 0.00% | -8.05% | 8.29% | 6 | 0.0% |
| Dip-buy, momentum floor -8% | -10.98% | -2.18% | -11.80% | 11.42% | 8 | 0.0% |
| Dip-buy, no momentum filter (= reversao + TP) | -10.84% | 0.00% | -10.84% | 15.72% | 12 | 0.0% |

### The three new theses (exact parameters in `VARIANTES`)

1. **controle — trend follower, long only.** Buy score >= 60 AND 7d
   momentum >= +2% (the agent's minimum expected gain already
   enforces the momentum leg), sell below 55, take-profit +10%, never
   shorts. `{score_compra: 60, score_venda: 55, inverter: False,
   take_profit_pct: 0.10, permitir_short: False}`. Best candidate in
   the backtest (full -0.67%, train +0.60%). The tighter sell (55
   instead of 50) was the best of the trend variants tested.
2. **take_profit — trend follower + restricted short.** Same long
   rules as the new controle (buy >= 60, sell < 50, take-profit
   10%), but it may also short — ONLY in a strong fall: score <= 35
   AND 7d momentum < -10%. `{score_compra: 60, score_venda: 50,
   inverter: False, take_profit_pct: 0.10, permitir_short: True,
   score_maximo_short: 35, momentum_minimo_short_pct: -10.0}`. Full
   -1.41%, train +1.34%, best win rate of the candidates (41.7%).
   This needed two new optional `VARIANTES` parameters
   (`score_maximo_short`, `momentum_minimo_short_pct`) with defaults
   that preserve the old behavior for the theses that do not set them.
3. **entrada_antecipada — classic long rules + restricted short,
   no take-profit.** Buy score >= 75, sell below 50, short only with
   score <= 35 AND 7d momentum < -10%. `{score_compra: 75,
   score_venda: 50, inverter: False, take_profit_pct: 0.0,
   permitir_short: True, score_maximo_short: 35,
   momentum_minimo_short_pct: -10.0}`. Full -1.74%, train -2.11%,
   but the ONLY new candidate with a positive walk-forward test
   (+0.37%) and the lowest drawdown (8.50%).

The dip-buy idea (c) — buy oversold (score <= 40) when the fall is
losing strength (7d momentum > -2%), with take-profit — was tested
and REFUTED, so it was NOT adopted: with the -2% floor it NEVER
traded in 120 days (score <= 40 almost never coincides with momentum
above -2%); with looser floors (-5%, -8%) it lost -8.05% and -10.98%
with a 0% win rate; without the filter it is just reversao +
take-profit (-10.84%, 0% win). The momentum-floor parameter
(`momentum_minimo_compra_pct`) stays in the code, tested, in case a
future idea needs it. The regime filter was already tested inert in
the 90-day backtest (the score already embeds trend) and was not
retested.

### The honest caveat — read this before trusting the swap

NO candidate beat the old controle thesis in this backtest: old
controle made +4.92% full (+8.90% in the test window, Sharpe 1.09,
win 60%), while the best new thesis lost -0.67%. The old thesis was
better in the backtest — it was replaced because it was losing LIVE
in the rally, not because the backtest condemned it. The new theses
are the best of what was tested, not proven winners: all three lost
money in the full 120-day backtest, all three beat buy-and-hold
(-38.37%) by a wide margin, and only one of them (entrada_antecipada)
was positive in the walk-forward test — by +0.37%. The verdict comes
from the LIVE comparison over the next days, not from these numbers.
If the new theses keep losing live while reversao or so_long win,
the next swap follows the same rule: evidence first, then decide.

Mechanics of the swap (same as 07/12): only the `VARIANTES`
parameters changed; the sleeve NAMES were kept so state and history
continue; wallets and open positions were preserved — only future
decisions change. The 4 open shorts in each of the three replaced
theses are still managed: they close on score recovery (controle:
score >= 55; take_profit and entrada_antecipada: score >= 50), on
take-profit (controle and take_profit only), or on stop — and the
3-cycle post-stop cooldown still applies to every thesis. No new
short opens under the new rules unless the fall is strong (score <=
35 and momentum < -10%). `state/` and `.github/workflows/` were not
touched. Tests: 73 -> 92 passing (17 new in `tests/test_novas_teses.py`
proving each new rule, 2 updated in `tests/test_sleeves.py`).

## Live-data notes — what the numbers do and do not include (09/12/2026)

Verified 2026-12-09 18:06 (-03) against the live repo state (cycle 123,
controle US$ 9,832.01, -1.68%). Three historical facts that affect how
the 7-day sleeve comparison must be read. None of them was rewritten:
history is history.

1. **Two sleeves started with positions already open, and no entry fee
   was charged for them.** When the sleeves were created on 06/12/2026
   (first recorded cycle 21:12), `take_profit` already held 4 shorts
   (BTC/ETH/SOL/BNB, US$ 800 each) and `reversao` already held 5 longs
   (BTC/ETH/SOL/ADA/LINK, ~US$ 1,600 each) — with no `short`/`compra`
   row in their own `historico.csv` and no fee in their accumulated
   fees (`take_profit` taxas US$ 0.00, `reversao` US$ 0.00). At the
   current fee model the missing entry fees are ~US$ 3.20 for
   `take_profit` (4 x US$ 0.80) and ~US$ 12.00 for `reversao`
   (5 x US$ 2.40) — US$ 15.20 in total. Effect on the reported returns
   at cycle 123: `take_profit` -0.43% would read ~-0.46%, `reversao`
   +0.47% would read ~+0.35%. The ranking does not change (`reversao`
   is still the best sleeve), but the two sleeves are flattered by
   ~0.03pp and ~0.12pp respectively. `entrada_antecipada` and
   `so_long` are clean: every position they hold was opened by a
   recorded decision with its fee (6 trades, US$ 4.88).
2. **`take_profit` and `reversao` are missing their first 5 cycles of
   history.** Their `evolucao.csv` files have 83 rows for 88 recorded
   cycles, and their `historico.csv` files are short by the same 5
   cycles (early 06/12, when cycles still ran every 15 minutes).
   Every cycle since 07/12 is recorded (`entrada_antecipada` and
   `so_long`: 69 rows for 69 cycles, exact).
3. **The short-open note printed the wrong threshold until 09/12.**
   The history note said "score <= 50.0" (the config default) even
   when the variant only shorts at score <= 35.0 — the
   `entrada_antecipada` re-open on 09/12 18:37 UTC reads "<= 50.0"
   while the real gate was 35.0. Fixed 09/12 in `agente.py` (the note
   now prints the variant's own `sc_max_short`) with a regression
   test in `tests/test_short.py`; the old rows keep the wrong number
   as historical fact.
4. **Funding is still zero — not because it is free, but because it
   cannot be measured.** Every cycle records "Funding not calculated
   (Binance futures API unavailable); nothing charged" and
   `funding_acumulado_usd` stays US$ 0.00. The open shorts' true cost
   is therefore understated by whatever funding would have been; the
   gap is recorded, never invented.
5. **One stop-close left no row in the controle history.** The first
   BTC short (opened 06/12 at US$ 44,807.62) stopped out on 09/12 at
   13:34 UTC, when BTC hit US$ 49,613.91 (+10.7%, past the +10%
   stop), and the agent reopened a new short in the SAME cycle at
   that worse price — the bug the 3-cycle post-stop cooldown now
   prevents. The close moved the cash (the loss, ~US$ 86, IS in the
   return), but the stop-recording fix was not live yet at 13:34, so
   no `venda` row was written: `trades` shows 5 instead of 6 and
   `taxas_acumuladas` misses the ~US$ 0.80 close fee. The same gap
   does not exist in `entrada_antecipada`, whose BTC stop at 15:35
   the same day WAS recorded (P&L -US$ 80.11) after the fix.

## Deep 5-day analysis — 11/12/2026 (LOCAL ONLY, upload frozen until 17/12)

Live control (cycle 157, 11/12 07:02 UTC): US$ 9,970.48 (-0.30%),
US$ 9,967.36 net of the ~US$ 3.12 closing fees on the 4 open shorts.
Same period (06/12 05:55 UTC → 11/12 07:02 UTC, fees included):
buy-and-hold 6 coins equal-weight US$ 10,066.18 (+0.66%); buy-and-hold
of only the 4 shorted coins +1.84%; DCA (5 × US$ 2,000 daily, 6 coins)
US$ 9,744.90 (-2.55%); staying in USDC 0.00%. Sleeves: take_profit
+0.96%, entrada_antecipada +0.42%, so_long 0.00%, reversao -3.03%.

Verdict: the main thesis does NOT beat buy-and-hold in this window
(-0.30% vs +0.66%), beats DCA only because DCA bought into the rally
top, and loses even to idle USDC. The long leg was never tested: 0 buys
in 157 cycles, max score 73.1 < 75. All P&L came from shorts into a
rising market (BTC +6.76%, ETH +4.49%); the 09/12 BTC stop (~-US$ 86)
exceeds the whole net loss. No irreversible-loss trigger: max drawdown
-2.51%, capital floor 97.49% of initial. Full numbers in the goal
hidden files (analise-5-dias-2026-12-11/ANALISE.md). Not uploaded:
owner upload freeze until 17/12/2026.

## 7-day final report — 13/12/2026 (first cycle)

Window 06/12 05:55 UTC to 13/12 06:35 UTC, controle cycle 203.
**Total value first: US$ 9,883.26 (-1.17%, -US$ 116.74)** on US$ 10,000;
closing everything now costs ~US$ 4.41 more in closing fees
(US$ 9,878.85, -1.21%). Fees already paid: US$ 35.60. Week minimum
US$ 9,749.43 (-2.51%), maximum US$ 10,031.37 (+0.31%). No irreversible
loss. Rulers over the same window, from the history's own prices with
spot entry+exit fees: buy-and-hold of the 6 original coins (80%
invested, 20% USDC) +2.61%; buy-and-hold of only the 4 shorted coins
+3.81%; daily DCA in 7 slices +0.31%; staying in USDC 0.00%. Controle
lost to every ruler, 3.78pp behind buy-and-hold. Older sleeves:
take_profit +0.09%, so_long 0.00% (never traded), entrada_antecipada
-0.46%, reversao -1.24% (entry fees never recorded, see 09/12 notes).
The five sleeves added on 13/12 have 3 cycles each and are not
comparable with 7 days.

Reading warning: the week mixes three regimes — the old thesis until
09/12, the 09/12 swap (controle becomes a long-only trend follower,
buy >= 60, sell < 55, take-profit 10%, no new shorts) with the 4 legacy
shorts still open, and the 13/12 expansion from 6 to 20 coins with
per-coin size cut from 16% to 4% (US$ 400 per buy). The -1.17% is not
the result of one single thesis.

### 1) Reasons for the loss — H1 to H6

Decomposition: the BTC short stop on 09/12 (44,807.62 -> 49,613.91,
+10.7%) realized -US$ 85.81, 73% of the whole net loss. Open positions
mark -US$ 29.75 vs average price (ETH short -45.97, BNB short -24.90,
SOL short +20.95, reopened BTC short +17.08, LTC long +3.09, TRX long
0.00). Of the fees paid, US$ 33.60 came from the old fee model on the
first 4 shorts (US$ 8.40 each; the current model would charge
US$ 3.20) — US$ 30.40 of historical excess, 26% of the loss. Without
that excess the result would be about -0.86%: still negative.

- H1 (score >= 75 separates strong from weak): NOT TESTED live. Zero
  buys at score >= 75 in 203 cycles; maximum score seen 73.1 (SOL,
  06/12). The long leg only traded on 13/12, already under the new 60
  cutoff (LTC 60.8, TRX 60.1, US$ 400 each, hours old).
- H2 (7-day momentum predicts gain): FAILED on the short leg this
  week. The 4 shorts opened at score ~30 with negative momentum and
  the market rose (BTC +10.61%, ETH +7.64% over the window). On the
  long leg it is still untested (expected gains of 15.4% on LTC and
  4.1% on TRX have not materialized). Momentum predicted the fall
  would continue; it reversed.
- H3 (modeled fees are the real cost): FAILED historically, fine in
  current code. The US$ 30.40 old-model excess above; funding was
  "not calculated" in 792 of 796 rows (futures API region-blocked),
  with only 4 rows measured on 12/12 for a net +US$ 0.0036, so the
  shorts' true cost is understated by an unknown amount; closing fees
  (US$ 4.41) are not in the total value.
- H4 (15% stop and selling below score 50 cap the loss): PARTIAL.
  The short stop (+10%) capped BTC at -US$ 85.81, but the same-cycle
  re-entry 10.7% higher undid the protection — fixed by the 3-cycle
  cooldown on 09/12. No long stop or score-sell has been tested. The
  -2.51% maximum drawdown owes more to position size and the reserve
  than to H4.
- H5 (20% in USDC protects without leaving money idle): IT PROTECTED,
  BUT IT SAT IDLE. Net exposure stayed small all week; so_long
  (0.00%) and even pure USDC beat controle, and buy-and-hold made
  +2.61%. Cash rotation is untested: zero recorded sales in controle,
  buys only arrived on 13/12.
- H6 (daily price is enough to decide hourly): NOT PROVEN. 203 cycles
  produced 7 trades. The score uses the forming daily candle, so it
  moves a little intraday, but no intraday-vs-daily comparison exists.

Extra error found: `state/autoavaliacao.md` is stale relative to the
rules — it says buys happened "only with score >= 75" (they were 60.8
and 60.1), "no trade has closed yet" (the BTC stop closed, with no
sale row in the history), and cites the old -48.35% backtest already
corrected above as not comparable. The generator must read the current
variant.

### Backtest + walk-forward before proposing any swap

Real agent engine, 120 cached closed daily candles (11/08-08/12,
6 coins), decisions on days 30-119, walk-forward train 30-83 / test
84-119 with a fresh wallet in the test, CURRENT config (4% per coin —
not 1:1 comparable with the 09/12 numbers at 16% per coin), funding
not modeled. Full: tese_antiga +6.71% (train -1.34%, test +8.53%,
32 trades/14 closed, win 50.0%); controle -0.08% (+0.24% / -0.32%,
28/14, win 35.7%); momentum_forte -0.15%; take_profit -0.40%;
entrada_antecipada -1.20%; so_long -1.56%; reversao -2.77% (win 0%);
score_baixo -3.37%; buy-and-hold 6 coins -38.37%. The backtest window
is dominated by the fall, which is why tese_antiga (which shorts) wins
in it — and it is exactly the thesis that lost live in this week's
rise. Swapping back on this evidence would chase the past regime.
score_baixo is the worst: loosening entry further does not help. No
long-only variant makes money convincingly; current controle is the
least bad of them, near zero.

### 2) What to change, in priority order

1. Freeze the rules and accumulate evidence: judge or swap a thesis
   only after >= 14 days under the same rule and >= 30 closed trades
   (pre-registered criterion). Today: 4 days under the 09/12 rule,
   0 closed long trades.
2. Fix the self-assessment generator to read the current variant
   (cutoff, closed trades including stops, corrected backtest).
3. Resolve funding or stop shorting: with funding unmeasured, every
   result containing shorts is understated.
4. Backtest on the new 20-coin universe before concluding anything
   about the 4% size; the cached data only covers 6 coins.
5. Close the accounting gaps: record the 09/12 stop sale as a
   historical note (without rewriting the past) and include eventual
   closing fees in the reported value.
6. Only then test one hypothesis at a time, always in a new sleeve,
   never by changing controle mid-window.

### 3) New version of the thesis?

No hypothesis was definitively refuted — H2 failed on the short leg
this week and H3 failed historically, but H1/H5/H6 remain untested and
the sample is 1 closed trade. So NO thesis swap is proposed now. The
current thesis stands: long-only trend follower, buy at score >= 60
with 7-day momentum >= +2%, sell below 55, take-profit 10%, no new
shorts (the 4 legacy shorts close on score >= 55, take-profit, or
stop), 20 coins at up to 4% each, minimum 20% USDC reserve. What it
expects to improve: finally test the long leg, without repeating the
short into a rising market. The swap decision, when the evidence in
item 1 exists, belongs to the owner, with backtest + walk-forward
presented first.

## Deep 5-day analysis — 16/12/2026

Window: 11/12 06:02 UTC to 16/12 06:42 UTC (last recorded cycle),
controle US$ 9,976.55 -> US$ 10,095.95 (**+1.20%, +US$ 119.40** in
5 days; +0.96% since the US$ 10,000 start, fees paid US$ 37.52,
~US$ 3.52 more to close everything, US$ 10,092.43 net if closed).
This reverses the 11/12 and 13/12 verdicts, in a falling market
(BTC -4.69%, ETH -3.55%, SOL -3.84% over the window, from
`state/historico.csv` prices).

Same-period rulers, reconstructed from the history's own prices
(6 coins monitored at the window start, spot entry fee 0.15%):
buy-and-hold 80% invested / 20% USDC **-2.68%** (US$ 9,731.79);
daily DCA in 5 slices up to 80% **-2.83%** (US$ 9,716.89); the live
weekly-DCA ruler definition (0.4% per coin, one slice in 5 days)
**-0.08%** (US$ 9,991.95, mostly cash by construction); idle USDC
0.00%. Controle beat every ruler this window, by 3.88pp over
buy-and-hold. On the shorter common live window since the ruler
sleeves started (13/12 04:33 -> 16/12 06:42 UTC): controle +1.87%,
buy-and-hold sleeve -3.36%, DCA sleeve -0.34%.

Attribution — why this is NOT proof of the original thesis: zero
scores >= 75 occurred in the window (maximum 67.6), so the
score >= 75 long leg remains untested live. The 3 buys were at
score 60.1-60.9 under the current controle-v2 cutoff (>= 60):
LTC +US$ 20.43 and TRX +US$ 8.57 unrealized, XLM closed at a small
loss when its score fell below 55. Most of the gain came from the
legacy shorts opened on 06/12, before the window: BTC short
take-profit realized +US$ 81.26 on 15/12, and the still-open
ETH/SOL/BNB shorts mark +US$ 87.79 unrealized. Short P&L in this
result is provisional — funding term unknown (gate P0.3,
`PORTAO.md`): funding was never measured or applied, and new
shorts stay suspended until a funding source is verified. In
short: cash reserve plus legacy shorts won a falling week; the
trend+momentum long thesis at >= 75 still has no live evidence,
and at >= 60 it has 2 open winners and 1 closed loser.

Local backtest re-run on the recorded snapshot
(`data/recorded/binance-20coins-121d-2026-12-15.json`, same live
engine, 90 days): controle-v2 +5.82% vs buy-and-hold -28.77% vs
weekly DCA -32.29% — a crash window where holding cash beats the
rulers by construction; the rally regime recorded on 15/12 still
shows the long leg capturing only about a quarter of the ruler
(+5.34% vs +19.59% / +22.80%). Gate P1.2 (two disjoint regimes)
remains unmet; no thesis swap is proposed on 5 days of evidence.

No irreversible loss: max drawdown in the last 3 days -0.54%
(-1.52% over 5 days), capital at 100.96% of initial, and the last
three daily closes were positive. No stop-the-buys / return-to-USDC
proposal is triggered.


> Correction (2026-12-16): short P&L above remains
> provisional — funding term only partly measured (gate
> P0.3, `PORTAO.md`): unmeasured before 2026-12-16, OKX
> proxy measured/applied since, not yet verified; new
> shorts remain suspended.
