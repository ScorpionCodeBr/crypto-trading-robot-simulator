# Roadmap — paper simulator first, robot only through the gate

> Current as of **2026-12-17**. This replaces the 2026-12-06 roadmap,
> whose dated checkboxes and denominator-free percentages (~75%/~30%,
> later quoted as ~80%/~30%) were overtaken by facts. Readiness is now
> a count of named slices in **`REGUAS.md`** (generated from
> `src/simulador/reguas.py`): on 2026-12-17, before that day's parallel
> fronts, **simulator v1.0 12/22 = 54.5%** and **real-robot engineering
> 4/20 = 20.0%** — a raised, written bar, not lost work; `REGUAS.md`
> explains the difference and always carries the current count.
> Nothing here is a promise of profit. Paper trading only.

> **Update 2026-12-18 (0.6.0).** `REGUAS.md` now reads simulator
> 21/22 and robot engineering 17/20; the open slices are named there,
> and the 2026-12-17 list below of what remained open (workflow token,
> intent bridge, dead-man's alert, runbook, mock rehearsal) is history,
> not current status. A separate dated simulated robot cohort
> (12 theses plus rulers, `ROBOT_COHORT.md`) runs beside P1 through the
> intent-first path; the live P1 path does not switch mid-sample (dated
> owner decision). The silence checker is now a self-dispatch chain with
> an issue alert -- built, not yet observed live, so R12/S20 stay open.
> 0.6.0 adds the offline short-reopening design (shadow; shorts stay
> suspended), record-rotation dry-run with equivalence proof (no
> in-place mode), and hidden-client fixes (NaN no longer passes the
> anti-scam filter). Rulers unchanged. No model has proved anything;
> calendar evidence is never faked.

> **Update 2026-12-18, later (0.7.0).** The simulated robot cohort was
> born live at 17:57:23 UTC (manifest in state aa18273: 12 theses plus
> buy_and_hold/dca, US$ 10,000 fictitious each, no shorts, funding not
> verified), 78 buy fills against the real book, reconciliation exact,
> every verdict too early; its report now names the mid-versus-reference
> parcel so the execution account closes to the cent. A manual
> issue-alert rehearsal exists separate from the checker chain
> (`ensaio-alerta.yml`, dispatch only, guarded) and was NOT dispatched;
> the checker was still a single run at the 18:10 UTC reading, so R12/S20
> stay open. Hidden clients of 0.6.0 closed a grave offline hole:
> rehearsal funding must tile exactly [open, close] from the verified
> source or there is no P&L. Rulers unchanged: simulator 21/22, robot
> engineering 17/20. No model has proved anything.

> **Update 2026-12-18, after the 18:10 UTC reading above.** That
> reading is superseded: the checker was then observed live keeping
> cadence -- three checks about 60 minutes apart (17:20, 18:21 and
> 19:21 UTC) -- and collapsing a duplicate (scheduled run 50360588558
> queued behind the self-dispatch sleep, became the sole successor,
> checked green and took over the chain alone; no duplicate, no false
> issue). The workflow token was granted on 2026-12-17 and the safe
> cycle push was proved live on 2026-12-18 (run 50331646124, merge
> e7a5e8a). What remains unobserved is issue delivery to a human: the
> rehearsal (`ensaio-alerta.yml`) is built, was NOT dispatched, and
> needs the owner's dated go-ahead. S20 and R12 stay open on human
> delivery alone; simulator 21/22, robot engineering 17/20, v1.0 is
> NOT declared, and no model has proved anything.

## Where things actually stand

- **Measurement (gate P0): closed 2026-12-15.** One decision engine for
  live and backtest, closed candles, fees from one source, funding
  measured and marked partly measured, new shorts suspended in code,
  frozen versioned theses, live buy-and-hold/DCA rulers, risk governor,
  mechanical gate collectors. See `PORTAO.md`.
- **Thesis evidence (gate P1): open, and failed on what is measured so
  far.** The control had 1 live day and 1 closed trade at the
  2026-12-17 reading (minima 30/30), trails buy-and-hold in the sample,
  and P1.2 cannot be rescued for the current thesis by choosing
  windows. A regime-exit candidate runs as a pre-registered comparison
  sleeve; no verdict before ≥30 days and ≥30 closed trades.
- **Testnet (gate P2): not started, by rule** — it opens only after P1.
  Offline preparation (safety guard, evidence format) is engineering,
  never P2 progress.
- **20 live models** (the original 11 plus nine tournament theses born
  by code from 2026-12-17, `THESES.md`), US$ 10,000 fictitious each,
  hourly cycle, state committed. One read-only command shows everything:
  `PYTHONPATH=src python -m simulador.painel`; the tournament judgement
  re-runs both rulers from each sleeve's birth
  (`python -m simulador.julgamento_torneio`) and gives no verdict before
  the pre-registered floors.

## Code slices (`REGUAS.md` carries the current count)

Faithful simulated execution behind a flag, advanced validation
(rolling walk-forward, bootstrap, cost sensitivity, multiple
comparisons), fail-closed data circuit breakers, atomic state and
replay, risk diagnostics and shadow limits, new pre-registered
candidate theses, order intents with pre-trade risk, an idempotent
order state machine, a gate-locked testnet adapter with mock transport,
secret handling without a real secret, a rehearsed kill switch, and
final acceptance as a user. Most of that list landed on 2026-12-17 in
five parallel fronts plus their integration, and the hosting runbook
and full mock rehearsal have since closed. Open slices today: S20,
R02, R03 and R12 -- named slice by slice in `REGUAS.md` (S20 and R12
on issue delivery to a human alone, R02 open until the next sample by
dated decision, never switched mid-P1, and R03 on the robot's own
pre-trade numbers, a P2 pre-registration and owner risk decision).
Anything that would change live decisions
enters as shadow/diagnosis/flag-off, or waits for a dated owner
decision — the P1 sample is never quietly broken.

## What code cannot accelerate (declared gates, `REGUAS.md`)

P1 market time (≥30 live days and ≥30 closed trades, beating
buy-and-hold and DCA net of fees in more than one regime); the 7-day
funding-verification clock plus a dated decision; P2 (≥14 testnet days
after P1); the owner's own account, identity verification and
trade-only key; and a new, express real-money decision. Passing every
gate authorises nothing by itself. If a gate fails there is no launch
and no shortcut: the thesis is redone under the pre-registered swap
rule and the simulator keeps testing.

## Rules in all phases

1. Never real money, mainnet or real trading without the owner's new
   express decision; never ask for a private key, seed or API key in
   chat or code. Fictitious capital stays US$ 10,000 per model.
2. Never erase an error: a refuted thesis and labelled legacy residue
   (`OPERACAO.md`) stay recorded with date and reason.
3. No phase moves without numbers, always against buy-and-hold and DCA
   in the same window, net of fees.
4. The gate (`PORTAO.md`) is pre-registered: thresholds change only in a
   new dated version, never retroactively. New shorts stay suspended
   while funding is unverified; testnet is mandatory before any real
   money, whatever the paper result was.
5. Percentages come from `REGUAS.md` only: close a named slice with
   evidence, regenerate, and the number moves verifiably.
