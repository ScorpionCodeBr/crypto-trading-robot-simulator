# Operation — cycle push, token scope, labelled legacy residue

Paper trading only. This file records operational facts verified on
2026-12-17, so nobody has to rediscover them or guess.

> **Read this first (2026-12-18).** The sections below are a dated
> record, oldest first, and the opening section's "not live yet /
> missing token scope" is **no longer true**: the `workflow` scope was
> granted and both workflows were activated on 2026-12-17 (see the
> update at the end of this file), and the safe push was
> adversarially fixed on 2026-12-18 (`SAFE_PUSH.md`). A hosted cycle
> being rejected and retrying was then observed live (last section).
> Later on 2026-12-18 the checker chain was also observed live
> keeping cadence and collapsing a duplicate (last section). What is
> still unproven live is issue delivery to a human: the rehearsal is
> built, not dispatched, and needs the owner's dated go-ahead, so
> S20 and R12 stay open on that alone.

## The cycle push race, and why the fix is not live yet (slice S20)

The hourly workflow (`.github/workflows/agendado.yml`) commits `state/`
and runs a bare `git push`. Any code push landing while a cycle runs
rejects that push, and the cycle's state is lost for that hour. The fix
is written and tested: `scripts/push_estado.sh` commits `state/`, and on
rejection fetches, **merges** the remote branch and retries (bounded);
it never forces, and on a real merge conflict it aborts and exits
non-zero, so the run turns red and the next cycle starts from the remote
state. `tests/test_push_estado.py` proves both paths against throwaway
repositories (concurrent code push merged with nothing lost; conflicting
state aborted red, remote untouched).

**It is not live, and the reason is a token scope, verified 2026-12-17:**
the available token has `gist`, `read:org`, `repo` — no `workflow`
scope, so any push touching `.github/workflows/` is rejected by the
host. Including the workflow edit in a normal commit would block the
whole push, so it is kept here as the exact change to apply the day the
owner re-authorises with the `workflow` scope. Until then the live cycle
keeps its simple push (a lost hour when pushes collide, never corrupted
state), and slice S20 stays **blocked**, not closed, in `REGUAS.md`.

Apply, in `.github/workflows/agendado.yml`, replacing the save step's
body after the two `git config` lines:

```yaml
          git config user.name "simulador-agente"
          git config user.email "simulador-agente@users.noreply.github.com"
          bash scripts/push_estado.sh main
```

(removing the old `git add state/` / conditional commit / `git push`
lines; the script does all three, safely). Then verify on the next real
cycle, and only then close S20's push half — the alerts half is its own
work.

## Legacy residue in `reversao`, diagnosed and labelled (not rewritten)

Reading of 2026-12-17: `state/sleeves/reversao/` holds 5 long positions
with `trades = 0`, recorded fees `0.0`, and a history whose every row is
"parado" (3,066 rows, no buy rows). The numbers explain themselves:
cash is exactly US$ 2,000.00 and each position cost US$ 1,597.60
(total US$ 7,987.98, rounding in one quantity) — that is 5 x US$ 1,600
gross (the 16%-per-coin era, first evolution row 2026-12-06) **minus
the 0.15% all-in fee of US$ 2.40 each, deducted from the quantity**.
So the pre-P0.5 opening path debited cash and netted the fee, but never
incremented the trade/fee counters nor wrote history rows.

Consequences, stated plainly: the model's **value is not inflated** (the
~US$ 12.00 of entry fees are inside the quantities, and its return
includes them); its **counters understate** by 5 trades and ~US$ 12.00
of fees paid; closing fees are computed normally by the panel. The
residue predates the P1 sample (which starts at the P0 closure,
2026-12-15), so no gate number depends on rewriting it. The live history
is **not** rewritten: `python -m simulador.painel` labels any model in
this shape on every report, and this section is the permanent record.

## The dead-man's switch, ready and tested, waiting on the same scope (S20 alerts half, R12)

`src/simulador/alerta_ciclo.py` (2026-12-17) turns cycle silence into
an alert: read-only, standard library only, it reads the committed
`state/evolucao.csv` and exits 0 (healthy), 1 (late, >2.5h, or a
future timestamp) or 2 (dead >6h, no data, unreadable record), with
an ordered what-to-check list. A non-zero exit turns a scheduled run
red and the host notifies the owner of a failed scheduled run -- no
mail server, token or webhook secret. Stated bound: thresholds 2.5h
and 6h with an hourly checker, so silence is reported within one
checker interval of crossing (late by ~3.5h, dead by ~7h) plus host
scheduler jitter. One easy mistake is corrected in the alert itself:
with no price source at all the cycle exits **before** recording, so
a total source outage also reads as silence; the run log
("No prices this cycle") distinguishes it. Residual risk, declared:
a checker that never runs alerts nobody (host down, schedules
disabled after long inactivity or in a fork) -- an external watcher
is the only cure, and none is claimed here.

