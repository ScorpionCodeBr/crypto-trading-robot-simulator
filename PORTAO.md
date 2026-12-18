# The gate — pre-registered go/no-go (portao-v1, approved 2026-12-15)

> This replaces the old day-10 checkpoint, which could have authorised
> real money on ~10 days of paper trading, a DCA benchmark that did not
> exist in code, headline numbers nobody could re-run from this
> repository, short P&L missing its funding term, and theses redefined
> in place days earlier without any registered swap criterion.
>
> The criteria below were registered **before** the evaluation they
> will judge, in `src/simulador/portao.py` (tests:
> `tests/test_portao.py`). Changing a threshold requires a new dated
> version of the registration — never a retroactive edit to justify a
> decision already taken.
>
> **Day 10 is not a decision date.** It is only a P0 progress review.
> The earliest real money could even be discussed is
> **P0 + 30 live days + 14 testnet days**, and only with a new express
> decision by the owner. Passing every gate authorises nothing by
> itself. Until then: paper trading only, no real money, no mainnet.

## Three sequential gates

Failing any gate blocks the next phase. There is no shortcut and no
conditional approval that skips a gate. Missing evidence counts as
failure — a gate whose inputs do not exist cannot pass.

| Gate | Question it answers | When |
|---|---|---|
| **P0 — Reliable measurement** | Are the numbers we would decide on true and reproducible? | First; no fixed date — closes when every item passes |
| **P1 — Thesis evidence** | Does the thesis win consistently, out of sample, in more than one regime? | After P0; minimum 30 live days + corrected backtest |
| **P2 — Mandatory testnet** | Does the real robot execute correctly with fake exchange money, under the real safety rules? | After P1; minimum 14 days, whatever the paper result was |

## P0 — Reliable measurement (all items mandatory)

- **P0.1 One reproducible engine.** The backtest runs the same code as
  the live agent (same cycle function, same thesis variants); the old
  long-only weekly engine is removed or explicitly marked "not for
  decisions". Passes when one command reproduces every headline number
  in `RELATORIO_TESE.md` from a clean checkout (difference ≤ 0.01 p.p.);
  any number that cannot be re-run is deleted or downgraded to
  "unverified". **Engine unified 2026-12-15:** `backtest.py` no longer
  has its own rules — every backtest day runs `agente.rodar_ciclo`
  (same variant, fees, governor, funding suspension) on the series
  truncated at that day's close, one cycle per daily close with the
  cycle number advancing 24/day so cooldown/DCA timing keeps its live
  meaning; intra-day movement is invisible to daily closes (data
  limit, stated in the module). Headline numbers in
  `RELATORIO_TESE.md` predate the unified engine and the frozen
  variants: they are **unverified** and superseded by the re-run
  below. **Headline re-run on recorded data, 2026-12-15:**
  `data/recorded/binance-20coins-121d-2026-12-15.json` records 121
  closed Binance daily closes × 20 coins (31 warm-up + 90-day
  period); one offline command re-runs it exactly
  (`backtest --snapshot <file> --walk-forward`, snapshot
  save/load validated in `tests/test_snapshot.py`): controle-v2
  **+5.82%** (118 trades, drawdown 7.88%, fees US$ 71.70) vs
  buy-and-hold −28.77% and weekly DCA −32.29%; walk-forward train
  +6.74% / test −0.75%. Crash window, one period: this closes the
  reproducibility item, it is not P1 evidence.
- **P0.2 Corrected backtest.** No re-buy stacking past the per-coin cap
  or the stablecoin reserve floor; caps applied on the current wallet
  value, in backtest and live agent; daily closes only (no hourly
  points scored as daily), never mixing price sources inside a cycle,
  price source recorded per coin per cycle, backtest on closed candles
  only. **Source discipline implemented 2026-12-15:** every
  `SeriePrecos` carries its `fonte` (`binance` / `coingecko` /
  `sintetico` / `desconhecida` when unrecorded — never guessed);
  CoinGecko is a whole-cycle fallback only (a coin Binance missed is
  skipped that cycle, not filled from another source); every
  decision is stamped `fonte_preco` in `historico.csv` (schema
  migration keeps old rows, blank where the source was not
  recorded); the backtest preserves and reports `fontes_preco`.
  **Closed-candle discipline implemented 2026-12-15:**
  `SeriePrecos.precos` holds closed daily closes only — Binance's
  still-open daily candle (close_time in the future) and CoinGecko
  points from the still-open UTC day are kept out of the scored
  series; their live price travels in `preco_atual` and is what
  execution, stops and valuation use (`preco_execucao`), so a stop
  never waits up to 24h for the daily close. Scoring reads closed
  closes only, so the same score means the same thing at any hour
  and can be re-run from recorded closes.
