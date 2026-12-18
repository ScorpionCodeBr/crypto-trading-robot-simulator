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

## 2026-12-18 — execution, persistence, strategy paths

11. **Absurd arrival price.** The 10% band binds the reference price,
    not the post-latency arrival (mid 100, arrival 1,000,230 filled).
    Banding arrival changes valid volatile execution — dated, beside
    item 6. The cohort models drift rather than measuring it.
12. **Paper cash floor.** The intent-first paper book accepts a buy far
    above cash (the cohort is protected by pre-trade limits). Imposing
    a floor could refuse a live-produced plan and break the equivalence
    oracle; decide with the next sample. Likewise: a real maker rebate
    (negative fee) is now refused until registered; a thesis slice
    above 100% still derives a large cap (envelope and reserve hold);
    sub-minimum dust after a partial close needs a dust rule; the shadow
    executor returns its stored mutable object.
13. **Persistence policy.** A push where the two sides changed
    *different* files of the same wallet still merges (same-file now
    fails red by name) — tension with the tested different-files
    policy. A cycle marker far in the future refuses cycles until time
    catches up (safe, loud, misleading message). Actions are not
    SHA-pinned and the write-token workflow installs unpinned dev
    dependencies — pinning needs verified SHAs, never blind. The
    checkpoint journal is quadratic over its life (no live caller;
    2,275 appends ~260 s under load) and hostile same-instant line
    diffing is quadratic (n=2,000, 1.9 s CPU; live is ~22 lines).
    Blocking flock without timeout, non-atomic .bak1, cohort manifest
    names without a `../` check (local read).
14. **Score design, next sample.** A constant series scores 67.5
    (maximum volatility/stability plus neutrals; the control is held
    by its minimum gain), a finite absurd price scores too, and a
    finite absurd funding rate (500%/8h) is accepted — plausibility
    ceilings are parameters. Anti-scam unknowns still approve at
    medium risk (documented, DEX does not feed the live agent);
    fail-closed there is a dated decision. `config.custo_trade` maps
    an unknown kind to the cheaper futures fee and a negative value to
    a negative fee (fixed callers today). Six-decimal long quantities
    are running-sample accounting.

## 2026-12-18 — integration seams

15. **Open short with no price this cycle.** A coin absent from the
    source while its funding rate is present is silently not charged,
    with no "not calculated" row (the guard only checks the rate), and
    the `ok` observations still count the cycle as covered in the
    funding clock. Proven in a fixture. Adding the row changes the
    running P1 sequence — a dated decision, not a repair.
16. **Item 9 is stronger than written.** Its premise that a corrupt
    cohort wallet is caught downstream by reconciliation is false for
    types: boolean cash on the cohort tape becomes 1.0 and reconciles
    clean, and the tape tail reader parses NaN. The cohort was not
    touched mid-sample; the dated tape validation should reuse the
    single wallet question (`problema_carteira`) and the finite JSON
    loader, proving the live load identical first.
17. **The dead-man's switch only watches the control wallet.** With
    per-wallet isolation a corrupt sleeve keeps the run red every
    hour, but a red self-dispatched run notifies nobody and the
    checker sees a fresh control — sleeve or cohort silence still has
    no human alert. Its own slice (per-wallet checking, or an issue on
    the named failure), never a silent change to the alert bound.
18. **Cohort tape growth is linear and uncapped, and every reader
    inherits it.** Measured 2026-12-18 (SPEED.md): 90 hourly days x 14
    wallets reads in 2.53 s CPU / 235 MB, 365 days in 11.37 s / 884 MB,
    no quadratic term. The panel and the self-assessment re-read the
    whole tape each time. Rotation, an index, or aggregates belong
    with the item 9/16 tape slice and the rotation design, never an
    invented cap that could silently drop sample rows.
