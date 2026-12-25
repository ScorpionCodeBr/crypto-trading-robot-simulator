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
4. ~~P2 evidence scoping~~ **Registered 2026-12-18 (PORTAO.md):**
   evidence counts only inside the latest unbroken run, daily-loss
   coverage is per 24h period, the Retry-After bound is 300 s,
   permission fields are three disjoint lists, "today" is injected,
   and reduce-only closes are quantity-shaped with named dust.
   Offline only; P2 has not started.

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
9. ~~Cohort tape validation by name at load~~ **Built 2026-12-18**
   with item 16 (see there); live load proven identical first.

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
    Blocking flock without timeout remains (policy: a timeout turns a
    safe wait into a failed cycle; no damage observed, the workflow
    already serializes and caps at 120 minutes).
    Built 2026-12-18 (0.7.10, offline/safe parts only): the cohort
    manifest name check (escaping names refused by name in the report,
    read as doubt in the tapes; live load byte-identical), same-instant
    line diffing indexed (n=2,000: 5.246 s to 0.007 s CPU, oracle-
    identical), and the checkpoint journal's quadratic JSON replay
    eliminated in process (600 appends: 19.730 s to 1.596 s CPU,
    byte-identical journal, refusals identical in type and message).
    Honest residue: a linear read+sha256 per append and a full chain
    verification on a new process's first append are inherent to exact
    tamper refusal; a persistent sidecar was rejected in code. The
    journal is not "linear" without that sentence. Built later
    2026-12-18 (0.7.11): .bak1 is atomic (tmp+fsync+replace, the exact
    validated bytes, never re-read after validation; the whole rotation
    is still not a transaction, a crash can leave a hole recovery walks
    past), and a future cycle record is refused in honest words (same
    refused/accepted set proven over 16 offsets, first accepted instant
    named; releasing it early stays a dated decision). Still open by
    policy or risk at that point: different-files merge of one wallet
    (tested policy, scope is a dated choice), flock timeout, and
    pinning. Built later 2026-12-18 (0.7.15): pinning, exactly as
    inventoried -- checkout v4.4.0, setup-python
    v5.6.0 and upload-artifact v4.6.2 pinned to full
    commit SHAs verified two ways at the official source, in all four
    workflows with the update path written in their headers; workflow
    dependencies hash-locked (11 packages, `--require-hashes`, no
    unpinned pip upgrade, editable install `--no-deps
    --no-build-isolation`; the scheduled cycle keeps pytest because
    it runs the suite as its gate); a guard test refuses a moving
    tag, an unpinned install or a hashless lock line. Proof before
    landing: read-only run 50416881268 (locked install, full suite,
    demo, temporary artifact upload; success, proof branch deleted)
    and the branch CI run 50417214170, success. OPERACAO.md carries
    the SHAs and the honest residue: the 3.12 patch and
    `ubuntu-latest` still move, the lock is Linux x86_64 / 3.12 (a
    runner change fails red, not silently), and the pinned majors
    ride the deprecated Node 20 the runner forces to 24 -- that
    major raise is named in the code queue below. The first
    write-token cycle on the pins is still an observation to read,
    not a claim here. Still open in this item, by policy only: the
    different-files merge of one wallet and the flock without
    timeout.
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
16. ~~Item 9 is stronger than written~~ **Built 2026-12-18:** the
   single wallet question (`problema_carteira`) plus the cycle
   line's own fields and finite JSON at every tape load; boolean
   cash and NaN stop that thesis by name, only a truncated final
   append is cut and redone. Cohort report and all 14 live tape
   loads plus replays byte-identical over a copy of the real state.

17. **Wallet silence behind a fresh control — built 2026-12-18**
   (`alerta_carteiras.py`, OPERACAO.md): every recorded sleeve and
   cohort wallet judged in missed control cycles (one is the
   duplicate guard's legitimate asymmetry, two prove it did not
   run, six read as stopped), one aggregated issue, the control's
   2.5h/6h bound untouched. Still open beside it: a committed
   sleeve registry (a code-declared sleeve that never recorded, and
   a directory deleted whole, are not detectable) and a retirement
   registry (a retired or switched-off wallet reads as silence on
   purpose). Live delivery to a human remains unobserved. The
   The two registries were built later 2026-12-18 (0.7.16; see the
   named queue below). Live delivery to a human remains unobserved.