It is **not live**, for the same verified reason as the safe push:
the available token has no `workflow` scope. The exact file to add
the day the owner re-authorises, as
`.github/workflows/alerta-ciclo.yml` (a separate schedule that never
runs the cycle and installs nothing, so it cannot fail for the
cycle's own reasons and mask the silence):

```yaml
name: Cycle dead-man's switch
on:
  schedule:
    - cron: "50 * * * *"
  workflow_dispatch:
permissions:
  contents: read
jobs:
  alerta:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          ref: main
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: "3.12"
      - name: Alert if the hourly cycle went silent
        run: PYTHONPATH=src python -m simulador.alerta_ciclo
```

Then rehearse it once with `--agora` set a day ahead (it must go red)
and once for real (green), and only then close the alerts half of
S20 and R12. Until that day both stay open/blocked in `REGUAS.md`:
code waiting on a scope is not an alert anyone receives.

## Update 2026-12-17 (later): scope granted, both workflows activated

The owner re-authorised the token with the `workflow` scope on
2026-12-17 (verified by `gh auth status`: gist, read:org, repo,
workflow). The exact changes above were then applied: the cycle's save
step runs `bash scripts/push_estado.sh main` (checkout now uses
`fetch-depth: 0`, because merging `origin/main` needs a merge base a
depth-1 clone does not have), and `.github/workflows/alerta-ciclo.yml`
exists as written above. Local rehearsal before pushing: real state
green (exit 0), `--agora` a day-plus ahead red (exit 2, "morto").
S20 and R12 are **not closed by this commit**: closure still requires
the next real cycle pushing state through the script and a live
alerter run, verified from the runs themselves. Until that reading,
both stay open in `REGUAS.md`.

## Live reading 2026-12-17 (evening): push and alerter verified, race still test-only

Read from the runs themselves: alerter run 50146197161 (dispatched,
20:07Z) green -- "OK [ok] last cycle 0.7h ago", thresholds late >2.5h /
dead >6h, hourly schedule (`50 * * * *`) in the workflow. Cycle run
50150222014 (20:28Z) saved state through the script --
`push_estado: pushed on attempt 1`, commit d8a8440 -- and the next
cycle followed at 21:30Z (57147c9). R12 therefore closes on its stated
criterion. S20 stays **open**: attempt 1 means no concurrent push has
yet rejected a live cycle, so fetch/merge/retry is proven by
`tests/test_push_estado.py`, not by a live race; the first real
rejection (or a deliberately timed code push in a cycle window) is the
remaining evidence. Separately, 100% on either ruler remains barred
until the evidence gate (P1: >=30 live days, >=30 closed trades, two
regimes) and the quality gates are met in their own terms -- closing
the last instrument slice would not by itself declare v1.0.

## Update 2026-12-18: S20 push proof read in full; checker chain built (R12 still open)

**The two named S20 observations, read from the runs themselves.**
Run 50331646124 (dispatched 15:53:37Z, completed success 16:55:05Z),
full log: 616 tests passed; the save step committed the cycle
(d55a42e), the push was **rejected** ("fetch first" -- the genuine
docs commit 033042a had landed during the cycle),
`push_estado: push rejected; retry 1/5: fetching and merging
origin/main`, "Merge made by the 'ort' strategy",
`033042a..e7a5e8a HEAD -> main`, `pushed on retry 1 (after merging
origin/main)`, and the self-dispatch fired at 16:55:01Z. The next
cycle, run 50343371613, checked out a tree containing that merge
(e7a5e8a is an ancestor of its head 0cb8825): tests, cycle and save
all green, row 2026-12-18T16:55:55Z in `state/evolucao.csv`, state
commit d113631; at reading time that run was still in progress, in
its self-dispatch sleep, not yet completed -- so this records the
steps actually observed, and the run's final conclusion is a later
reading, not a claim made here. S20 stays open, on the alert half
below at minimum. (At the same reading the
robot cohort had not been born yet: no `state/coorte_robo/` on
origin/main f7295e8; its first eligible cycle is the one dispatched
after that sleep.)

**Why the checker needed a chain, and an issue.** The alerter's
hourly schedule produced exactly three runs in about a day
(2026-12-17T23:56Z, 2026-12-18T05:57Z, 13:27Z): the written bound
was not what ran. Two facts shape the fix in
`src/simulador/alerta_cadeia.py` + `.github/workflows/alerta-ciclo.yml`:

- Cadence is now the cycle's proven pattern: check first, sleep
  3,600s, self-dispatch the successor (`if: always()`, so a red
  check never kills the chain -- silence is when the next check
  matters most). The hourly schedule stays only as bootstrap.
- A red run alone alerts nobody here: the host notifies whoever
  triggered a run, and a self-dispatched run's trigger is the
  host's own bot token. So silence also opens **one** issue
  mentioning the repository owner (a mention notifies regardless
  of trigger), escalates once if late becomes dead, writes nothing
  while already reported, and closes itself on recovery so a stale
  issue can never suppress the next alert. An alert-channel failure
  exits non-zero; it is never swallowed.

**One chain, engineered in three layers.** (1) Concurrency group
`alerta-unico`, `cancel-in-progress: false`: per the host's
documentation a group holds at most one running and one pending
run, and a newly queued run cancels and replaces the pending one --
observed live on the cycle's group the same day (scheduled run
50319765955 queued 14:51:02Z behind the sleeping cycle, cancelled
when the 14:52:11Z self-dispatch queued). The sleep inside the
running run sets the cadence whichever queued run survives. (2)
Before dispatching, the run lists this workflow's runs and
dispatches nothing if another is alive: that run is the sole
successor, so self-dispatch never increases the live count when a
successor exists (tested over every alive status). If that query
fails, the successor is dispatched anyway and the step exits 3 --
chain alive, failure visible. (3) At most one successor per run,
bounded dispatch retries, exit 4 if none could be dispatched.

