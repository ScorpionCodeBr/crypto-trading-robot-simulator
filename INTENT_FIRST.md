# Intent-first engine and mock rehearsal (R02/R19, 2026-12-18)

Paper trading only. No network, key, account or real order anywhere
in this work; new shorts stay suspended by the gate.

## What was built

- `src/simulador/intencao_primeiro.py` — the intent-first cycle behind
  a flag that is **off** (`INTENCAO_PRIMEIRO_ATIVO_NO_VIVO = False`).
  `main.py`, `agente.py` and `teses_torneio.py` are unedited and do
  not import it (test-checked), and the flag-off dispatcher calls
  `agente.rodar_ciclo` itself: the live path is untouched byte for
  byte, not merely equivalent.
- `src/simulador/ensaio_mock.py` — the R19 chain: a plan the real
  decision code emitted -> `para_testnet` -> the order machine's
  mandatory `pre_trade_check` -> injected adapter (mock) -> fills ->
  reconciliation -> readable panel plus the real `painel.resumir_modelo`.

### The honest cut, and where it stops

The live rules interleave decision and wallet mutation in a dozen
branches (stops before funding before signals, each buy sized against
the cash the previous trade left, tournament strategy state inside
positions). There is no branch-level seam without rewriting the live
path inside the running P1 sample, and a second rule set is forbidden
(S01). So emission runs the **real decision code once on a planning
copy** and turns the cycle's trades into ordered
`intencao.IntencaoOrdem` intents before anything executes; one
canonical paper executor consumes only the contract (atomically: a
refusal mid-plan lands nothing). Non-order effects travel named beside
the intents: strategy state (cooldowns, trailing peak — which updates
even in a cycle with no trade — dip tranches, entry cycle) and funding
rows (an account event).

Limits that remain, stated plainly:

1. Intent-first at the **wallet boundary**, not branch-level. Inside
   the planning copy the rules still mutate as they decide, so a plan
   assumes full fills at reference prices — true for paper, false for
   a real venue, which must re-plan from the reconciled book.
2. The canonical executor normalises accounting the live branches do
   inconsistently (below). Switching therefore changes cents, never
   decisions, in everything measured.
3. A tournament trim whose remainder is under the US$ 25 minimum
   deletes the position but credits only the trimmed amount — up to
   US$ 25 of dust leaves the live book unpaid. Such a plan is
   **refused whole** here (fail closed): reproducing it would encode
   money vanishing, paying the dust would silently change the thesis.
   It never occurred in the 9,000 recorded cycles below; fixing the
   dust rule belongs to its module and a dated decision.
4. The in-memory `Carteira.trades` list is not compared: it is not
   persisted (the count comes from the history) and the live branches
   append to it inconsistently.

## Equivalence, measured trade for trade

Oracle: the live engine itself, same wallet start and inputs each
cycle (the live wallet advances; the intent-first path starts from a
copy of that cycle's start, so a divergence is measured where it
happens instead of cascading). All **20 live models**, all **5 recorded
20-coin snapshots** in `data/recorded/`, backtest cadence, 90 cycles
each — **9,000 cycles, 2,519 with trades, 8,297 trades**:

| Check | Result |
|---|---|
| Decision rows different | **0 / 9,000 cycles** |
| Fees different (executor vs recorded, per trade) | **0 / 8,297** |
| Plans refused (dust/structural) | **0** |
| Cooldowns or funding different | **0** |
| Persisted state identical (cash in cents, positions, cooldowns, funding) | **8,862 / 9,000** |
| Worst cash difference in a cycle | **US$ 0.04** |
| Cycles whose persisted cash differs (1–4 cents) | 98 |
| Position entries differing | 176, all in the rebalancing theses (`paridade_risco`, `volatilidade_alvo`, one `momentum_top5`) |