18. **Cohort tape growth is linear and uncapped, and every reader
    inherits it.** Measured 2026-12-18 (SPEED.md): 90 hourly days x 14
    wallets reads in 2.53 s CPU / 235 MB, 365 days in 11.37 s / 884 MB,
    no quadratic term. The panel and the self-assessment re-read the
    whole tape each time. Rotation, an index, or aggregates belong
    with the item 9/16 tape slice and the rotation design, never an
    invented cap that could silently drop sample rows. **Still open
    after 2026-12-18:** items 9/16 landed validation (+5.6 ms CPU
    per full 14-tape load today, linear); rotation is designed
    (`rotacao_registro.py`) but not applied live, and no cap was
    invented.

## Named code queue — no dated decision needed

Built 2026-12-18 (0.7.11): the cohort report checks thesis identity on
every tape line with the cycle's own question (live report byte-identical,
a swapped tape is unreadable by name), and missed-cycle counting in the
wallet alert is a bisect (oracle-identical, 41.1 ms to 13.1 us CPU per
check at 33 x 43,800; the product term is erased).

Built 2026-12-18 (0.7.13, its own named slice): the manual
`alerta_ciclo` CLI judges the wallets too, reusing the live chain's
`verificar_carteiras` — exit is the worse of control and wallets,
problem wallets named with the issue's 100-listing cap and safe names,
the control's 2.5h/6h bound untouched, `verificar()` still
control-only for the chain and the rehearsal, no compatibility flag
(nothing consumes that exit but a person). Live copy diff is exactly
one new wallet line, exit 0 identical.

Built 2026-12-18 (0.7.12): reconciliation listing capped at 50 entries
per model per list (divergences, causes, unreproduced shorts) and 500
characters per listed entry, omitted counts named in text and JSON,
verdict and counts over the whole record, whole-record judgements always
listed; live text+JSON byte-identical, 200,000 corrupt rows go from
51,200,769 bytes of JSON to 13,741 (replay CPU unchanged and linear).
The tournament replays each distinct ruler window once per judgement
(in-call cache only, exact window plus full config and engine parameters
in the key, a copy per thesis, refusals never cached); live judgement
byte-identical (the 9 live sleeves share one window, 18 replays to 2,
71 to 44 ms CPU), synthetic hourly year 9,463 to 3,213 ms CPU, the rest
being the single tape read that belongs to the rotation slice.

Built 2026-12-18 (0.7.13): `fitas_idempotentes` asks the cycle's own
thesis-identity question about the cohort tape's reference line (a
foreign line is doubt, and doubt records; never a fallback to an older
own line), and all three 55-minute guards name a future record in
honest words — including a real find: a future cohort tape used to be
discarded as "already recorded", invisible until time caught up; now
it is a named problem. Equivalence over a frozen copy of the real
state: references, 14 tape loads, cohort report and accepted/refused
sets byte-identical over 18 offsets; accepted cycles byte-identical
trees. Hidden clients of 0.7.11/0.7.12 fixed read-only defects:
reconciliation JSON could carry `Infinity`, a 400-digit integer
crashed the whole checker, boolean cash reconciled as money, terminal
escapes in a corrupt record printed raw, a giant `estado.json` was
read whole, and the tournament cache key missed config class/instance
overrides.