**Honest bound** (`alerta_cadeia.limite_declarado`, derived from
the running constants): thresholds 2.5h/6h + one 1h interval, so
late reported within about 3.5h and dead within about 7h of the
last recorded cycle, plus the run's own work (checker measured
2026-12-18: ~21 ms on the live 331-row record; 2.4s on a hostile
200,000-row one) and host runner-allocation delay, which is not
ours and not guaranteed. The checker is read-only toward the
sample (`contents: read`; never a cycle, never `state/`, never a
thesis or a sample), installs nothing, job timeout 90 minutes.

**How it is born, how it dies, how to resurrect it.** Born: the
first run after this lands -- a manual `workflow_dispatch` starts
it at once, otherwise the next schedule the host actually delivers
does. Dies: host down longer than a job, workflow disabled (long
inactivity, fork), dispatch rejected for good (broken workflow on
main), or a manual cancellation during the sleep. Resurrect: the
kept hourly schedule bootstraps it whenever the host delivers one
(observed: hours, not minutes -- that gap is the residual risk, and
an external watcher is still the only cure, none claimed); a human
can always dispatch it by hand.

**The issue rehearsal, corrected 2026-12-18 (read-only observation
of the live chain, run 50348233141): do NOT rehearse locally.** An
earlier version of this section said to run `verificar-e-alertar`
locally against a stale copy with a token. That is safe for the
sample but proves the wrong channel: the issue author would be the
local token, never the workflow's `github.token`, so the workflow's
`issues: write` permission and the bot-to-owner mention -- the two
things never observed -- stay unexercised, at the price of a public,
permanent false alarm with no rehearsal label, and a dedup-title
collision that could mute a real silence of equal severity. The
named queue item instead: a SEPARATE manual workflow (never a
dispatch into `alerta-ciclo.yml`, which would queue behind the
sleeping checker and contaminate the cadence/collapse observation)
with the same minimal permissions, a synthetic stale CSV generated
on the runner, an explicit rehearsal banner in the body (small
tested code change), a window with a provably healthy cycle, and
closure against the live record right after. Even then the run
proves POST plus closure; "reached a human" closes only with the
owner confirming the notification -- a human act, never faked.

