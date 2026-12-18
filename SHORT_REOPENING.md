# Short reopening — offline/shadow design (2026-12-18)

Item 5 of the short design, closed as a tested design and nothing
more. **Shorts stay suspended. Nothing here is wired into the live
cycle, the P1 sample or the robot cohort, nothing writes state, and
`config.funding_verificado` stays `False`.** No model has proved
anything. Fictitious money only; no key, no account, no network.

Code: `src/simulador/short_reabertura.py`. Tests:
`tests/test_short_reabertura.py` (54, synthetic times and prices).

## What already existed (reused, not rebuilt)

| Piece | Where |
|---|---|
| Suspension by default; BTC/ETH/BNB/SOL only; 8% of initial capital per short; +10% short stop; futures taker fee | `config.py` |
| Gate P0.3, 7-day window, provisional short-P&L mark | `portao.py`, `PORTAO.md` |
| Mechanical funding clock: covered cycles, 2h max gap, eligibility instant; never authorises by itself | `evidencia_funding.py` |
| Settled-rate reconstruction, plausible-rate ceiling (`TAXA_MAX_ABS`), per-cycle observations for all four coins | `funding_liquidado.py` |
| Guard: shortable set, per-short cap, leverage exactly 1x, daily loss, reduce-only never trapped; futures-testnet close rehearsal | `testnet.py` |
| Per-thesis paper limits incl. short direction (4 × 8% = US$ 3,200 for `take_profit`), derived, never invented; P2 numbers still unregistered | `limites_pre_trade.py`, `PRE_TRADE_LIMITS.md` |
| Kill switch (opening only), faithful simulated execution (spread/impact/latency, taker only), mock chain rehearsal | `kill_switch.py`, `execucao_simulada.py`, `ensaio_mock.py` |
| Cohort v1 refuses every short opening whatever the live flag says; `take_profit` conditional, own birth and window, count rises to 13 | `coorte_robo.py`, `ROBOT_COHORT.md` |

## The gaps this closes

1. **The boolean was the whole gate.** `portao.shorts_novos_permitidos`
   and the guard ask only `funding_verificado` plus a rate, so one
   flipped boolean — a patch, a merge, a tired hand — reopened shorts
   with no 7-day record and no dated decision anywhere in code.
   `avaliar_reabertura` now requires, fail-closed and all named:
   - the collector's evidence, **recomputed** from its timestamps
     (span ≥ 7 days, eligibility = start + window, days/hours
     recompute, enough cycles to span the streak with no gap over
     2h — two timestamps a week apart are a claim, not a week);
   - the streak still **current** (latest covered cycle within the
     collector's own 2h gap rule; a record that stopped days ago
     judges a source nobody has exercised since);
   - a **dated express decision** (`DecisaoReaberturaShort`): aware
     timestamp after eligibility and not in the future, exact scope,
     a new sample id (P1 and cohort v1 are reserved — never
     retrofitted), only frozen short-permitting theses, the verified
     funding source by name, and where the decision is recorded;
   - the registered floor: **never before 2026-12-23 21:00 UTC**,
     whatever any record claims. A broken streak moves eligibility
     later, never earlier.
   `decisao=None` — the default state of the world — refuses:
   **completing the clock opens nothing by itself.**
2. **Funding charged a nominal hour.** The live cycle calls
   `agente.aplicar_funding` without `horas`, so a dropped cycle
   charges one hour for three. The running sample is not touched.
   The new sample's design (`funding_intervalo_real`) charges the
   real interval, refuses a missing/NaN/implausible rate instead of
   booking zero, and refuses one observed rate stretched past a
   single 8h funding period: longer silences are reconstructed from
   settled rates (`funding_liquidado.calcular_correcoes`) or the
   P&L stays marked incomplete. Positive rate, the short receives;
   negative, it pays.
3. **A short close by notional leaves dust.** The cohort solved the
   mirror trap for long closes. A buy-back's faithful price sits
   above the mid, so notional-at-mid buys back less than the position
   and a residue stays open forever. The rehearsal books the exact
   target quantity at the faithful price, partial only when depth
   really caps the venue.