Built 2026-12-18 (0.7.14, the four lines this queue named last):
the chain log and the rehearsal refusal render wallet names inert
(`nome_seguro`, which now cuts before scanning, oracle-identical; a
3,000-wallet refusal was 93,144 characters, now the issue's own
100-wallet cap with the omitted count named, and a manifesto name past
the filesystem component limit alerts that wallet instead of crashing
the checker); the cohort line question requires its counters
(`taxas_acumuladas_usd` finite, boolean fees no longer trade as one
dollar; `trades_total` under `ciclo`'s counter rule; the nested
`carteira_depois.posicoes` must exist, so a line without it no longer
trades on with every position silently gone; report-only fields stay
the report reader's refusal) and the thesis-identity reason fits the
report's 200 characters whole (100,040 to 200, every reason that
already fit byte-identical); the atomic state read itself is capped at
the ceiling plus one byte in rotation and recovery alike, a refusal
and never a cut (a 128 MiB synthetic file answers in 2.0 ms CPU
against 93.2 ms and the whole file in memory; normal verdicts,
wording and backup bytes are the base's); and a future record is no
longer `duplicado_ignorado` anywhere — every consumer was read first,
nothing in production decides from the field, a real duplicate keeps
it exactly, and both refusals carry the guard's own code
(`duplicado`/`registro_futuro`), never parsed from the message.
Equivalence over frozen copies of the real state throughout: tape
loads, replays, cohort report and accepted/refused sets byte-identical.
One justified non-cap, recorded so it is not reopened as a find: the
chain log still names every problem wallet, one bounded line each, as
the issue promises — the count is uncapped there on purpose; the
issue and the refusal are the capped surfaces.

Built 2026-12-18 (0.7.15, the last line this queue named, beside
item 13's pinning above): the last unbounded refusal text. The
identity reason's own 200-character ceiling and mechanism now hold
every reason `problema_linha_coorte` returns -- an invalid `chave`
or `ciclo` repr'd whole (a million-character value made a
1,000,036-character refusal in 1.728 ms CPU; now 200 characters in
0.003 ms), and two same-family finds on the same surface: the
nested wallet reason under `carteira_depois` and a non-finite tape
literal with a million digits before the point. An integer past
the interpreter's string-conversion limit refuses instead of
crashing the refusal. `alerta_ciclo`'s unreadable reading carries
named ceilings (500 for the reading, 200 for the path, tail first
so the file stays named, the error's head kept where the errno
lives), rendered inert, file and error still named (20,223 to 500
characters on the hostile shape); the CLI's unparseable-row warning
names the same path the same way. Equivalence over a frozen copy
of the real state: all 14 tape loads, cohort report JSON and text,
the alert, its missing-record reading and its CLI byte-identical;
a 57-case table with the accepted/refused set identical, every
reason that already fit (40, boundaries included) byte-identical,
the giant reasons 200 at most with the cut named, and giant but
valid values still valid.

Built 2026-12-18 (0.7.16, the three lines this queue still named):
(1) The shared wallet question: `texto_recusa.py` renders a refusal
in parts and abandons past the 200-character ceiling, so no giant
cash/key repr is built whole (a million-character cash value:
1,000,037 characters in 1.74 ms CPU to 200 in 0.003 ms), coin names
are inert inside the ceiling, and state, journal and the cohort
report reader share the same ceiling; a 119-case table keeps
accepted/refused identical and every fitting inert reason
byte-identical at each caller, live frozen state byte-identical.
(2) The pinned actions left deprecated Node 20: checkout v7.0.1,
setup-python v7.1.0, upload-artifact v7.0.2, `using: node24` read
at each candidate SHA, SHAs verified two ways at the official
source, read-only CI proof runs 50419603574 and 50419849793
success before landing (OPERACAO.md). The first write-token cycle
on pinned actions is still an observation to read, not a claim.
(3) Item 17's two registries: one committed
`state/registro_carteiras.json`, roster generated from code and
pinned by test, retirements dated and manual (the list is honestly
empty); never-recorded and deleted-whole alert by name, a retired
wallet answers silence only, malformed registry suppresses nothing.
Live frozen tree: 33 wallets, exit 0, not one new line. Same round:
the deprecated TOML license table became the SPDX string
(setuptools floor raised to match), before its announced removal.

Built 2026-12-24 (0.7.17, maintenance round): the HTML health
panel merged after 0.7.16 (`painel_html.py`, PR #3) had no
`--saida` guard -- pointed at its own `evolucao.csv` on a copy of
the real state it replaced the record with HTML at exit 0, the
same defect class the financial report guard closed on
2026-12-18. The CLI now refuses, before reading anything, an
output that is the evolution (resolved path, symlink or hard
link, via `_recusar_saida_sobre_entrada`), the wallet registry
or wallet state, or anything under `sleeves/` or `coorte_robo/`;
an outside path generates byte-identically and the frozen record
is proven unchanged on refusal (2 new tests, suite 1750 passed).

Built 2026-12-24 (0.7.18, maintenance round): the `--saida`
record fence was still narrow in the two text/HTML reports --
proven on a copy of the live state, `autoavaliacao --saida
state/sleeves/buy_and_hold/estado.json` and the same flag on
`relatorio-financeiro` replaced a sleeve wallet's state with
report text at exit 0, because the exact-path guard only fenced
the files each report reads itself. Both now share
`_recusar_saida_nos_registros` with the health panel's fence
(0.7.17): the wallet registry or wallet state under the state
directory, and anything under its `sleeves/` or `coorte_robo/`,
are refused before writing; a report directly under the state
directory (the live cycle's own `autoavaliacao.md`) and any
outside path still generate as before (12 new tests, 10 red on
the 0.7.17 base; A/B CPU medians on the live state unchanged
within noise -- self-assessment 775 -> 747 ms, financial report
438 -> 385 ms, panel 3,557 -> 3,466 ms under load).

Built 2026-12-24 (0.7.19, maintenance round): the backtest report
was the last report with no `--saida` fence at all -- proven on a
copy of the live state, `relatorio --demo --days 60 --saida
state/sleeves/buy_and_hold/estado.json` and the same flag on
`state/registro_carteiras.json` replaced both records with HTML at
exit 0, the same defect class closed for the health panel in
0.7.17 and for the self-assessment/financial reports in 0.7.18.
The CLI now applies the shared `_recusar_saida_nos_registros`
fence against `state/` before loading anything; a valid outside
path generates byte-identically (6 new tests, the 5 refusals red
on the 0.7.18 base; the fence resolves paths only, no file reads).

Built 2026-12-25 (0.7.20, maintenance round): one writer had
escaped the `--saida` fence rounds -- `backtest --gravar-snapshot`
recorded a snapshot over any path with no record fence at all.
Proven on a copy of the live state: `--demo --days 60
--gravar-snapshot state/estado.json`,
`state/sleeves/buy_and_hold/estado.json` and
`state/registro_carteiras.json` each replaced the record with
snapshot JSON at exit 0 (with `--days 30` the record was already
replaced before the engine's own refusal). `_cmd_backtest` now
applies the shared `_recusar_saida_nos_registros` fence against
`state/` at its top, before any fetch, so both the plain and the
`--ate` branches are fenced; the helper gained an optional tail
phrase so the refusal names `--gravar-snapshot` while every
existing `--saida` message stays byte-identical (6 new tests, the
5 refusals red on the 0.7.19 base, a valid outside path records
byte-identically in shape: JSON with the recorded series).

No named code line without a dated decision remains in this queue.
What is left is calendar (P1 days and closed trades, the funding
clock, cohort floors, the first write-token cycle on the pins),
dated decisions and next-sample items above, policy (different-files
merge, flock timeout), and human acts (alert delivery confirmation).
Maintenance rounds still measure speed, hunt hidden defects with
evidence and read the clocks; a real defect reopens work.

Justified non-caps and hygiene residue, recorded so they are not
reopened as finds: the raw path in the tape refusals
(`ler_cauda`/`ler_todos`/`cometer`) is code- or operator-fixed,
bounded by the filesystem, and reaches a log only;
`reconciliar_ciclo` can name a giant coin or fill from the cycle's
own data (the cycle's record, not tree text a stranger plants);
`--agora` is the operator's own argv and already control-safe.