**What remains to observe live before R12 (and S20's alert half)
close:** the chain actually keeping an hourly cadence across
several self-dispatched runs with no duplicates; a schedule firing
mid-sleep collapsing to one chain; and the issue alert reaching the
owner (the redesigned rehearsal above, or a real silence). Until then both stay
open: this section is code and a bound, not an observed alert.

## Update 2026-12-18 (later): the rehearsal is built; dispatching it is the owner's act

The redesigned rehearsal above now exists as code and tests:
`src/simulador/ensaio_alerta.py`, `.github/workflows/ensaio-alerta.yml`
and `tests/test_ensaio_alerta.py`. Building it dispatched nothing,
opened no issue and mentioned nobody, and the real alert code
(`alerta_cadeia.py`, `alerta_ciclo.py`, `alerta-ciclo.yml`) was not
edited at all -- unchanged behavior by construction, with its
existing tests still green beside the new ones.

**Shape.** A separate workflow, `workflow_dispatch` only: no
schedule, no push trigger, no self-dispatch, its own concurrency
group (`ensaio-alerta-unico`, never the checker's), a 10-minute
timeout (seconds of work, no sleep to cover), checkout of `main`,
nothing installed, no cycle, no repository write. Permissions are
one step below the checker's set sketched above, on purpose: the
checker needs `actions: write` only to list its runs and dispatch
its successor, and the rehearsal dispatches nothing, so the truly
minimal set is `contents: read` plus `issues: write` -- exactly the
channel under test, the workflow token opening an issue. The
synthetic stale CSV is generated on the runner under `$RUNNER_TEMP`,
refused inside the live record's directory, labeled
`REHEARSAL-SYNTHETIC-NOT-A-REAL-RECORD` in filename and rows, and
judged by the real health code (it must read exactly "dead", 2h past
the running threshold, or nothing is posted).

**Guards, all refusing with a non-zero exit and no issue written:**
the committed live record not provably healthy (late, dead, future
clock, no data, malformed or unreadable -- judged before the API is
even asked); a real alert issue open (that issue belongs to the
checker chain and is never touched here); a rehearsal issue already
open (a failed closure of the bot's own rehearsal -- a human looks
first; a run never closes an issue it did not create; a same-title
issue from anyone else is ignored, see the authorship fix below);
more open issues than the bounded, paginated listing can see
(unverified refuses, never guesses). The rehearsal title
(`[REHEARSAL] Dead-man's switch alert rehearsal - not a real
silence`), its banner-first body and its own marker cannot collide
with the real dedup, which matches one exact title from the
workflow bot and reads its own severity marker; tests prove both directions against the real
checker -- an open rehearsal neither mutes a real late/dead silence
nor is closed or escalated on a healthy check, a real escalation
touches only the real issue, and the rehearsal never writes to the
real issue. Also tested: two rehearsals in a row, a pre-existing
open rehearsal, malformed/empty/missing live CSVs, a token refused
by the API (loud, no residue), a failed closing comment (closure
still happens), a failed closure (loud, issue named), the live
record turning unhealthy mid-run (rehearsal still closed, run red,
the real checker owns the real alert), and the workflow's static
shape (manual only, minimal permissions, no sample path, short
timeout; parsed where a YAML parser exists, the host being the real
oracle on push).

**The closure trade-off, written plainly.** The same run that
creates the issue re-reads the live record, comments the result and
closes the issue. The mention notification is born at creation, so
closing seconds later does not un-send it -- but a closed rehearsal
proves only POST plus closure with the workflow's token. It does
**not** prove the notification reached a human; that closes only
when the owner confirms having received it, a human act never faked
or assumed here. Closing is still the right trade: an open rehearsal
left behind is residue that can confuse a reader and blocks the next
rehearsal by guard, while the closed, bannered issue stays as the
permanent labeled record.

**How it runs -- the owner's decision and act, nobody else's.**
After this lands on `main`, the owner picks a moment when the last
recorded cycle is recent (well inside the 2.5h late threshold,
ideally soon after a cycle, so the window cannot cross a threshold
mid-run) and no alert or rehearsal issue is open, then dispatches
"Alert issue rehearsal (manual only)" on `main` -- the Actions tab's
"Run workflow" button, or `gh workflow run ensaio-alerta.yml --ref
main`. No inputs, no token to supply: the workflow's own token is
the point. Expected: a green run in about a minute, one bannered
rehearsal issue created and already closed, and a mention
notification for the owner. A red run names its own reason (refused
window, or an API failure with the issue number when one exists).
The owner then confirms -- or denies -- that the notification
actually arrived; only that confirmation, recorded here, closes the
"issue alert reaching the owner" observation. It does not close R12
or S20 by itself: the chain's hourly cadence across several
self-dispatched runs and a schedule collapsing mid-sleep are their
own live observations, still owed above. Until the owner dispatches
it, this section is built and tested code, not an observed alert.
Paper trading only.

**Authorship, mangled answers and pagination (2026-12-18, offline
adversarial fix; no workflow dispatched, no issue created, no new
live observation -- R12 and S20 stay open exactly as above).**
Three proven defects in this chain, each reproduced against fakes
before the fix. (1) Dedup matched a public title alone, so any
passer-by could silence the dead-man's switch by opening the exact
title with the marker, the checker would comment on and close that
foreign issue on recovery, and a foreign rehearsal title blocked
the rehearsal forever. Both lookups now require the workflow bot
(`github-actions[bot]`) as author; a same-title issue from anyone
else, or with no author the API names, is ignored entirely --
never dedup, never a blocker, never written to. (2) A non-JSON,
HTML, truncated (`IncompleteRead`) or non-UTF-8 API answer escaped
raw past "guard unverified, dispatch anyway", killing the chain
with no successor; read, decode and parse (and wrong-shape JSON at
the guard and the listing) are `ErroApi` now, so that path is
actually reached. (3) The checker read one page of 100 open issues,
so an alert buried behind 100 newer ones was neither deduped on
nor closed. One bounded listing is shared with the rehearsal: ten
pages plus a probe, newest first requested explicitly; a short
page proves the whole list (exactly 1,000 included, no longer
misread as "more than 1,000"), and only eleven full pages (at least
1,100 open) are unverified. There the callers differ on purpose:
the rehearsal refuses, while the checker -- whose silence is the
failure -- alerts anyway, naming the unverified dedup in the issue
itself (a duplicate is noise; the new alert is the newest, so the
next check dedups on it), and on a healthy check writes nothing
and warns that re-arming past the bound is unverified. Cadence,
concurrency groups, titles, markers and the rehearsal's design are
unchanged; this is code and offline tests, not an observed alert.
Paper trading only.

## Update 2026-12-18 (last): cadence and duplicate collapse observed live

This supersedes the "still owed" cadence and collapse observations
above. Observed live, as recorded in `REGUAS.md`: three checker checks
about 60 minutes apart (17:20, 18:21 and 19:21 UTC), and the duplicate
collapse itself -- a scheduled run (50360588558) queued pending behind
the self-dispatch sleep, the finishing run's log said it was already
pending and the sole successor, dispatching nothing, and that scheduled
run then checked green and took over the chain alone, no duplicate and
no false issue. What remains unobserved is issue delivery to a human:
the rehearsal (`ensaio-alerta.yml`) is built, was NOT dispatched, and
needs the owner's dated go-ahead. S20 and R12 stay open on human
delivery alone, and v1.0 is NOT declared while S20 is open. Paper
trading only.

## Update 2026-12-18 (wallet switch): silence behind a fresh control alerts

DATED_QUEUE.md item 17, built as its own slice
(`src/simulador/alerta_carteiras.py`, called by the same checker step;
no workflow, permission, cadence or control-threshold change -- the
state tree is the control record's own directory, and the checker
still installs nothing, writes no `state/` and runs no cycle). The
base defect was proven before the fix: a sleeve six control cycles
behind a fresh control read "OK ... no issue write needed", exit 0.

**Judged in cycles, not hours, because that is what the record
proves.** Every wallet records every cycle it runs, trade or no
trade -- suspended shorts, a governor pause, a kill switch refusing
trades, weekly DCA and no signal all still write that cycle's row --
and all wallets in one cycle share one timestamp. One missed control
cycle is the duplicate guard's legitimate asymmetry (an early retry
the control accepts and a sleeve correctly refuses); **two** prove
the wallet did not run a cycle it was offered, whatever the guard's
minimum interval is, and **six** read as stopped, mirroring the
control's own reasoning in the unit the record proves. The control's
2.5h/6h bound is untouched and no new wall-clock threshold exists:
host jitter, a total price outage and a stopped scheduler move every
wallet together and remain the control alert's job alone, so a whole
tree stopped opens no second issue. Declared bound: a wallet failure
is reported at the first checker check after the second missed
control cycle is committed -- at most one checker interval plus the
run's own work and host runner-allocation delay, not guaranteed. If
the control itself stops there are no further cycles to miss, and the
control alert owns the tree; an unreadable control leaves wallets
unverified by name and closes no wallet issue as recovered.

**One aggregated issue** (`Dead-man's switch: wallet silence or
failure`), its own title and marker beside the control alert's and
the rehearsal's, the same bounded listing and workflow-bot
authorship rule: a cohort stopped whole is one mention naming every
wallet. The marker fingerprints which wallets in which state, never
ages or counts, so the same failure aging writes nothing, while a
wallet joining, crossing six cycles, changing state or recovering
beside wallets still down updates the issue with a mention; the last
recovery closes and re-arms it. Unreadable, missing or empty records
and future timestamps alert at the first check, by wallet name. The
rehearsal's healthy window now means the whole tree: a wallet down,
or a wallet alert open, refuses it before anything is posted.

**What it cannot see, named.** Expected wallets come from the
committed record alone (sleeve directories; the cohort manifesto),
never from importing the strategy code a broken strategy would take
down with it -- so a code-declared sleeve that never recorded a
directory, and a directory deleted whole, are not detectable until a
committed sleeve registry exists (its own slice, left open). The
record carries no retirement or operator-off registry either, so a
retired sleeve, a cohort thesis stopped on version drift and the
cohort switched off by environment read as silence on purpose;
registering retirements is a policy decision, not an alert's guess.
Only each wallet's last row is judged, from a bounded tail (64 KiB,
growing only to the cohort tape's own 1 MiB window; the whole tape is
never read): this proves a cycle was recorded, not that its values
are right -- earlier corruption and nonsense values remain tape
validation's dated slice. A healthy check prints and writes exactly
what the control-only checker did, pinned by test on a copy of the
live tree. Code and offline tests only: no workflow was dispatched,
no issue created, and S20/R12 still wait on the same human-delivery
observation as above. Paper trading only.