4. **`take_profit`'s birth was prose.** `manifesto_nascimento_take_profit`
   transcribes the `ROBOT_COHORT.md` criteria into data — 30 days and
   30 closes with longs and shorts counted separately, drawdown at
   most 20%, the short leg judged alone, multiple-comparison count
   13 — with buy-and-hold and DCA rulers born at the same instant
   (rulers from another window are another market). It writes
   nothing and `nascida` is `False`.

## Opening and closing, judged

`checar_abertura_short_sombra`, in gate order: authorisation, thesis
named by the decision, shortable coin, this cycle's plausible rate
**from the verified source** (switching sources needs a new dated
decision), then the thesis's own paper limits through `checar_paper`
— per-short cap, short-direction exposure, total exposure, daily
loss, kill switch, fat finger, leverage exactly 1x. The guard still
asks the boolean, so an ephemeral config copy carries it only after
authorisation passed; the live config object is never mutated
(tested).

`checar_fechamento_short_sombra` takes **no authorisation at all**:
no evidence, no decision, suspension in force, kill switch engaged,
daily loss reached — the reduce-only buy-back still passes. Only
shape binds it: a real shortable coin, 1x, never more than exists.
A stop that needs permission is not a stop. `stop_short_atingido`
reads the registered +10% from config.

`ensaiar_short_sombra` runs one whole short in memory: gate →
limits → faithful fill → real-hours funding per explicit interval →
exact-quantity buy-back, reconciled by independent arithmetic in the
tests (positive and negative funding, stop close under an engaged
kill switch, leverage refused, depth-capped partial). A funding
interval that cannot be measured stops the rehearsal with the
position open and **no P&L claimed**; in the real new sample the
stop close is never trapped by that — what stays blocked is the
verdict, until settled rates reconstruct the term. The intervals
must tile the position's life exactly, from the verified source
(hidden clients, 2026-12-18: duplicated, pre-opening, partial,
empty and foreign-source funding used to close with a claimed P&L --
missing funding booked as zero; a close before its opening is
refused too).

## The sequence, when the clock completes

1. The collector reports eligibility (earliest 2026-12-23 21:00 UTC,
   only if every cycle stays covered; one uncovered cycle restarts
   it). **Nothing opens.**
2. The owner decides, or not, in a dated record: keep the gate, or
   reopen shorts in a named new sample for named theses from the
   verified source. Keeping the gate needs no code.
3. Only then, a separate wiring change (below) births the sample
   from the manifest. Cohort v1 and P1 continue untouched either way.

## Not done, named

- **No wiring.** No live/cohort import (tested), no state directory,
  no cycle hook, no report surface, no birth. Wiring must read the
  decision from the dated record the owner actually made, reviewed
  as such — never an environment variable or a runtime dict.
- **Authorship is not provable by pure code.** Form and consistency
  are validated; a well-formed record written by the wrong hand is
  indistinguishable here. That is exactly why the wiring rule above
  exists.
- **No futures margin or liquidation model.** The book keeps the
  live cash semantics (proceeds credited, buy-back debited) at 1x
  for comparability; the long envelope inflated by short proceeds
  is already declared weak in `PRE_TRADE_LIMITS.md`. A margin model
  is a dated decision before birth, never a patch mid-sample.
- **The verified source is a proxy** if it is OKX: verified applied
  every cycle is not the Binance rate itself, and historical short
  P&L stays provisional (gate P0.3 mark unchanged).
- **No P2 robot number invented** (`limites_pre_trade.NUMEROS_DE_P2`
  stands); testnet stays behind P1 plus its own decision. R02 and
  R03 stay open. Faithful depth is practically absent, as in the
  cohort, so partial fills are a rehearsal shape, not a measurement.
- The nominal-hour funding of the **running** sample is recorded
  above, not fixed mid-sample; settled-rate correction rows are the
  existing honest route for its legacy shorts.

## Speed (measured 2026-12-18, shared VM, synthetic inputs)

Gate verdict tens of microseconds; a valid opening through limits
and guard ≈ 0.17–0.19 ms; one real-hours accrual ≈ 0.02 ms; the
whole end-to-end rehearsal ≈ 0.6–0.9 ms. Hostile records refuse
without proportional work: the thesis list is bounded by the number
of short-permitting theses and text fields by length before any
scan. Nothing here runs per cycle today, so there is no live path
to regress.