Every divergence has one named cause: live branches that commit or
credit **unrounded** dollars — a long stop credits cash unrounded
while a score sell rounds to cents, and rebalance buys commit
unrounded dollars while the recorded intent is in cents (hence the
quantity/average-price dust in those three theses; the other 17
models' positions are exact in all 9,000 cycles). No decision, fee,
cooldown or funding difference exists anywhere.

Second oracle: the **live shadow tape** recorded 2026-12-18 (7 real
buys, 3 models). The paper executor reproduces each quantity exactly
to 6 decimals and each fee to the cent (rows copied into the test, so
it does not chase `state/`). Synthetic labelled wallets cover what the
snapshots cannot: long stop + funding + short stop in one cycle,
trailing-peak meta with no trade, dust refusal, reduce-only beyond
the position, mid-plan atomicity. A continuous flag-on run tracks the
live book (same positions and cooldowns, cash within stop rounding).

Response time (20 coins, recorded series, shared CPU so the minimum
is the clean number): live cycle 4.61 ms min, intent-first
emit+execute 4.63 ms min; `paridade_risco` 2.09 vs 2.44 ms. The
decision code dominates; the copy and executor are noise. No new
unbounded input enters: the plan is one cycle of the existing engine.

## R19 rehearsal, adversarial

`controle` on the recorded snapshot (day 32) emits seven real
US$ 400 buys. The mock then does what venues do, in one chain: clean
fill; **timeout after executing** (learned by query, one POST, no
double position); **timeout before executing** (UNKNOWN, never assumed
failed, notional kept reserved, listed in the panel); **rejection**;
**partial fill** (half); clean fill; **kill switch engaged mid-cycle**
(last opening refused before send, never on the wire) — then the
reduce-only close of what executed still fills. Reconciliation clean
both times; the real panel code reads the materialised fills (partial
= partial position, UNKNOWN/rejected/refused = no position, closed
coin gone). Two more chains: the regime-exit thesis's real 8% slices
are all refused by the guard's 4% per-coin cap before send (the R03
mismatch, now proven end to end, no number changed), and an expired
intent never reaches risk or adapter.

Declared limits: the gated adapter is reached only through the tests'
labelled synthetic fixture over the in-memory mock (no network
transport exists; P1 has **not** passed, and this module fabricates no
authorization); exchangeInfo filters and pre-trade limits
(US$ 1,000/order, US$ 8,000 exposure, 2% mid-deviation) are explicit
rehearsal numbers, not pre-registered P2 numbers; fills scripted at
the reference price, infinite liquidity, no fee model (panel fees 0,
labelled). Nothing here is testnet or market evidence.

## Judgment

- **R02 does not close with the flag off.** The criterion is "strategy
  emits intents, never orders; paper and adapter consume the same
  contract" — the second half is now proven, the first is not true of
  the live cycle, which still trades directly. What remains is exactly
  one dated decision: switch the live cycle to this path (and, with
  it, decide the tournament dust rule, since a dust cycle would be
  refused whole rather than silently losing up to US$ 25).
- **R19 closes as a mock rehearsal**, with its limits in the same
  sentence: one chain from a real strategy decision to the panel,
  timeout=unknown, rejection, partial fill and kill switch included,
  against a behaviour mock — never testnet evidence.

## The dated decision (not taken here)

**Option 1 — switch mid-P1-sample, dated.** Equivalence is proven to
the cent on decisions and fees; the sample would carry a dated note
that accounting normalised by at most a few cents per cycle in the
stop/rebalance branches, and a dust cycle would stop that model's
cycle loudly instead of losing dust silently. Risk: a pre-registered
sample whose engine changed mid-flight, however small the measured
difference; a cent could in principle flip a reserve-boundary buy one
day, and the before/after would be argued about forever.

**Option 2 — switch at the next sample (recommended).** P1 finishes
exactly as registered; the intent-first path, the dust fix and faithful
execution enter together in the new sample, each already proven in
shadow. Cost: R02 stays open until then, and the live dust branch can
still lose up to US$ 25 in a trim (unobserved in 9,000 recorded cycles
and in the live tape so far; the shadow tape will name it the cycle it
happens).

Recommendation: option 2. The whole value of P1 is that nobody has to
argue about what changed inside it.

## Dated update, 2026-12-18: a new sample beside P1, R02 still open

By the owner's order later the same day, the simulated robot cohort
(`ROBOT_COHORT.md`) runs this intent-first emission in a new,
separate, dated sample -- 12 theses plus the rulers, per-thesis
pre-trade limits against the real book, faithful simulated execution,
recorded refusals. `_cmd_ciclo` imports the cohort lazily after the
live sample has persisted; `agente.py` and `teses_torneio.py` still
never reach this module, `INTENCAO_PRIMEIRO_ATIVO_NO_VIVO` stays
`False` about P1, the import pin was updated dated rather than worked
around, and a cycle with and without the cohort is proven identical
outside `state/coorte_robo/`. The live cycle still trades directly,
so **R02 stays open by the dated decision** -- the cohort is not the
switch, not P2 evidence, and the dust rule is still a dated queue
item (in the cohort, a non-reconciling intent refuses itself, never
the stop beside it).