## Rehearsal dispatched 2026-12-18 (owner decision, healthy window)

Provably healthy first: the 22:04Z cycle committed (state
733bcb3), CI green, no open issue, checker chain alive. Run
50398823181 succeeded: rehearsal issue #1 opened 22:09:52Z and
closed 22:09:53Z in the same run, bannered as not a real silence.
That proves POST plus closure with the workflow's own token.
Whether the mention notification reached a human is still
unobserved: R12/S20 stay open until the owner confirms receipt.

## Update 2026-12-18 (manual CLI): alerta_ciclo judges the wallets too

The named queue slice, built as its own noted change because it widens
what the manual CLI's exit code means. The live chain has judged every
wallet since the wallet switch above, but `PYTHONPATH=src python -m
simulador.alerta_ciclo` still judged only the control, so a person
checking by hand could read OK, exit 0, over a wallet stopped for six
control cycles. It no longer can.

**The exit is now the whole tree's.** `main` reuses the chain's own
judge (`alerta_carteiras.verificar_carteiras` -- the same missed
control cycles, two alert and six read as stopped, the same
last-row-only claim, no second logic to drift) over the control
record's own directory, and exits with the worse of the two codes,
exactly as the chain already did: 0 only when the control is fresh
*and* no recorded sleeve or cohort wallet is silent, unreadable or in
the future; 1 for a late control, a wallet two cycles behind or a
clock problem; 2 for a dead or unreadable control, a wallet six cycles
behind, or a wallet record that cannot be read. Failing wallets are
named, at most 100 listed (the wallet issue body's own cap) with the
omitted count stated and the code covering the whole set, names inert
so a directory name cannot paint the terminal. The control's 2.5h/6h,
its lines and its what-to-check list are untouched; the one word that
can change is the first, which reads ALERT when a wallet is down
behind a fresh control, because a hurried reader's first word must be
the tree's, not the control's alone (`[ok]` beside it still names the
control's own state). A control CSV copied out of its tree says 0
wallets were beside it and the reading is the control alone; an
unreadable control names the wallets unchecked and claims no wallet
health -- neither is dressed as wallets verified. A mistyped `--agora`
is now a usage error, not a traceback.

**No compatibility flag, deliberately.** No workflow or script
consumes this CLI's code -- the chain runs its own
`alerta_cadeia verificar-e-alertar` step -- and the `--agora` rehearsal
reads the same, so a `--so-controle` escape would only keep the defect
available. `alerta_ciclo.verificar` itself stays control-only: the
chain and the rehearsal call it and then judge wallets themselves, and
widening it would double-judge and change their decisions behind their
backs. No workflow, permission, cadence, threshold, cycle path or state
changed; the CLI is still read-only and standard library only. What the
wallet half cannot see is the wallet switch's declared list above,
unchanged: no sleeve or retirement registry, last row only, values
unjudged -- a manual OK proves cycles were recorded, not that they were
right. Proven on a copy of the real tree judged half an hour after its
last control cycle: the output gained exactly one line (`wallets: 33
checked, none silent or unreadable`), exit 0 before and after, for
about 3.7 ms of CPU (1.6 to 5.4 ms median, bounded tails per wallet;
500 stopped wallets read in about 58 ms with the listing capped). Code
and offline tests only: S20/R12 still wait on the same human-delivery
observation as above. Paper trading only.

## Update 2026-12-18 (pinning, 0.7.15): no moving tag executes here

Item 13's pinning half is built. Every action in all four workflows
is pinned to a full commit SHA, resolved from the official
repository two ways (the moving tag ref and the exact release tag
pointing at the same commit), never copied blind:
checkout v4.4.0 `11d5960a326750d5838078e36cf38b85af677262`,
setup-python v5.6.0 `a26af69be951a213d495a4c3e4e4022e16d87065`,
upload-artifact v4.6.2
`ea165f8d65b6e75b540449e92b4886f43607fa02`. The workflow headers carry the
update path, and `tests/test_pinning_workflows_2026_12_18.py`
refuses a moving tag, an unpinned install line, or a lock line
without its hash. The historical snippet above is shown with the
current pins; as first written it used the moving `v4`/`v5` tags,
and the live checker has since grown the self-dispatch chain
described in the updates between -- the workflow file, not that
snippet, is the current truth.

The installing workflows no longer upgrade pip unpinned or take
open ranges with a write token: `.github/workflows/requirements-locked.txt`
locks 11 packages to one version plus one SHA-256 each
(`--require-hashes`), and the editable install runs `--no-deps
--no-build-isolation`. The scheduled cycle still installs pytest
on purpose: it runs the suite as its gate before trading. Proof
before landing, read-only: run 50416881268 (locked install, full
suite, demo and a temporary artifact upload, success; the proof
branch was deleted), then the pinning branch's own CI run
50417214170, success. Named residue, not hidden: the Python 3.12
patch and the `ubuntu-latest` image still move; the lock is Linux
x86_64 / CPython 3.12, so a runner change fails red and loud
rather than silently; and these action majors run on the
deprecated Node 20 that the runner now forces to 24 -- raising
checkout/setup-python a major is its own slice with the same
read-only proof, before the host removes the forcing
(DATED_QUEUE.md). No workflow was dispatched for this change; the
next hourly cycle is the first write-token run on the pins, and
until it is read that is an observation still to make, not a
claim. Paper trading only.

## Update 2026-12-18 (wallet registries): never-recorded, deleted whole, and retired

DATED_QUEUE.md item 17's two open registries, built as one committed
file, `state/registro_carteiras.json`, in the state root -- never
inside `sleeves/`, so deleting that directory whole cannot delete the
record that names it. The checker still imports no strategy code and
installs nothing: the expected sleeve roster reaches it as data,
generated from `agente.SLEEVES` by
`scripts/gerar_registro_carteiras.py` (roster and order; a recorded
sleeve expected since its own first row, an unrecorded one since
registration, retirements preserved, never generated) and pinned to
the code by test, so adding a sleeve without the registry is red in
CI instead of a silent hole in the checker. Candidates declared in
code but never live, and the cohort's conditional thesis (funding
gate plus a dated decision, in no manifesto roster), are expected by
nobody -- pinned by the same test.

A registered sleeve with no directory alerts once two control cycles
after its expected-since have been offered, the same derived line
every wallet gets: the first cycle after a registration may have
checked out before it landed, the second cannot explain itself, so a
birth never false-positives and never-recorded and deleted-whole read
the same, named as both. A recorded directory nobody registered is
still judged for silence. A retirement is a dated entry
(`sleeve/<name>` or `cohort/<name>`, effective instant at or after the
switch-off lands, a reason; never the control) and answers silence
only: missed cycles alert nobody and the wallet is named as retired
in the chain log and the manual CLI, while a missing or unreadable
record, a future row, and a row recorded after the retirement stay
named problems. An entry naming no known wallet is a problem beside
whatever its typo failed to silence; cleaning a wallet out whole
removes code, registry, retirement and directory in one dated change.
Today the retirement list is honestly empty -- no wallet is retired,
and none was invented to fill the file.

Strict reading, distrusted whole: a registry missing beside recorded
wallets, a symlink, a file past the manifesto's 1 MiB cap, or any
malformation (shape, typo'd or extra key, escaping name, duplicate,
unparseable instant, reasonless retirement) is one named `registro`
problem that expects nothing and suppresses nothing -- every recorded
wallet is judged exactly as before the file existed. Before birth its
absence is not a failure. Residue, named: the registry, `sleeves/`
and the cohort deleted together read as before birth to the checker
(the CI test refuses that tree); a cohort thesis stopped on version
drift or switched off by environment still reads as silence until a
dated entry says otherwise; only each last row is judged, values
unjudged; live delivery to a human remains the same unobserved
observation as above.

Proven on the frozen live tree (19 sleeves, 14 cohort wallets, judged
half an hour after its last control cycle): 33 checked, no problem,
exit 0, and not one new line in the manual or chain reading -- the
retired line exists only when a retirement does. CPU within noise of
the base (median 4.1 ms before, 3.9 ms after, whole check);
pathological cost linear in a capped file (3,000 never-recorded names
19 ms, 12,000 names 72 ms, issue body 28.8k characters either way
under the existing 100-listing cap; a 5 MB registry refused by size
before parsing). No cycle, sample, decision, fee, limit or workflow
changed; the control's 2.5h/6h and the two/six missed-cycle lines are
untouched. Paper trading only.
## Update 2026-12-18 (Node 24 majors): the pins leave deprecated Node 20

The named residue above is built, all three actions, because all
three needed it: read at their own pinned SHAs, checkout v4.4.0,
setup-python v5.6.0 and upload-artifact v4.6.2 each declare
`using: node20` -- upload-artifact was not already on 24. The newest
stable release of each at the official repository, with `using:
node24` read in the action.yml at the candidate SHA itself (never
presumed from the major) and each SHA verified two ways (the exact
release tag ref, a plain commit tag, and the commit that tag
resolves to; the moving major tag agreed): checkout v7.0.1
`3d3c42e5aac5ba805825da76410c181273ba90b1`, setup-python v7.1.0
`6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`, upload-artifact v7.0.2
`cf430e030ddbb5b0abf93d22962f4752f3646cd9`. Every workflow changed
together; the guard test needed no edit (it fixes no version, only
the full-SHA-plus-exact-version shape and one pin per action) and
still refuses a moving tag.

Breaking changes checked against the real use, not the headline.
Checkout: v5 is the Node 24 runtime (runner 2.327.1 or later; the
hosted runner proved it below); v6 stores persisted credentials in
a separate file under the runner temp directory instead of
`.git/config`, with git fetch and push working automatically and a
caveat only for container actions, of which there are none here --
this is the one change that touches the cycle's state push, so the
proof exercised authenticated fetch through those credentials, and
the push itself remains the first write-token cycle's observation,
not a claim; v7 refuses fork pull request code only on
`pull_request_target` and `workflow_run`, triggers no workflow here
uses. Its action.yml inputs are otherwise identical, so
`fetch-depth: 0` and `ref: main` mean what they meant.
Setup-python: v6 Node 24 plus an optional `pip-version`, v7 removes
a `pip-install` input never used here, drops end-of-life Pythons
(3.12 is not one) and adds an optional mirror defaulting to the
official source; no cache is requested anywhere, and the cache
default did not move. Upload-artifact: v6 Node 24 by default, v7
adds `archive`, defaulting true (false is the opt-in single-file
direct upload); hidden files still default excluded, overwrite
still false, no-files still a warning -- identical to v4.6.2 for
`state/` and `results/`, which hold no hidden file today.

Proof before landing, read-only, on the branch: run 50419603574,
success -- full-history checkout (not shallow), authenticated
`git fetch origin main` and `ls-remote` through the persisted
credentials, locked install on CPython 3.12.16, the full suite
(1659 passed, 1 skipped), the demo, and a temporary directory
artifact upload shaped like the cycle's (artifact `pin-proof-node24`
present), with no Node 20 deprecation warning in the log. The
temporary steps were then removed; nothing was dispatched by hand.
Observation, honestly open: when this was read, no write-token cycle
had yet run even on the 0.7.15 pins (run 50415493121, started
2026-12-19T00:06:25Z on the pre-pinning commit, still in its
self-dispatch sleep; main was already 5dd0bb6), so the first cycle
after this lands is the first write-token run on pinned actions at
all -- its state push through the new credential file and its report
artifact are observations to read, not claims here. Residue
unchanged: the Python 3.12 patch (3.12.16 in the proof) and the
`ubuntu-latest` image still move, the hash lock is Linux x86_64 /
CPython 3.12 and fails red on a runner change, and Node 24 will one
day be the deprecated runtime -- the workflow headers carry the
update path for that day. Paper trading only.