- **P0.3 Funding resolved or shorts suspended.** Either a verified
  funding source applied every cycle (7 consecutive days with funding
  obtained and applied in every cycle with an open short), or new
  shorts suspended and all historical short P&L marked **provisional —
  funding term unknown**. No middle ground: shorts never open with
  funding "not measured". **Implemented in code:** new shorts are
  suspended by default (`config.funding_verificado = False`); a short
  may open only with verified funding and a rate present that cycle.
  Already-open shorts are still managed and closed normally.
  **Provisional marking implemented and verified 2026-12-15** — this
  closes P0.3 on the suspension branch. The one canonical text lives
  in `portao.MARCA_PNL_SHORT_PROVISORIO` ("Short P&L in this result
  is provisional — funding term unknown (gate P0.3, PORTAO.md): the
  Binance futures funding endpoint is region-blocked from the cloud
  runner, funding was never measured or applied, and new shorts are
  suspended until a funding source is verified.") and every report
  that shows a return/total value containing shorts carries it,
  verified in: the agent self-assessment (`autoavaliacao.py`, when
  the history has a `short`/`funding` row); the financial report
  summary and HTML (`relatorio_financeiro.py`:
  `shorts`/`pnl_short_provisorio`/`marca_pnl_short`); the backtest
  result (`backtest.py`: `pnl_short_provisorio` + `marca_pnl_short`,
  also aggregated in walk-forward); the backtest HTML report
  (`relatorio.py`); and the CLI prints (`main.py`: backtest,
  three-number comparison, walk-forward, financial report, and the
  cycle print when the wallet holds an open short or its history
  has a `short`/`funding` row). The docs carry the same marking
  (`README.md`, `README.pt-BR.md`, `RELATORIO_TESE.md`,
  `STRATEGY.md`); the controle-v2 +5.82% headline contains no short
  P&L (`permitir_short=False`) and is stated as such. Tests:
  `tests/test_marca_provisorio_p0_3.py`. No report shows short P&L
  unmarked; a result with no shorts shows no mark.
- **P0.4 Comparisons implemented.** Buy-and-hold and DCA exist in code
  and are reported for the same period from the same command, with the
  DCA method documented (amount and frequency). **Implemented
  2026-12-15:** `backtest.rodar_comparacao` and the `backtest` CLI
  print the three numbers (thesis, buy-and-hold, weekly DCA of 0.4%
  of capital per coin) over the same period from one command, same
  engine and fees; the rulers also run live as sleeves.
- **P0.5 Reconciled accounting, single threshold.** Fees recorded =
  fees actually deducted from cash; short-close P&L net of fees; one
  source of truth for buy/sell thresholds, with docs and code aligned;
  risk governor in code (pause new buys on > 10% drawdown in a day,
  alerts at > 15% in 3 days and capital < 85% for 5+ days).
  **Governor implemented 2026-12-15** (`src/simulador/governador.py`,
  thresholds in `config.py`, tests `tests/test_governador.py`): every
  cycle, each thesis wallet is judged on its `evolucao.csv` value
  history before deciding; a > 10% fall from the 24h peak pauses new
  buys for that cycle (sells, stops and take-profit still run), the
  72h and below-85%-for-5-days alerts are recorded in the history.
  The ruler sleeves are exempt — pausing a benchmark would corrupt
  the comparison. **Fee reconciliation and single threshold source
  implemented 2026-12-15:** fee rates and the minimum expected gain
  live only in `config.py` (`Config.custo_trade`); the duplicated
  agente constants and the dead global SCORE_COMPRA/SCORE_VENDA
  (75/50, contradicting controle-v2's frozen 60/55) are removed —
  `agente.VARIANTES` is the only buy/sell threshold source. A long
  sell/take-profit now records the fee on the position's actual
  value (it recorded the fixed US$ 0.60 slice fee), a buy paused
  for low expected gain records no fee (12 phantom-fee rows had
  inflated the live accumulated fees), and short-close P&L is net
  of fees and equals the round-trip cash change
  (`tests/test_reconciliacao_taxas.py`). Historical rows keep the
  fees recorded at the time — they are history, not rewritten; the
  phantom/slice-fee distortion in past accumulated-fee totals is
  bounded (phantom rows total US$ 7.20 across sleeves) and stated
  here rather than silently corrected.

While P0 had not passed: no thesis was evaluated, no thesis was
swapped for performance, and testnet was not discussed. P0 closing
(below) changes none of that by itself — thesis evaluation and
swaps still need the P1 sample and the pre-registered swap rule,
and testnet still waits for P1.

**Current status (2026-12-15): P0 is CLOSED, on the
provisional-marking branch of P0.3.** Every P0 item is implemented
as recorded above: the backtest runs the live engine and the
headline numbers were re-run on recorded data with that engine
(P0.1); price-source recording, no source mixing, closed-candle
discipline and the per-coin cap / reserve stacking fix (P0.2); new
shorts suspended in code with historical short P&L marked
provisional — funding term unknown in every report that shows it,
verified 2026-12-15 (P0.3); the buy-and-hold and DCA rulers live
and in the same-period three-number report (P0.4); and fee
reconciliation, the single threshold source and the risk governor
running every cycle (P0.5). Measurement is now reliable enough to
judge on — which is all P0 ever claimed. **P1 remains OPEN:** it
still needs at least 30 live days, at least 30 closed trades per
thesis evaluated, and a corrected backtest in at least two disjoint
regimes beating buy-and-hold and DCA in each (plus the live
consistency conditions below); P2 (mandatory ≥ 14-day testnet)
comes only after P1. Closing P0 authorises nothing: no real money,
no mainnet, paper trading only, and real money could only ever be
discussed after P1 + P2 with a new express decision by the owner.

## P1 — Thesis evidence (only after P0)

- **P1.1 Minimum live sample:** at least **30 live days** with the
  corrected engine **and** at least **30 closed trades** (not opened)
  per thesis evaluated. Evaluating earlier means the thesis stays
  under observation, with no decision. **Sample clock and collector,
  registered 2026-12-15 before the sample completes:** the clock
  starts at the P0 closure instant (2026-12-15 19:16 UTC, commit
  `3c03322`); cycles and closed trades before it ran under the
  uncorrected engine and do not count. `python -m simulador.main
  portao-p1` collects the evidence mechanically from `state/`
  (`src/simulador/evidencia_p1.py`): whole 24h periods between the
  sample start and the latest recorded cycle (silence cannot inflate
  the count; the largest gap between recorded cycles is reported),
  closed trades = `venda` rows in the window, live return/drawdown/
  worst-24h-day from the first cycle in the window, the buy-and-hold
  and DCA rulers over the same window, and whether the risk governor
  actually paused buys. Missing files reach the gate as missing
  evidence (failure); malformed rows fail loudly.
- **P1.2 Out-of-sample, more than one regime:** corrected backtest in
  at least **two disjoint periods** (e.g. a falling window and a
  rally/sideways window), each with walk-forward train/test. Passes
  when, **in each period**: net-of-fees return positive; better than
  buy-and-hold **and** DCA in the same period; max drawdown < 20%;
  Sharpe > 0.5; walk-forward test no more than 10 p.p. worse than
  train. **First two-period run, 2026-12-15 — P1.2 NOT met.** The
  second window was chosen by rule, not by result: the 121 closed
  daily closes immediately preceding the P0.1 snapshot
  (`data/recorded/binance-20coins-121d-ate-2026-08-15.json`,
  2026-04-17..2026-08-15 UTC, recorded with
  `backtest --days 121 --ate 2026-08-15 --gravar-snapshot …`;
  controle-v2, same engine/fees, no short P&L). It turned out to be
  another falling regime, and the thesis lost money in it:
  **−3.66%** (128 trades, fees US$ 76.33, max drawdown 6.0%,
  Sharpe −1.27, walk-forward train −0.4% / test −3.25%) vs
  buy-and-hold −16.57% and DCA −7.81%. Beating both rulers while
  losing money does not pass P1.2 — the positive-return and Sharpe
  conditions fail in this period. The P0.1 window
  (2026-08-16..2026-12-14) passes its P1.2 conditions (+5.82% vs
  −28.77%/−32.29%, drawdown 7.88%, Sharpe 1.48, walk-forward
  difference −7.49 p.p.), but one passing crash window plus one
  failing earlier window is not two-regime evidence, and at that
  point no rally/sideways window had been tested yet. Picking
  further windows until one passes would be cherry-picking; any
  additional period must be chosen by a rule stated before its
  result is seen.
  **Pre-registered diagnostic regime sweep, 2026-12-15 — stated
  here before any new data was fetched.** Both recorded periods are
  falling regimes, so the long leg has never been tested outside a
  fall. This sweep is diagnostic only: a third window **cannot
  rescue P1.2 for the current thesis** — the second period already
  failed and stays recorded above, whatever the sweep finds. Its
  value is to test the long leg in a non-falling regime and inform
  the next thesis version; it is not gate progress and must not be
  reported as such. The rule, mechanical and fixed in advance
  (`src/simulador/regime_p1.py`, tests `tests/test_regime_p1.py`):
  (1) Candidate blocks are the disjoint blocks of 121 closed daily
  closes immediately preceding the second recorded period, walking
  backwards: 2025-12-17..2026-04-16, 2025-08-18..2025-12-16,
  2025-04-19..2025-08-17, 2024-12-19..2025-04-18,
  2024-08-20..2024-12-18, 2024-04-21..2024-08-19 (UTC; each block
  121 closes, disjoint from its neighbours and from both recorded
  periods). (2) Sweep at most these 6 blocks, in that order, and no
  others under this rule. (3) A block's regime is classified
  **only** by the buy-and-hold ruler's net return over the traded
  period (same engine, same fees, `buy_and_hold` variant; the
  thesis is not run during the sweep, so its result cannot
  influence the choice). (4) Select the **first** swept block with
  buy-and-hold ≥ 0% (non-falling: rally/sideways). (5) Report the
  buy-and-hold return of every swept block, including rejected
  ones. (6) Only after selection, run the thesis (controle) on the
  selected block exactly once, with the full comparison and
  walk-forward, and record the result whatever it is. (7) A block
  is incomplete if any of the 20 default coins is missing or any
  series has other than 121 closes (a newer coin may not exist in
  2024): nothing is invented, filled, substituted or dropped to
  complete it; an incomplete block counts as swept, is not
  selectable, its reason is recorded, and the sweep continues to
  the next block within the 6-block cap. Complete swept blocks are
  recorded as snapshots under `data/recorded/` so the
  classification and any thesis run can be re-run exactly. (8) If
  none of the 6 blocks is selectable (all falling or incomplete),
  record that and stop — the thesis is run on none of them.
  **Sweep run, 2026-12-15:** three blocks were swept before the
  first non-falling one; every swept block was complete (20 coins ×
  121 closes, recorded under `data/recorded/`). Buy-and-hold by
  block, in sweep order: 2025-12-17..2026-04-16 **−24.04%**
  (falling, rejected); 2025-08-18..2025-12-16 **−37.32%** (falling,
  rejected); 2025-04-19..2025-08-17 **+19.59%** (non-falling,
  selected — the sweep stopped there, as registered). The thesis
  was then run once on the selected block from its recorded
  snapshot (`data/recorded/binance-20coins-121d-ate-2025-08-17.json`,
  `backtest --snapshot … --walk-forward`; controle-v2, same
  engine/fees, no short P&L): **+5.34%** (272 trades, fees
  US$ 164.11, max drawdown 14.05%, Sharpe 0.87, walk-forward train
  −4.71% / test +7.10%, difference +11.81 p.p.) vs buy-and-hold
  **+19.59%** and DCA **+22.80%**. Against the P1.2 conditions for
  that period: positive return, drawdown < 20%, Sharpe > 0.5 and
  the walk-forward tolerance pass; **beating buy-and-hold and DCA
  fails, by a wide margin** — in a rally the thesis captured about
  a quarter of the ruler's gain, with 272 trades and US$ 164.11 in
  fees. So the diagnostic answer is negative: the long leg makes
  money in a rally but badly underperforms simply holding or
  DCA-ing. P1.2 remains **NOT met** (the second recorded period
  still fails, and this third period fails the ruler conditions);
  nothing here is gate progress. What it informs is the next
  thesis version: whatever replaces controle-v2 must explain why
  it would keep up with the rulers when the market rises, not only
  lose less when it falls.
- **P1.3 Live consistency:** over the 30+ live days, net return
  positive, better than buy-and-hold and DCA in the same period, max
  drawdown < 20%, and no day losing more than 10% without the risk
  governor having paused new buys.
- **What does not count as evidence:** 10 days of paper trading; any
  window under 30 days / 30 closed trades; beating buy-and-hold only by
  sitting in cash through a crash; numbers from the old backtest
  engine; short P&L without funding; the "best sleeve" picked after
  seeing the results without a multiple-comparisons correction.

## Thesis swaps — pre-registered rule

The old rule ("a thesis the analysis shows losing must be discarded and
replaced") is revoked: with no minimum sample it ordered swaps on days
of noise. A swap is allowed only when **all** of these hold
(`portao.troca_de_tese_permitida`):

1. **Minimum sample:** the thesis to discard has ≥ 30 closed trades
   **and** ≥ 14 days of live comparison against the candidate(s), same
   period, same coins.
2. **Significant difference:** the candidate beats the current thesis
   by **more than 2 p.p.** of net return in the period **and** the
   current thesis is net negative in that period.
3. **Candidate evidence:** the candidate has a corrected (P0) backtest
   positive in at least two periods — never a candidate that lost its
   backtest.
4. **Frozen, versioned theses:** a swap creates a **new version**
   (`controle-v2` → `controle-v3`), never an in-place mutation. The old
   version's name, wallet and open positions stay intact in the
   history; the new version starts with its own wallet; open positions
   of the old version are managed by the old rules until they close.
   Current versions are frozen in `agente.VARIANTES` (`versao` field).
5. **Record:** every swap records date, sample (trades, days), both
   theses' numbers, the test applied and the reason — without erasing
   the previous version.

Explicit blocks: no swap under 14 days or 30 closed trades, however big
the loss; no swap decided in a window of hours; no swap to a thesis
without a corrected backtest; no swap during P0.

## Candidate controle_v3_candidato — pre-registered 2026-12-15

Registered here, with its parameters frozen in `agente.VARIANTES`,
**before any backtest of this candidate was run**. Diagnosis it
tests: in the rally diagnostic above, controle-v2 made +5.34% vs
buy-and-hold +19.59% with 272 trades and US$ 164.11 in fees — the
narrow 60/55 hysteresis churns and the +10% take-profit caps the
winners, so exposure is repeatedly cut in a rising market.

- **The single candidate** (`controle_v3_candidato-v1`, backtest
  only, not in `SLEEVES`, never live, not adopted): identical to
  controle-v2 except sell below score 45 instead of 55 and no
  take-profit. Same entry (buy ≥ 60), long only, same per-coin cap,
  reserve floor, fees, slippage and momentum filter. No parameter
  grid, no variants of the candidate.
- **Evaluation, exactly once per recorded snapshot**, all five
  recorded regimes, same engine/fees, with walk-forward and the
  buy-and-hold/DCA rulers: the P0.1 window
  (`binance-20coins-121d-2026-12-15.json`), period 2
  (`…-ate-2026-08-15.json`), and the three swept diagnostic blocks
  (`…-ate-2026-04-16.json`, `…-ate-2025-12-16.json`,
  `…-ate-2025-08-17.json`). Every result is reported, including
  failures; no snapshot may be dropped after seeing results.
- **Qualification criteria (all required)** for the candidate to be
  eligible even to request a live sleeve comparison under the swap
  rule above: (a) net return positive in at least two of the five
  periods (the swap rule's candidate-evidence floor); (b) max
  drawdown below 20% in every period; (c) in the rally block
  (2025-04-19..2025-08-17) it beats controle-v2's +5.34% — the
  specific failure it was designed against. If any criterion fails,
  the candidate is discarded as registered; retuning it under this
  registration is forbidden (a different candidate needs a new
  pre-registration and counts as another comparison).
- **Honest limits:** the candidate was designed after seeing
  controle-v2's results on these same periods, so this evaluation
  is in-sample for the design choice. Passing qualifies it only
  for the live comparison the swap rule requires (≥ 14 days, ≥ 30
  closed trades of the current thesis, > 2 p.p. ahead with the
  current thesis negative); it is not P1.2 evidence, does not move
  the P1 sample clock, and authorises no live change by itself.
- **Evaluation run, 2026-12-15 — candidate DISCARDED.** Run exactly
  as registered (pre-registration commit `70ad2c7` published before
  the first candidate backtest; same engine/fees, walk-forward,
  rulers). Net return / max drawdown / trades / fees / Sharpe /
  walk-forward train→test, vs buy-and-hold and DCA:
  P0.1 window **+3.68%** / 12.27% / 51 / US$ 31.22 / 0.71 /
  +5.29%→−0.74% (BH −28.77%, DCA −32.29%); period 2 **−6.80%** /
  9.96% / 58 / US$ 33.84 / −1.58 / −2.94%→−4.37% (BH −16.57%,
  DCA −7.81%); 2025-12-17..2026-04-16 **−6.49%** / 11.83% / 63 /
  US$ 36.17 / −1.05 / −8.04%→−0.82% (BH −24.04%, DCA −2.28%);
  2025-08-18..2025-12-16 **−28.49%** / 28.67% / 91 / US$ 50.58 /
  −4.07 / −20.83%→−4.73% (BH −37.32%, DCA −24.69%); rally block
  2025-04-19..2025-08-17 **+0.91%** / 17.61% / 95 / US$ 55.66 /
  0.28 / −7.86%→+5.95% (BH +19.59%, DCA +22.80%). Against the
  registered criteria: (a) positive in 2 of 5 periods — met, barely;
  (b) drawdown < 20% in every period — **failed** (28.67%);
  (c) rally block beats controle-v2's +5.34% — **failed** (+0.91%).
  The hypothesis is refuted as registered: churn did fall (272→95
  trades, fees US$ 164.11→55.66 in the rally block) but returns got
  worse, not better — holding through score 45–55 keeps losers
  longer and removing the take-profit gives gains back. The
  candidate is discarded, not retuned; its frozen parameters stay
  in `VARIANTES` only as the record of what was tested, still never
  live. What the next candidate must explain is now sharper: the
  rally undercapture is not mainly churn/fees — entry timing or
  position sizing, not exit width, is where the ruler's gain is
  being missed. P1 remains open on the live sample; nothing here
  is gate progress.

## Candidate controle_posicao_candidato — pre-registered 2026-12-15

Registered here, with its parameters frozen in `agente.VARIANTES`,
**before any backtest of this candidate was run**. It is the second
candidate, registered after `controle_v3_candidato` above was
evaluated and discarded; it counts as another comparison. Diagnosis
it tests: the discarded candidate refuted the churn/fees explanation
of the rally undercapture (+5.34% vs buy-and-hold +19.59% in the
rally block) — what remains is entry timing or position sizing. This
candidate tests position sizing alone: controle-v2 buys a 4% slice
per qualifying coin, so when only a few of the 20 coins pass the
score/momentum filters at once, most of the 80% investable envelope
sits in USDC while the buy-and-hold ruler is 80% invested from day
one; in a rally that idle cash is exactly the ruler's gain being
missed, and in a fall the same concentration should hurt — which is
what the drawdown criterion below is there to catch.

- **The single candidate** (`controle_posicao_candidato-v1`,
  backtest only, not in `SLEEVES`, never live, not adopted):
  identical to controle-v2 except the per-coin buy slice is 8% of
  initial capital instead of 4% (`max_por_moeda_pct: 0.08`, a
  per-variant override; the config default stays 4% for every live
  thesis and ruler). Same entry (buy ≥ 60), same exit (sell < 55),
  same +10% take-profit, long only, same 20% stablecoin reserve
  floor (total exposure still capped at 80% — a larger slice only
  concentrates the same envelope in fewer coins), same fees,
  slippage and momentum filter. No parameter grid, no variants of
  the candidate.
- **Evaluation, exactly once per recorded snapshot**, all five
  recorded regimes, same engine/fees, with walk-forward and the
  buy-and-hold/DCA rulers: the P0.1 window
  (`binance-20coins-121d-2026-12-15.json`), period 2
  (`…-ate-2026-08-15.json`), and the three swept diagnostic blocks
  (`…-ate-2026-04-16.json`, `…-ate-2025-12-16.json`,
  `…-ate-2025-08-17.json`). Every result is reported, including
  failures; no snapshot may be dropped after seeing results.
- **Qualification criteria (all required)** for the candidate to be
  eligible even to request a live sleeve comparison under the swap
  rule above — the same criteria as the previous candidate:
  (a) net return positive in at least two of the five periods (the
  swap rule's candidate-evidence floor); (b) max drawdown below
  20% in every period; (c) in the rally block
  (2025-04-19..2025-08-17) it beats controle-v2's +5.34% — the
  specific failure it was designed against. If any criterion fails,
  the candidate is discarded as registered; retuning it under this
  registration is forbidden (a different candidate needs a new
  pre-registration and counts as another comparison).
- **Honest limits:** the candidate was designed after seeing
  controle-v2's and the first candidate's results on these same
  periods, so this evaluation is in-sample for the design choice,
  and it is the second comparison against the same five snapshots.
  Passing qualifies it only for the live comparison the swap rule
  requires (≥ 14 days, ≥ 30 closed trades of the current thesis,
  > 2 p.p. ahead with the current thesis negative); it is not P1.2
  evidence, does not move the P1 sample clock, and authorises no
  live change by itself.

- **Evaluation run, 2026-12-15 — candidate DISCARDED.** Run exactly
  as registered (pre-registration commit `f6734b7` published before
  the first candidate backtest; same engine/fees, walk-forward,
  rulers). Net return / max drawdown / trades / fees / Sharpe /
  walk-forward train→test, vs buy-and-hold and DCA:
  P0.1 window **+7.99%** / 12.18% / 86 / US$ 104.46 / 1.41 /
  +9.84%→−1.49% (BH −28.77%, DCA −32.29%); period 2 **−2.53%** /
  7.77% / 94 / US$ 112.40 / −0.52 / +1.36%→−2.31% (BH −16.57%,
  DCA −7.81%); 2025-12-17..2026-04-16 **−10.20%** / 16.04% / 94 /
  US$ 110.86 / −1.81 / −12.06%→+0.64% (BH −24.04%, DCA −2.28%);
  2025-08-18..2025-12-16 **−21.82%** / 21.99% / 90 / US$ 104.87 /
  −4.01 / −10.95%→−8.36% (BH −37.32%, DCA −24.69%); rally block
  2025-04-19..2025-08-17 **+6.85%** / 12.71% / 131 / US$ 158.08 /
  0.99 / −4.81%→+10.51% (BH +19.59%, DCA +22.80%). Against the
  registered criteria: (a) positive in 2 of 5 periods — met;
  (b) drawdown < 20% in every period — **failed** (21.99% in
  2025-08-18..2025-12-16); (c) rally block beats controle-v2's
  +5.34% — met (+6.85%). The sizing hypothesis is therefore only
  half right as registered: doubling the slice did capture more of
  the rally (+5.34%→+6.85%, drawdown 14.05%→12.71%) and more of
  the P0.1 window (+5.82%→+7.99%), but the same concentration
  deepened the worst falling block past the 20% drawdown line, so
  the candidate is discarded, not retuned; its frozen parameters
  stay in `VARIANTES` only as the record of what was tested, still
  never live. What the next candidate must explain is sharper
  still: exposure helps exactly where the thesis already works and
  hurts where it does not, so the missing piece is discriminating
  the two — entry timing/regime discrimination, not exit width
  (first candidate) and not unconditional size (this one). P1
  remains open on the live sample; nothing here is gate progress.

## Candidate controle_regime_candidato — pre-registered 2026-12-15

Registered here, with its parameters frozen in `agente.VARIANTES`,
**before any backtest of this candidate was run**. It is the third
candidate, registered after `controle_v3_candidato` and
`controle_posicao_candidato` above were evaluated and discarded; it
counts as another comparison. Diagnosis it tests: the sizing
candidate showed exposure helps exactly where the thesis already
works and hurts where it does not — the 8% slice captured more of
the rally (+5.34%→+6.85%) but deepened the worst falling block
past the 20% drawdown line (21.99%). What is missing is
discriminating the two regimes, so this candidate keeps the 8%
slice only while the broad market is rising and pauses new entries
while it is falling.

- **The single candidate** (`controle_regime_candidato-v1`,
  backtest only, not in `SLEEVES`, never live, not adopted):
  identical to `controle_posicao_candidato` (buy ≥ 60, sell < 55,
  +10% take-profit, long only, 8% per-coin slice, same 20%
  stablecoin reserve floor, fees, slippage and momentum filter)
  except a new buy additionally requires a favourable market
  regime: the median 7-day momentum across the scored monitored
  coins that cycle must be ≥ 0%
  (`regime_momentum_mediano_minimo_pct: 0.0`). Sells, stops and
  take-profit run normally in any regime; only entries pause, and
  a paused signal is recorded with its reason. If no coin could be
  scored, the gate fails closed. No parameter grid, no variants of
  the candidate.
- **Evaluation, exactly once per recorded snapshot**, all five
  recorded regimes, same engine/fees, with walk-forward and the
  buy-and-hold/DCA rulers: the P0.1 window
  (`binance-20coins-121d-2026-12-15.json`), period 2
  (`…-ate-2026-08-15.json`), and the three swept diagnostic blocks
  (`…-ate-2026-04-16.json`, `…-ate-2025-12-16.json`,
  `…-ate-2025-08-17.json`). Every result is reported, including
  failures; no snapshot may be dropped after seeing results.
- **Qualification criteria (all required)** for the candidate to be
  eligible even to request a live sleeve comparison under the swap
  rule above — the same criteria as the previous candidates:
  (a) net return positive in at least two of the five periods (the
  swap rule's candidate-evidence floor); (b) max drawdown below
  20% in every period; (c) in the rally block
  (2025-04-19..2025-08-17) it beats controle-v2's +5.34% — the
  specific failure it was designed against. If any criterion fails,
  the candidate is discarded as registered; retuning it under this
  registration is forbidden (a different candidate needs a new
  pre-registration and counts as another comparison).
- **Honest limits:** the candidate was designed after seeing
  controle-v2's and both discarded candidates' results on these
  same periods, so this evaluation is in-sample for the design
  choice, and it is the third comparison against the same five
  snapshots. Passing qualifies it only for the live comparison the
  swap rule requires (≥ 14 days, ≥ 30 closed trades of the current
  thesis, > 2 p.p. ahead with the current thesis negative); it is
  not P1.2 evidence, does not move the P1 sample clock, and
  authorises no live change by itself.
- **Evaluation run, 2026-12-15 — candidate DISCARDED.** Run exactly
  as registered (pre-registration commit `76b8cc3` published before
  the first candidate backtest; same engine/fees, walk-forward,
  rulers). Net return / max drawdown / trades / fees / Sharpe /
  walk-forward train→test, vs buy-and-hold and DCA:
  P0.1 window **+12.04%** / 8.74% / 66 / US$ 81.06 / 2.07 /
  +12.27%→−0.23% (BH −28.77%, DCA −32.29%); period 2 **−1.31%** /
  5.22% / 53 / US$ 63.40 / −0.32 / −0.75%→−1.84% (BH −16.57%,
  DCA −7.81%); 2025-12-17..2026-04-16 **−11.10%** / 15.17% / 90 /
  US$ 105.97 / −2.10 / −12.73%→+1.52% (BH −24.04%, DCA −2.28%);
  2025-08-18..2025-12-16 **−26.19%** / 26.37% / 80 / US$ 92.25 /
  −5.50 / −14.02%→−8.58% (BH −37.32%, DCA −24.69%); rally block
  2025-04-19..2025-08-17 **+5.67%** / 12.69% / 118 / US$ 142.25 /
  0.89 / −5.18%→+10.38% (BH +19.59%, DCA +22.80%). Against the
  registered criteria: (a) positive in 2 of 5 periods — met;
  (b) drawdown < 20% in every period — **failed** (26.37% in
  2025-08-18..2025-12-16, worse than the sizing candidate's
  21.99%); (c) rally block beats controle-v2's +5.34% — met,
  barely (+5.67%, below the sizing candidate's +6.85%). The regime
  gate as registered therefore does not discriminate where it
  matters: it clearly helped the P0.1 window (+7.99%→+12.04%,
  drawdown 12.18%→8.74%) and period 2, but in the deep falling
  block pausing entries did not contain the drawdown — positions
  already open ride the fall, and re-entries on bear-market
  bounces (median 7-day momentum briefly ≥ 0 inside a downtrend)
  re-concentrate at 8% into the next leg down. The candidate is
  discarded, not retuned; its frozen parameters stay in
  `VARIANTES` only as the record of what was tested, still never
  live. What the next candidate must explain is sharper still:
  entry-side discrimination alone cannot fix a drawdown that is
  mostly open positions riding a falling market — the exit/risk
  side (how fast exposure is cut once the regime turns, not only
  whether new exposure opens) is where the falling block is lost,
  without giving back the rally capture the 8% slice proved.
  P1 remains open on the live sample; nothing here is gate
  progress.

## Candidate controle_saida_regime_candidato — pre-registered 2026-12-15

Registered here, with its parameters frozen in `agente.VARIANTES`,
**before any backtest of this candidate was run**. It is the fourth
candidate, registered after `controle_v3_candidato`,
`controle_posicao_candidato` and `controle_regime_candidato` above
were evaluated and discarded; it counts as another comparison.
Diagnosis it tests: the regime candidate's entry gate helped two
windows but did not contain the deep falling block's drawdown
(26.37%, worse than the sizing candidate's 21.99%) — pausing entries
cannot fix a drawdown that is mostly positions already open riding a
falling market. What was missing is the exit/risk side: cutting
exposure when the regime turns, not only pausing new exposure.

- **The single candidate** (`controle_saida_regime_candidato-v1`,
  backtest only, not in `SLEEVES`, never live, not adopted):
  identical to `controle_regime_candidato` (buy ≥ 60, sell < 55,
  +10% take-profit, long only, 8% per-coin slice, same 20%
  stablecoin reserve floor, fees, slippage and momentum filter, new
  buys only while the median 7-day momentum across the scored
  monitored coins is ≥ 0%) except the regime also drives the exit:
  when that median falls below 0%
  (`regime_saida_momentum_mediano_pct: 0.0`), every open long is
  sold that cycle whatever its own score, recorded with its reason.
  If no coin could be scored, the median is unmeasured and no sale
  is forced (no evidence, no exit); entries still fail closed as
  registered for the previous candidate. No parameter grid, no
  variants of the candidate.
- **Evaluation, exactly once per recorded snapshot**, all five
  recorded regimes, same engine/fees, with walk-forward and the
  buy-and-hold/DCA rulers: the P0.1 window
  (`binance-20coins-121d-2026-12-15.json`), period 2
  (`…-ate-2026-08-15.json`), and the three swept diagnostic blocks
  (`…-ate-2026-04-16.json`, `…-ate-2025-12-16.json`,
  `…-ate-2025-08-17.json`). Every result is reported, including
  failures; no snapshot may be dropped after seeing results.
- **Qualification criteria (all required)** for the candidate to be
  eligible even to request a live sleeve comparison under the swap
  rule above — the same criteria as the previous candidates:
  (a) net return positive in at least two of the five periods (the
  swap rule's candidate-evidence floor); (b) max drawdown below
  20% in every period; (c) in the rally block
  (2025-04-19..2025-08-17) it beats controle-v2's +5.34% — the
  specific failure the candidate line was designed against, which
  the regime exit must not give back. If any criterion fails, the
  candidate is discarded as registered; retuning it under this
  registration is forbidden (a different candidate needs a new
  pre-registration and counts as another comparison).
- **Honest limits:** the candidate was designed after seeing
  controle-v2's and all three discarded candidates' results on
  these same periods, so this evaluation is in-sample for the
  design choice, and it is the fourth comparison against the same
  five snapshots. Passing qualifies it only for the live comparison
  the swap rule requires (≥ 14 days, ≥ 30 closed trades of the
  current thesis, > 2 p.p. ahead with the current thesis negative);
  it is not P1.2 evidence, does not move the P1 sample clock, and
  authorises no live change by itself.

- **Evaluation run, 2026-12-15 — candidate QUALIFIED for a live
  comparison request (not adopted, not live).** Run exactly as
  registered (pre-registration commit `e807bf8` published before
  the first candidate backtest; same engine/fees, walk-forward,
  rulers). Net return / max drawdown / trades / fees / Sharpe /
  walk-forward train→test, vs buy-and-hold and DCA:
  P0.1 window **+14.02%** / 5.83% / 108 / US$ 131.79 / 2.59 /
  +13.96%→+0.06% (BH −28.77%, DCA −32.29%); period 2 **−7.60%** /
  8.22% / 130 / US$ 154.98 / −2.74 / −0.32%→−7.32% (BH −16.57%,
  DCA −7.81%); 2025-12-17..2026-04-16 **−6.73%** / 8.53% / 161 /
  US$ 192.09 / −1.52 / −6.82%→−0.42% (BH −24.04%, DCA −2.28%);
  2025-08-18..2025-12-16 **−13.91%** / 14.66% / 92 / US$ 108.39 /
  −3.47 / −4.27%→−5.04% (BH −37.32%, DCA −24.69%); rally block
  2025-04-19..2025-08-17 **+10.25%** / 13.01% / 213 / US$ 257.12 /
  1.51 / −5.28%→+15.62% (BH +19.59%, DCA +22.80%). Against the
  registered criteria: (a) positive in 2 of 5 periods — met;
  (b) drawdown < 20% in every period — met (worst 14.66%, where
  the entry-only regime candidate reached 26.37%); (c) rally block
  beats controle-v2's +5.34% — met (+10.25%, also above the sizing
  candidate's +6.85% and the entry-only regime candidate's
  +5.67%). The exit-side hypothesis is therefore supported as
  registered: cutting exposure when the median regime turns
  contained every falling block's drawdown without giving back
  the rally capture. Honest limits stay: this is the fourth
  in-sample comparison against the same five snapshots, three of
  five periods are still net negative, the rally capture still
  trails both rulers by a wide margin, and the regime exit churns
  (213 trades, US$ 257.12 fees in the rally block — whipsaw is the
  price of the fast exit). Passing qualifies the candidate only
  to *request* the live sleeve comparison the swap rule requires
  (≥ 14 days, ≥ 30 closed trades of the current thesis, > 2 p.p.
  ahead with the current thesis negative, before any swap could
  even be considered); adding it as a live sleeve is the owner's
  decision, requested with this record — until then it stays
  backtest-only, not in `SLEEVES`. It is not P1.2 evidence, does
  not move the P1 sample clock, and authorises no live change or
  real money by itself. P1 remains open on the live sample.

## Live comparison: controle_saida_regime_candidato — registered 2026-12-15

Decision, expressly approved by the owner on 2026-12-15
(23:20 America/Sao_Paulo): **yes** — the qualified candidate
enters as a live **paper comparison sleeve**, in parallel, in its
own fictional US$ 10,000 wallet, **without replacing the current
thesis** and with no real money. This is parallel selection with
criteria fixed in advance; the backtest qualification above is not
adoption evidence.

Criteria registered here **before its first live cycle**:

- **Sample floor (P1):** the comparison is judged only after
  **≥ 30 live days and ≥ 30 closed trades** of the candidate
  sleeve, counted from its first live cycle. Before that floor,
  no success or failure is declared, whatever the interim numbers.
  The live-comparison clock starts when the first live cycle
  commits the sleeve's state under
  `state/sleeves/controle_saida_regime_candidato/`; in no case is
  a thesis swap considered before **≥ 14 live days** and the
  registered gate criteria above.
- **Success (all required):** over that same live window, net of
  all fees and slippage, the candidate (a) beats the buy-and-hold
  ruler, (b) beats the DCA ruler, and (c) beats the current
  thesis (controle) — each measured over the identical window.
  Meeting all three makes it eligible to be *considered* as a
  successor thesis under the swap rule; it does not adopt it, and
  any swap still needs the owner's express decision.
- **Failure:** if the sample floor is reached and any of (a)–(c)
  fails, the candidate is discarded as a successor (it may keep
  running as a recorded comparison only if a new registration
  says so); it is not retuned under this registration.
- **P0 rules stay in force:** funding is unverified, so **no new
  shorts** — the candidate is long-only by construction
  (`permitir_short: False`), and the suspension applies to every
  sleeve. Same engine, fees, reserve floor and caps as registered
  for the candidate; parameters frozen as
  `controle_saida_regime_candidato-v1`.
- **Honest limits:** one live window is one regime; beating the
  rulers and the current thesis in it is necessary, not proof of
  edge. This comparison does not move the P1 sample clock of the
  current thesis, is not P1.2 evidence, and authorises no real
  money — P1, P2 (testnet) and an express owner decision still
  gate anything real.

## P2 — Mandatory testnet (only after P1)

Testnet does not depend on any paper-trading result. It exists to test
real execution — orders, partial fills, rejections, exchange downtime,
keys, limits — which the simulator by construction cannot test.

- **Minimum duration:** 14 days on the exchange testnet with fake
  money, running the same decision code as the simulator, adapted only
  in the execution layer.
- **Safety prerequisites** (see `PLANO_SEGURANCA.md` and
  `PLANO_FUTURO.md`): account + identity verification done by the
  owner; trade-only API key with withdrawals off; IP whitelist;
  sub-wallet only for trading; hard limits (per-coin caps, reserve
  floor, stops, daily loss limit, kill switch); pinned dependencies;
  tests gating deploys.
- **Passes when:** 14 days with no unexplained execution failure; testnet
  behaviour replicates the simulator (same decisions and sizes, within
  real fill/slippage tolerance); no day above the daily loss limit;
  kill switch tested and working.
- **Fails when:** any execution failure without an identified, fixed
  cause; systematic divergence from the simulator; or a kill-switch
  trip on loss — then it is back to the simulator and the thesis is
  reviewed.

Only after P2 passes may real money be discussed — starting with the
minimum amount the owner accepts losing in full, growing only with
consistent wins (3 losing days in a row → back to testnet, thesis
redone). That decision is the owner's, express and new; this gate
never takes it.

## Initial fictitious capital: evaluated, kept at US$ 10,000 (2026-12-16)

The owner authorized raising the initial fictitious capital if
technically viable. Evaluated and **not raised**, because it would
not improve measurement:

- Sizing, reserve, stops and fees are all proportional: 4% per coin
  (8% candidate), 20% reserve, 0.15% long / 0.10% short total cost.
  Percentage returns and every decision are therefore
  scale-invariant — a US$ 100k wallet would take the identical
  trades and show the identical % curve, only with larger numbers.
- No minimum-notional distortion exists at US$ 10k: a normal long
  is US$ 400 (fee US$ 0.60), a DCA buy is US$ 40 (fee US$ 0.06),
  both far above exchange minimum notionals; cent rounding on a
  US$ 400 position is 0.0025%, negligible.
- A parallel larger-capital cohort would duplicate the same %
  trajectory, adding state and multiple-comparison noise with zero
  new information, and would not count toward the P1 sample or the
  candidate's 14-day comparison.

Revisit only if a future rule introduces absolute-dollar effects
(e.g. fixed per-order fees, minimum lots, or a daily loss limit in
dollars rehearsed for the real robot). Fictitious money only, as
always, until the project is finished.

## P0.3 funding measurement: OKX fallback added (2026-12-16)

Probe evidence (2026-12-16 ~17:07 -03, from the owner's machine):
Binance futures `/fapi/v1/premiumIndex` answers HTTP 451
(region-blocked, as on the cloud runner); Bybit 403 (country block);
Hyperliquid timed out. OKX public `/api/v5/public/funding-rate`
answered 200 for all four shortable coins (BTC +0.0089%/8h,
ETH -0.0019%/8h, BNB +0.0071%/8h, SOL +0.0094%/8h), same 8h period
and sign convention (positive: long pays short). Independent
cross-check the same hour: Gate.io BTC indicative +0.0088%/8h,
MEXC BTC +0.0082%/8h — OKX is in line with other venues.

Implemented: `buscar_funding_rates_com_fonte` tries Binance first,
falls back to OKX per coin, and every funding history row names its
source; OKX rows are labelled a proxy for the Binance rate the
future robot would pay, never the Binance rate itself. This starts
the P0.3 measurement only if the cloud cycles actually record a rate
every cycle — the >= 7 consecutive verified days are counted from
that record, not from this commit. Until then
`funding_verificado` stays False and **new shorts remain
suspended**; open shorts now accrue the measured proxy funding
instead of an unmeasured zero. Fictitious money only, as always.

## P2 testnet preparation: offline safety guard (2026-12-16)

Advance-front slice (owner-approved 2026-12-16) while the P1
evidence gate matures in market time: `src/simulador/testnet.py`
(tests: `tests/test_testnet.py`) is a pure, offline safety guard
for the future testnet execution layer. It makes no network calls,
holds no account, key or secret, and places no orders — it only
validates, fail-closed, with structured reasons:

- **Endpoint allowlist:** only `testnet.binance.vision` (spot) and
  `testnet.binancefuture.com` (futures) over https, exact host
  match; mainnet, demo, lookalike/subdomain-spoof and IP hosts,
  credentials, query/fragment and non-443 ports are refused. The
  demo hosts stay out until verified with evidence in a dated
  change.
- **Order intents** against the registered limits: per-coin cap
  (4% of capital, existing exposure included), stablecoin reserve
  floor (20%) on buys, shorts only in BTC/ETH/BNB/SOL at the 8%
  short cap with leverage refused above exactly 1x, and new shorts
  still refused while `funding_verificado` is False (P0.3).
  The daily loss limit (10% of capital) and a kill-switch flag
  block opening orders but never reduce-only closing orders, and a
  closing order may not exceed the existing position.
- **Idempotency:** a deterministic client order id derived from
  the intent fields plus the caller's per-decision reference, so a
  retry is recognised instead of duplicating an order.

This is preparation only, not P2 progress: P2 still comes only
after P1, still requires at least 14 testnet days, and the owner's
account/identity verification and any testnet key remain a later
real-person step that has not started. No mainnet, no real money,
thesis and gate rules untouched.

## P0.3 funding evidence collector (2026-12-16)

Advance-front slice (owner-approved 2026-12-16): the >= 7 consecutive
verified days are now counted mechanically from the committed record
by `src/simulador/evidencia_funding.py` (tests:
`tests/test_evidencia_funding.py`; run `python -m simulador.main
funding-evidencia`). A cycle counts only if it has an applied funding
row naming its source and no "not calculated" row; a cycle with no
funding rows (no open short) or a gap over 2h breaks the streak, so
silence cannot inflate it. Eligibility is reported only — the
collector never flips `funding_verificado`; that stays a dated
decision recorded here. First reading on the live record
(2026-12-16 ~22:05 UTC): streak of 2 covered cycles since 21:00 UTC,
4 applied OKX-proxy rows, 0 whole days, not eligible; new shorts
remain suspended. Fictitious money only, thesis and gate untouched.

## P0.3 provisional mark corrected to partly-measured (2026-12-16)

Advance-front slice (owner-approved 2026-12-16), found by reading
the live `portao-p1` output against the committed record: the
canonical provisional short-P&L mark still said funding "was never
measured or applied", but the cloud cycles have measured and
applied the OKX proxy rate since 2026-12-16 21:00 UTC (funding
evidence collector, same day: streak of 3 covered cycles, 6 applied
OKX-proxy rows, 0 whole days at the 23:02 UTC cycle). The mark in
`portao.MARCA_PNL_SHORT_PROVISORIO` now reads "provisional —
funding term only partly measured" — unmeasured before 2026-12-16, OKX proxy
applied since, not yet verified (needs >= 7 consecutive covered
days) — and every report surface inherits it from that one text.
Nothing else changed: `funding_verificado` stays False, new shorts
remain suspended, thesis and gate rules untouched, fictitious
money only.

## P2 testnet preparation: unsigned order payload builder (2026-12-16)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: `build_unsigned_order_payload` in
`src/simulador/testnet.py` translates an order intent into the
exchange-shaped payload the future P2 layer would send, but only by
re-running both guard checks itself (endpoint allowlist + intent
limits) and refusing — with the guard's reason codes — anything
either check rejects, including a book/endpoint mismatch (long book
on spot testnet, short book on futures testnet). The payload is a
rehearsal artifact: no timestamp, no signature, no credential, no
network call, no order placed; `notionalUsd` stays in dollars because
converting to base-asset quantity needs a live price and lot filters
that belong to the real P2 layer. Verified by 4 new tests with
hand-written literal payloads (277 tests green): approved US$ 400
spot buy exact and retry-stable, mainnet/kill-switch/over-cap
refused, book mismatch refused both ways, close-short rehearses on
futures even under the kill switch, and opening a new short is still
refused while funding is unverified (P0.3). This is preparation only,
not P2 progress: P2 still comes only after P1, still requires at
least 14 testnet days and the owner's later real-person account/key
step. No mainnet, no real money, thesis and gate rules untouched.

## P2 testnet preparation: notional-to-quantity conversion (2026-12-16)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: `convert_notional_to_quantity` in
`src/simulador/testnet.py` is the pure arithmetic half of turning a
guard-approved dollar notional into a base-asset quantity. Price and
lot filters (step size, min quantity, min notional) are supplied by
the caller — at P2, fetched from the testnet's own exchangeInfo;
nothing is invented, cached or fetched here, and no order is placed.
Quantity is floored to a whole multiple of the step size with Decimal
arithmetic, so the effective notional can never exceed the
guard-approved notional (the per-coin/short caps stay true after
conversion), and a floored quantity below min_qty/min_notional is
refused rather than rounded up. Verified by hand-computed literals
(US$ 400 at 30000, step 0.00001 -> 0.01333, effective 399.90) plus an
invariant oracle (effective <= approved, remainder < one step's
worth, quantity a whole step multiple) — not a re-derivation with
the implementation's own formula. Preparation only, not P2 progress:
P2 still comes only after P1, still requires at least 14 testnet
days and the owner's later real-person account/key step. No
mainnet, no real money, thesis and gate rules untouched; new shorts
remain suspended while funding is unverified (P0.3: 5 consecutive
covered cycles with the OKX proxy applied at the 2026-12-17 01:05
UTC cycle, 0 whole days, not eligible).

## P2 testnet preparation: quantity-sized rehearsal payload (2026-12-16)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: `build_unsigned_quantity_payload`
in `src/simulador/testnet.py` joins the two rehearsal halves — the
unsigned payload builder re-runs both guard checks (endpoint
allowlist + intent limits, book match) and the notional converter
floors the guard-approved notional to caller-supplied lot filters
(price, step size, min quantity, min notional; at P2, from the
testnet's own exchangeInfo). The payload now carries `quantity`
(what the exchange would receive), `effectiveNotionalUsd` (never
above the approved notional, so the caps stay true after sizing)
and the unspent `remainderUsd`; any guard or conversion refusal
propagates with its stable code and no payload is shaped. Verified
by hand literals (US$ 400 at 30000, step 0.00001 -> quantity
0.01333, effective 399.9, remainder 0.1, summing exactly to the
approved 400) plus refusal cases (over-cap, mainnet, below min
notional, new short while funding unverified); 281 tests green.
Preparation only, not P2 progress: P2 still comes only after P1,
still requires at least 14 testnet days and the owner's later
real-person account/key step. No mainnet, no real money, thesis
and gate rules untouched; new shorts remain suspended while
funding is unverified (P0.3: 5 consecutive covered cycles with the
OKX proxy applied at the 2026-12-17 01:05 UTC cycle, 0 whole days,
not eligible).

## P2 testnet preparation: exchangeInfo lot-filter extraction (2026-12-16)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: `extract_lot_filters` in
`src/simulador/testnet.py` reads the per-symbol entry shape the
testnet's exchangeInfo will publish at P2 (LOT_SIZE
minQty/maxQty/stepSize; MIN_NOTIONAL minNotional/notional or
NOTIONAL minNotional) from a caller-supplied dict — nothing is
fetched, cached or assumed, and a missing/duplicated/contradictory
filter, a non-TRADING status or an incoherent value is refused
rather than guessed. `build_unsigned_quantity_payload_from_exchange_info`
joins guard + floored converter + extracted filters, refuses
filters belonging to another symbol, and refuses a floored quantity
above maxQty instead of silently shrinking it. Verified by
hand-written spot/futures-shaped entries (US$ 400 at 30000, step
0.00001 -> quantity 0.01333, effective 399.9, remainder 0.1) plus
refusal cases; 284 tests green. Preparation only, not P2 progress:
P2 still comes only after P1, still requires at least 14 testnet
days and the owner's later real-person account/key step. No
mainnet, no real money, thesis and gate rules untouched; new
shorts remain suspended while funding is unverified (P0.3: 6
consecutive covered cycles with the OKX proxy applied at the
2026-12-17 02:06 UTC cycle, 0 whole days, not eligible).

## P2 testnet preparation: whole exchangeInfo document selection (2026-12-17)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: `select_symbol_entry` in
`src/simulador/testnet.py` selects one symbol's entry from a
caller-supplied whole exchangeInfo document (the shape the testnet
will publish at P2), refusing a non-dict document, a missing/non-list
"symbols", a malformed entry, an absent symbol and a duplicated
symbol rather than guessing which entry's filters win.
`build_unsigned_quantity_payload_from_exchange_info_document` joins
guard + selection + floored converter + extracted lot filters, with
the guard refusal still winning before the document is read.
Verified by hand-written documents (US$ 400 at 30000, step 0.00001
-> quantity 0.01333, effective 399.9, remainder 0.1) plus refusal
cases; 287 tests green. Preparation only, not P2 progress: P2 still
comes only after P1, still requires at least 14 testnet days and the
owner's later real-person account/key step. No mainnet, no real
money, thesis and gate rules untouched; new shorts remain suspended
while funding is unverified (P0.3: 7 consecutive covered cycles with
the OKX proxy applied at the 2026-12-17 03:07 UTC cycle, 0 whole
days, not eligible).

## P2 testnet preparation: PRICE_FILTER price validation (2026-12-17)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: `extract_price_filter` and
`validate_price_against_filter` in `src/simulador/testnet.py` close
the gap where the quantity rehearsal accepted any caller-supplied
price unchecked — the price must now satisfy the entry's own
PRICE_FILTER (tickSize/minPrice/maxPrice): positive, inside the
range and an exact whole multiple of the tick, refused rather than
rounded (rounding would silently change the guard-approved size).
A missing PRICE_FILTER is refused, never assumed, and
`build_unsigned_quantity_payload_from_exchange_info` (and therefore
the whole-document path) enforces it after the guard and the symbol
match. Verified by hand literals (tick 0.01: 30000 and 30000.01
accepted, 30000.005 off-tick refused, below-min/above-max refused)
plus missing-filter and incoherent-filter refusals; 290 tests
green. Preparation only, not P2 progress: P2 still comes only after
P1, still requires at least 14 testnet days and the owner's later
real-person account/key step. No mainnet, no real money, thesis and
gate rules untouched; new shorts remain suspended while funding is
unverified (P0.3: OKX proxy applied again at the 2026-12-17 04:08
UTC cycle, 0 whole days, not eligible).

## P2 testnet preparation: NOTIONAL maxNotional ceiling (2026-12-17)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: `extract_lot_filters` in
`src/simulador/testnet.py` now also reads the entry's maxNotional
ceiling (when carried) into `LotFilters.max_notional_usd`, refusing
ceilings that disagree between MIN_NOTIONAL and NOTIONAL or sit
below the minimum, and
`build_unsigned_quantity_payload_from_exchange_info` refuses an
effective (floored) notional above that ceiling rather than silently
shrinking the guard-approved size — closing the gap where the
rehearsal enforced minNotional, maxQty and PRICE_FILTER but ignored
the notional ceiling the exchange would enforce. Verified by hand
literals (US$ 400 at 30000, step 0.00001 -> effective 399.9: ceiling
399 refused, ceiling exactly 399.9 accepted; spot fixture ceiling
9000000, futures shape none) plus disagreement/incoherence
refusals; 292 tests green. Preparation only, not P2 progress: P2
still comes only after P1, still requires at least 14 testnet days
and the owner's later real-person account/key step. No mainnet, no
real money, thesis and gate rules untouched; new shorts remain
suspended while funding is unverified (P0.3: 9 consecutive covered
cycles with the OKX proxy applied at the 2026-12-17 05:10 UTC
cycle, 0 whole days, not eligible).

## P2 testnet preparation: MARKET_LOT_SIZE sizing (2026-12-17)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: the rehearsal payload is a MARKET
order, but `build_unsigned_quantity_payload_from_exchange_info` in
`src/simulador/testnet.py` floored the quantity to the entry's
LOT_SIZE step — the filter the exchange applies to limit-style
orders, while market-order quantities are judged by
MARKET_LOT_SIZE. A finer LOT_SIZE step than the market step would
rehearse a quantity the exchange rejects. Now
`extract_market_lot_filters` reads MARKET_LOT_SIZE fail-closed
(missing refused, never assumed from LOT_SIZE; step/min/max
coherence checked) and the conversion floors to the market
step/min, with the market maxQty refused rather than shrunk;
LOT_SIZE still supplies the notional bounds. Verified by hand
literals (LOT_SIZE step 0.00001, MARKET_LOT_SIZE step 0.001:
US$ 400 at 30000 -> quantity 0.013, effective 390, remainder 10;
missing/incoherent market filter refused); 294 tests green.
Preparation only, not P2 progress: P2 still comes only after P1,
still requires at least 14 testnet days and the owner's later
real-person account/key step. No mainnet, no real money, thesis
and gate rules untouched; new shorts remain suspended while
funding is unverified (P0.3: 10 consecutive covered cycles with
the OKX proxy applied at the 2026-12-17 06:11 UTC cycle, 0 whole
days, not eligible).

## P2 testnet preparation: orderTypes MARKET allowance (2026-12-17)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: the rehearsal payload is a MARKET
order, but nothing checked the entry's own `orderTypes` — an entry
allowing only LIMIT-style orders would rehearse a payload the
exchange rejects. Now `validate_market_order_allowed` in
`src/simulador/testnet.py` reads `orderTypes` fail-closed (missing,
non-list, empty, non-string or duplicated entries refused; allowed
types never assumed) and `build_unsigned_quantity_payload_from_exchange_info`
(and the whole-document path through it) refuses an entry whose
orderTypes lacks MARKET. Verified by hand literals (fixture
LIMIT/LIMIT_MAKER/MARKET accepted; LIMIT-only, missing, malformed
and duplicated orderTypes refused; no payload shaped in either
path); 296 tests green. Preparation only, not P2 progress: P2 still
comes only after P1, still requires at least 14 testnet days and
the owner's later real-person account/key step. No mainnet, no real
money, thesis and gate rules untouched; new shorts remain suspended
while funding is unverified (P0.3: 10 consecutive covered cycles
with the OKX proxy applied at the 2026-12-17 06:11 UTC cycle, 0
whole days, not eligible).

## P2 testnet preparation: baseAsset/quoteAsset coherence (2026-12-17)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: the rehearsal sized orders from an
exchangeInfo entry matched only by `symbol`, but nothing checked the
entry's own `baseAsset`/`quoteAsset` — an entry labelled BTCUSDT
whose assets say ETH/BTC (a stale, spliced or wrong-book document)
would rehearse BTC sizing against another pair's filters. Now
`validate_symbol_assets` in `src/simulador/testnet.py` reads the
assets fail-closed (missing/malformed refused, never assumed from
the symbol; base+quote must compose the symbol with a USDT/USDC
quote; a stablecoin base is refused) and
`build_unsigned_quantity_payload_from_exchange_info` (and the
whole-document path through it) refuses an incoherent entry.
Verified by hand literals (fixture BTC+USDT accepted; ETH/BTC and
quote-mismatch, missing and malformed assets refused; no payload
shaped in either path); 298 tests green. Preparation only, not P2
progress: P2 still comes only after P1, still requires at least 14
testnet days and the owner's later real-person account/key step. No
mainnet, no real money, thesis and gate rules untouched; new shorts
remain suspended while funding is unverified (P0.3: 12 consecutive
covered cycles with the OKX proxy applied at the 2026-12-17 08:13
UTC cycle, 0 whole days, not eligible).

## P2 testnet preparation: request timing / clock-skew guard (2026-12-17)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: `validate_request_timing` in
`src/simulador/testnet.py` rehearses the exchange's documented
asymmetric clock rule for a future signed request — timestamp less
than serverTime + 1000 ms and no more than recvWindow behind it
(default 5000 ms, exchange maximum 60000 ms, documented
recommendation 5000 or less). The guard is stricter than the
exchange on purpose: any recvWindow above 5000 ms is refused, so a
drifting local clock is fixed rather than masked by widening the
replay window, and non-integer clocks are never coerced. Both clocks
are caller-supplied; nothing is fetched, signed or sent. Verified by
hand literals at a fixed server clock (exactly 5000 ms behind
accepted, 5001 stale; 999 ms ahead accepted, 1000 refused; windows
5001/60000/0 refused); 304 tests green. Preparation only, not P2
progress: P2 still comes only after P1, still requires at least 14
testnet days and the owner's later real-person account/key step. No
mainnet, no real money, thesis and gate rules untouched; new shorts
remain suspended while funding is unverified (P0.3: 15 consecutive
covered cycles with the OKX proxy applied at the 2026-12-17 11:17
UTC cycle, 0 whole days, not eligible).

## P2 testnet preparation: execution-response reconciliation (2026-12-17)

Advance-front slice (owner-approved 2026-12-16), sub-milestone (b)
prepare the testnet environment: `reconcile_execution_response` in
`src/simulador/testnet.py` makes P2's own pass sentences mechanical
— "no unexplained execution failure" and behaviour replicating the
simulator "within real fill/slippage tolerance". Every (future
testnet) response is reconciled against the guard-approved payload:
same symbol, side, client order id and original quantity; executed
quantity inside [0, approved]; status coherent with what executed
(a FILLED that executed half, a REJECTED that executed something,
quote spent with nothing executed — all unexplained); canceled or
expired after a partial fill is `terminal_partial`, never unfilled,
because real exposure must be booked. Average fill price is judged
for adverse slippage in the order's own direction, against a
tolerance the caller must supply — P2 has not pre-registered that
number yet, so the module invents none; a coherent fill beyond it
is flagged for investigation, not filed clean, and rejections are
flagged too. Exact decimals only (floats refused), spot
`cummulativeQuoteQty` and futures `cumQuote` both read and required
to agree when both appear, unreadable input returns `unexplained`
with stable codes instead of crashing away the record. Verified by
hand literals (quantity 2 at US$ 100: 200.10 fills at 100.05, 0.05%
adverse; 201.00 is 0.5% adverse for a buy and 0.5% favourable for
a sell). Preparation only, not P2 progress: P2 still comes only
after P1, still requires at least 14 testnet days and the owner's
later real-person account/key step, and the slippage tolerance
itself must be pre-registered before P2 starts. No mainnet, no
real money, thesis and gate rules untouched; new shorts remain
suspended while funding is unverified (P0.3 at the 2026-12-17
14:21 UTC cycle: 18 consecutive covered cycles with the OKX proxy
applied, 0 whole days, not eligible for the >= 7-day rule).
## P0.3 funding "0 of 7 days": diagnosis and structural fix (2026-12-17)

The owner asked why the panel showed "funding unverified: 0 of the
7 complete days required" and ordered it fixed. Diagnosis from the
committed record, not from memory: the OKX proxy had NOT failed —
18 consecutive covered hourly cycles since 2026-12-16T21:00Z
(17.35h at the 2026-12-17T14:21Z cycle, 36 applied rows, no gap
over 2h in the whole record), so 0 WHOLE days was correct
arithmetic. The real defects were structural:

1. **Deadlock.** A cycle counted only with an applied funding row;
   funding rows need an open short; new shorts are suspended until
   verification. If the last legacy short closed before day 7, no
   cycle could ever count again and the gate could never pass.
2. **Leak.** "Not calculated" was recorded only when NO coin had a
   rate, and one applied row covered a cycle — a cycle missing one
   open short's rate still counted.
3. **No settled record.** The hourly accrual uses the
   current-period indicative rate; nothing kept the rates that
   actually settled, so the period charged as zero before
   2026-12-16 could never be re-measured.

Routes probed live 2026-12-17: Binance futures API HTTP 451
(region-blocked, as before); the OFFICIAL Binance archive
(data.binance.vision monthly fundingRate) has the real settled
Binance rates for BTC/ETH/BNB/SOL but is monthly only — November
published 2026-12-01, December still 404 on 2026-12-17 — so it can
audit the proxy after the fact, never fund a live cycle. Bybit 403
(country block); Hyperliquid settles hourly under a different
mechanism. OKX `funding-rate-history` returns settled
(realizedRate) 8h rates for all four coins from the host the cloud
cycles already reach. Proxy error measured on the 50 overlapping
settlements per coin (2026-11-14..30, ledger vs official archive):
mean absolute error 0.25–0.48 bp per 8h (BTC 0.262, ETH 0.311,
BNB 0.479, SOL 0.253), max ~1.0 bp, same sign 32–41 of 50. On a
US$ 800 short that is roughly US$ 0.02–0.04 per settlement of
proxy error — small, real, and now measured instead of assumed.

Implemented (`src/simulador/funding_liquidado.py`, tests
`tests/test_funding_liquidado.py`):

- Every cycle records the fetched rate for EVERY shortable coin in
  `state/funding_observacoes.csv`, short or no short, missing rates
  recorded as unavailable. From the first observation on, a cycle
  counts only with all four coins ok and no "not calculated" row
  (now recorded per missing coin). Earlier cycles keep the original
  rule, so the running streak is neither reset nor inflated.
- `state/funding_liquidado.csv`: settled rates with provenance in
  every row (settlement, source, official/proxy, collected-at,
  backfill/cycle), validated (8h grid, plausible range, not
  future), idempotent merge that never overwrites a settlement.
  Collected every cycle (OKX history self-heals a missed cycle;
  the official Binance month is imported when published).
  Backfill on 2026-12-17: 400 OKX settled rows = 32 consecutive
  complete UTC days (latest 2026-12-16), 360 official Binance rows
  = 30 complete days (November).
- Re-measurement: settlements charged as zero before each wallet's
  first hourly accrual become one auditable `funding_correcao` row
  each (settled proxy rate x known quantity x recorded price named
  in the row; the venue's exact mark price is not in our record),
  idempotent through the wallet's own history, applied by the
  cycle itself. Settlements after the cut are already accrued
  hourly and are never corrected again. Measured on the
  2026-12-17T14:21Z state: controle 119 settlements +US$ 0.4755,
  entrada_antecipada 116 +US$ 0.9223, take_profit 90 +US$ 0.5034
  (25 SOL settlements skipped and counted — that closed position's
  quantity is not in the record), tese_antiga 21 +US$ 0.6217. The
  missing funding term was cents, not the size of the result; short
  P&L stays provisional because the rate is a proxy and unverified.

What this does NOT do, on purpose: importing settled history is
not applying a source live, so the 32 complete data days never
advance the pre-registered 7-day live clock, `funding_verificado`
stays False and new shorts stay suspended. The live clock read
0/7 whole days (17.35h) on 2026-12-17 and completes
2026-12-23T21:00Z if every coming cycle stays covered — now
mechanically possible even if every short closes, which it was not
before. Reinterpreting the gate so backfilled coverage would count
as verification is a criterion change only the owner can make, in a
new dated version; it was not made here. Known limit kept visible:
the live hourly accrual still uses the current-period indicative
proxy rate pro-rata, with the settled ledger as the audit trail;
switching the cash basis mid-verification would break the streak's
meaning for cents. Fictitious money only, thesis and gate
thresholds untouched.

## Collector corrections and P2 evidence format (2026-12-17)

Total-correction pass ordered by the owner, excluding funding (its
own front). Three collector flaws found by reading `evidencia_p1.py`
against this document, none moving a threshold: (1) P1.3's governor
condition accepted a pause recorded ANY time in the window — now
every recorded cycle more than 10% below its preceding-24h peak
needs a pause between 24h before and 4h after it, uncovered losses
listed; (2) the regime-exit candidate's days were counted from the
P0 closure, before its sleeve existed (first cycle 2026-12-16 03:39
UTC) — `comparacao_candidato` now clocks it from its own first live
cycle, measures candidate, rulers and current thesis over that
identical window, and declares no success or failure before the
registered >= 30 days / >= 30 closed trades floor; (3) the diagnostic
rally block was fed to `avaliar_p1` as a third P1.2 period — it is
reported outside the gate now, since a diagnostic registered as
unable to rescue P1.2 must not block a thesis either (period 2 still
fails honestly, so no verdict changed).

P2 preparation: `src/simulador/evidencia_p2.py` (`portao-p2`) fixes
the testnet record format and its mechanical collector before any
testnet exists — rehearsal/offline records are excluded and counted,
never days; a testnet claim on a non-allowlisted endpoint is an
unexplained failure; a gap over 48h restarts the 14-day count;
replication, daily-loss and kill-switch evidence feed `avaliar_p2`,
which still does not open before P1. No record exists, no account,
key or order; P2 has not started. Also corrected: README/example demo
output predated the unified engine (+38.84%/10 trades announced;
verified clean-copy demo is +6.96%/134 trades, trailing buy-and-hold
+12.12% on synthetic data) and the per-coin cap (4%, not 16%).
Fictitious money only, thesis and gate thresholds untouched.

## P2 evidence scoping and offline rules, registered (2026-12-18)

DATED_QUEUE.md item 4, decided while testnet does not exist — the
cheap moment. It only tightens or clarifies; no P2 threshold moves
(14 days, zero unexplained failures, replication, daily-loss limit,
kill switch tested), P1 and the running samples are untouched, and
P2 still has not started: no account, key, transport or order.

- **Evidence belongs to the latest unbroken run.** Executions,
  kill-switch tests and daily losses count only from the first to
  the last cycle of the run after the last gap over 48h, inclusive.
  Pre-gap rows neither pass the restarted run nor block it (a fixed
  failure's count restarts with the run); rows after the last cycle
  or with no cycles are not a run's evidence yet. Excluded rows are
  counted in the report. One exception: a testnet claim on a
  non-allowlisted endpoint is never scoped away — it is an incident,
  not stale evidence.
- **Daily-loss coverage is per 24h period.** A row covers the whole
  period it falls in, end-inclusive (a loss is known at the end of
  its day); the limit reads "not exceeded" only when every whole
  period is covered. One row never covers 14 days, and a breach
  inside the run counts even when coverage is incomplete.
- **Retry-After bound: 300 s** (`RETRY_AFTER_MAX_SECONDS`), separate
  from the 60 s cap on our own exponential guess. The cycle is
  hourly and rate-limit retries are at most 3, so three maximal
  asked waits end in 15 minutes, well inside one cycle. An asked
  wait inside the bound is slept (both it and our backoff are
  floors); beyond it, or impossible (NaN, negative, infinite), the
  adapter stops and alerts — never sleeps it out, never retries
  early. A ban (418) stays its own hard stop.
- **Permission fields are three registered lists** — required with
  one allowed value, dangerous (explicitly False when reported:
  margin, options, transfers, subaccount/API-key management and
  the rest in `credential_guard.py`), benign if reported (read,
  which must be True: it is reconciliation). A field in no list is
  an unknown power and refuses; extending a list is a dated change
  with the exchange documentation in hand.
- **"Today" is injected** for the dated testnet decision: a
  future-dated decision authorises nothing. No expiry age is
  invented.
- **Reduce-only closes are quantity-shaped** in the offline chain:
  the exact base quantity (decimal string), bounded by the reported
  position quantity — dollars cannot bound a quantity once the
  price moved — floored to the lot step with sub-step dust named
  (`dustQuantity`), below-filter dust refused by name. Openings stay
  notional-shaped. The live shadow projection keeps its historical
  notional shape by default (proven byte-identical on the real
  state); quantity is opt-in for the P2 chain.

Honest limits: all of this is behaviour of our own offline code
against synthetic records and a mock. Testnet liquidity, filters,
field names and rate limits are confirmed against current
documentation at P2 time; a close below the venue's minimum
notional still needs an operator rule then. No model has proven
anything.
