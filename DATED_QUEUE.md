# Dated queue — decisions and next-sample items

Found by adversarial rounds, deliberately **not** implemented in the
running sample: each would move a frozen definition, a live decision,
or a policy threshold. A dated owner decision (or a new sample) is the
gate. Paper trading only; no model has proven anything.

## 2026-12-18 — gate judges, collectors, offline robot

1. **Sparse P1 sample.** Live days are latest minus start, so two
   cycles 31 days apart read as 31 live days (the gap is reported, not
   gated). A coverage/gap floor is a dated criteria decision.
2. **No injected reference clock.** A coherent future-dated record
   advances the clocks; tests legitimately simulate future years.
   Clock injection across the collectors is one dated change.
3. **P1 closed trades are sell rows** (frozen definition). Quantity
   reconstruction, as the tournament judge now does, would change the
   registered definition mid-sample.
4. **P2 evidence scoping — cheap to decide now, expensive later.**
   Executions, kill-switch rows and daily losses from before a >48h
   gap still count toward the restarted 14-day run, and one daily-loss
   row can cover 14 days. Testnet has not started; scoping and coverage
   should be registered before it ever runs. The same registration
   should fix the Retry-After bound (a legitimate wait beyond the
   default now stops and alerts instead of sleeping), the unknown
   permission-field list, an injected "today" for dated decisions, and
   quantity-shaped reduce-only closes (notional sizing can leave dust).
5. **Stale feed priced as current.** A last candle months old is still
   the current price (a halted-coin precedent lives in the code);
   refusing it changes the running sample if a coin halts. Next
   sample, with the shadow quality tape as evidence.
6. **Absurd book mid / locked book.** A mid far from the execution
   price, or ask equal to bid, is still `ok` for the simulated robot
   cohort. A deviation or spread threshold is policy that can bite a
   real dislocation — dated, never mid-sample.
7. **Funding staleness and ceiling.** Observation timestamps are not
   gated, and the declared ceiling (|rate| <= 1.0 per 8h) is generous.
   A tighter cap is a dated parameter.
8. **Fallback future-today point** can become the live price. The real
   fallback never sends future points, so fixing it is valid-input
   safe, but two pinned fixtures expect the old reading and must be
   corrected in the same dated change.
9. **Cohort tape validation by name at load** (a corrupt wallet is
   caught downstream by reconciliation today; a truncated final line
   crashes the report path unnamed) — a tape-validation slice that
   must prove the live load identical before it lands.
10. **5xx backoff-retry.** A transient server error now skips the coin
    for the cycle (before, it killed the cycle). Retrying with backoff
    is a possible slice, not assumed.
