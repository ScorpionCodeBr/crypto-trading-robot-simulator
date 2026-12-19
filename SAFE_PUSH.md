# Safe cycle push (S20) — adversarial audit, local race proof, live-proof plan

Paper trading only. Round of 2026-12-18, front C. Everything below was
measured (throwaway git repositories, hosted run timestamps read with
`gh`), not assumed. No push was made by this front; the integrator
publishes, and the live proof is a plan for the integrator, below.

## What the hosted cycle actually does, measured

Runs of `agendado.yml` on 2026-12-18 (UTC): state commits at 03:38,
04:40, 05:41, 06:42, 07:44, 08:45, 09:46, 10:47, 11:49, 12:50, 13:51,
14:53 — a ~61–62 min chain (about 1 min of work, then the 60 min
self-dispatch sleep), drifting later each hour. Step times of two runs:

- 13:51:07 checkout (2 s, `fetch-depth: 0`), tests 3 s, cycle 28 s,
  save-state step 13:51:47–13:51:49 (2 s), sleep from 13:52:10.
- 14:52:23 checkout (2 s), tests 3 s, cycle 33 s, save 14:53:09–14:53:11,
  sleep from 14:53:35.

So the race window — concurrent push after checkout, before the cycle's
push — is only **~38–44 seconds**, and the whole work part is ~1 minute.
Response speed is healthy; the unbounded part is `fetch-depth: 0` over a
repository that gains ~24 state commits a day (checkout still 2 s today;
no cap is claimed, and this is the number to re-measure).

## Defects found, each red before the fix

1. **The last merge never got its push (medium).** The old loop pushed,
   then merged, five times — after the fifth rejection it merged and
   exited 1 without pushing the merged result. Demonstrated with
   `PUSH_ESTADO_TENTATIVAS=1` and one concurrent code push: merge
   succeeded, script exited 1, remote never received the hour. Retries
   are now merge-and-push rounds.
2. **Merging `origin/<branch>` depends on the clone's fetch refspec
   (medium, latent).** Without a refspec mapping it, `git fetch origin
   main` writes only `FETCH_HEAD`; every retry merged a stale ref and
   failed all five attempts (demonstrated). The hosted checkout does set
   a refspec today, which is luck, not a contract. The script now merges
   `FETCH_HEAD`.
3. **A transient fetch failure was fatal, not retried (medium).** Under
   `set -e`, one failed fetch ended the script (exit 128, one attempt
   mentioned) — the bounded retries never covered the most likely
   failure, a network blip. Fetch failure is now retryable with a small
   linear backoff (3 s × round by default; tests set 0). There was no
   backoff at all before.
4. **A red save step vaporised the hour (medium).** On a real conflict
   the runner was discarded with the cycle's `state/`; report steps are
   skipped after a failure. The workflow now uploads `state/` as the
   `estado-ciclo-falho` artifact on failure (30 days, nothing
   auto-applied).
5. **No job timeout (low).** A hung step held the `agente-unico`
   concurrency group for the host default of 6 h, blocking even the
   scheduled backup queued behind it. `timeout-minutes: 120` (~2× the
   measured ~62 min run).

Checked and sound: merge, never rebase or force (published history is
never rewritten; a merge commit is the honest record of a race);
committer identity is configured in the workflow before the script, so
the merge commit carries the same noreply agent identity as the state
commit (verified in live commits); `fetch-depth: 0`, so a merge base
always exists; the branch is passed explicitly (`HEAD:main`), so a
detached checkout could not misdirect the push; only `state/` is added —
a dirty tracked file or an untracked local proposal cannot ride along
(tested); two hosted cycles cannot race (`concurrency: agente-unico`,
`cancel-in-progress: false`; observed live: a scheduled run queued
behind the chain was cancelled when the next dispatch arrived, never run
in parallel); cancellation mid-push cannot leave partial state, because
the remote ref update is atomic — the hour either landed or it did not,
and the next cycle starts from the remote either way; the token is the
built-in one with `contents: write` + `actions: write` (dispatch), no
stored key. Residual, declared: checkout persists that token in git
config while dependencies install and tests run; and the built-in token
can never write `.github/workflows/` — a merge whose workflow files are
byte-identical to the remote tip is expected to pass, but that specific
case is unproven here, so the live-proof commit must not touch workflows
(below).

## Same-file state conflict: the honest strategy, kept

Append-only CSVs do **not** auto-merge when both sides append at EOF —
demonstrated: both sides appending to `evolucao.csv` is a real conflict,
as is the JSON snapshot. The script aborts, exits 1, remote untouched.
This is kept deliberately: the concurrency group means a same-file state
conflict cannot come from two hosted cycles, only from a human/integrator
push that touched `state/`. `-X ours` would silently discard that push;
`-X theirs` would silently discard the cycle. Red run + failed-state
artifact + next cycle from the remote loses at most one hour and hides
nothing. Different state files touched concurrently merge cleanly
(tested), and the cycle's working tree keeps its own state intact after
the abort, which is what the artifact uploads.

## Local race proof (tests/test_push_estado.py, 9 tests)

Beyond the two original tests: the three defects above; a runner-faithful
race in which a `git` shim lands the concurrent code push **after the
state commit and before the first push reaches the remote** — result:
rejected, fetched, merged (two parents, no rewrite), `pushed on retry 1`,
code and state both present in a fresh clone; different state files;
same-CSV append conflict; dirty/untracked files outside `state/` excluded.
9 passed. Local wall time was ~2 min on a slow shared VM (16 s of CPU);
the hosted tests step measured 3 s with the original git tests — the
integrator should read the first hosted tests-step time after publishing
and record it, rather than trust either number.

## Live proof: executable plan for the integrator (no faking, no broken cycle)

The window is ~40 s, so this is event-driven, not clock-blind. `gh` is
available and authenticated (scopes include `repo`, `workflow`).

Preconditions, in order:

1. **Publish this script/tests first, outside a window**, so the cycle
   that gets raced runs the current script. (A cycle runs the script
   from its own checkout: racing with the very commit that introduces
   the fix would only prove the old script's retry, whose log reads
   `pushed on attempt 2`.) The workflow edit (timeout, artifact) also
   goes in this earlier push, never in the race commit.
2. **Race commit = a later genuine commit** (another front's code/docs)
   that touches **neither `state/` nor `.github/workflows/`**
   (`git diff --name-only origin/main..HEAD` checked), with the full
   test suite green before — the raced cycle runs old code, but the
   *next* cycle tests this commit before trading, so a red commit
   would stop the chain's trading, not just fail a check.
3. **Fast-forwardable at the window:** fetch after the latest cycle
   commit and put the race commit on top of it
   (`git merge-base --is-ancestor origin/main HEAD` must pass). Until
   the next cycle pushes, `main` does not move, so the race push is a
   clean fast-forward.

Timing: derive it from the current run, do not trust a drift table. The
self-dispatch sleep start + 3600 s is the dispatch (e.g. sleep from
14:53:35 UTC on 2026-12-18 ⇒ dispatch ~15:53:35, run created seconds
later, checkout done ~15 s after creation, save step ~55–65 s after
creation; subsequent cycles drift +61–62 min each). Then poll:

```sh
# wait for a run id newer than the current one, then for its checkout
gh run list --workflow agendado.yml --limit 1 --json databaseId,createdAt
gh run view <id> --json jobs --jq '.jobs[0].steps[] | [.name,.conclusion] | @tsv'
# as soon as "Run actions/checkout@11d5960a326750d5838078e36cf38b85af677262"
# is success (poll every 3-5 s; the step name carries the pinned
# SHA since 0.7.15 -- read it from the workflow, it moves with a pin update):
git push origin HEAD:main        # never force
```

Target: push landed within ~15 s of checkout completion, leaving ~25 s
of margin before the save step. Failure modes are safe by construction:
too early (before checkout) ⇒ the cycle simply checks out the new commit
and pushes on attempt 1 — no proof, no harm, use another genuine commit
next cycle; too late (after the cycle's push) ⇒ the integrator's push is
rejected as non-fast-forward — fetch, rebase the still-unpushed genuine
commit onto the new main, retry next window. Expected cost when it works:
the cycle's save step grows by one fetch+merge+push (~2–5 s); no hour is
lost, because conflict and workflow-token cases are excluded by the
preconditions.

Success criteria, all of them: (a) `gh run view <id> --log` shows
`push_estado: push rejected; retry 1/5` and `pushed on retry 1`;
(b) remote `main` tip is a merge with two parents, one being the race
commit, the other the cycle's state commit; (c) the hour's row is in
`state/evolucao.csv`; (d) the previous `main` is an ancestor (nothing
forced); (e) the following cycle runs green on the merged tree. Failure
= any of these missing, or a red run; then S20's push half stays open
with the log quoted.

## What closes S20, and what does not

The push half closes only with the live retry above — local proof, however
faithful, cannot prove the hosted token, checkout and concurrency behave
as read. One caution beyond this front's property: the dead-man's switch
is scheduled hourly (`50 * * * *`) but observed scheduled runs on
2026-12-17/18 were 23:56, 05:57 and 13:27 UTC — the host scheduler drops
most of them, so the "hourly checker" bound written in the alert module
is **not** what runs live. If S20 includes that bound, S20 as a whole
should not close on the push proof alone.

Evidence text if the live proof is obtained:

> S20 push half closed <date>: a genuine code commit (<sha>, no state/,
> no workflows) was pushed into a live cycle's ~40 s window (run <id>);
> the log shows the rejection, fetch/merge and `pushed on retry 1`; main
> is a two-parent merge, the hour's state row is present, the previous
> main is an ancestor, and the next cycle ran green. Same-file state
> conflicts stay red by design, with the failed state kept as a run
> artifact. Local suite: 9 tests in tests/test_push_estado.py.

Evidence text if it is not obtained:

> S20 push half remains open: the safe push is live and every observed
> cycle pushed on attempt 1, and the race is proved locally (9 tests,
> including a concurrent push landing between commit and push), but no
> hosted cycle has yet been rejected, so fetch/merge/retry has no live
> evidence. The executable live-proof plan and its ~40 s window are in
> SAFE_PUSH.md.

## Live proof outcome (2026-12-18, integrator)

Executed exactly as planned. Race commit `033042a` (genuine manual/docs
commit, neither `state/` nor workflows, full suite 616 green before,
fast-forwardable on `a0794a8`). Run `50331646124` was created
15:53:37 UTC, checkout succeeded 15:53:51 UTC, the race push landed
15:53:55 UTC (never force). The cycle's tests (5 s), agent cycle and
save step (15:54:34-15:54:37 UTC) all succeeded, and remote `main`
became `e7a5e8a`, a merge with two parents: cycle state commit
`d55a42e` and race commit `033042a`. The hour's row
(2026-12-18T15:54:24Z) is in `state/evolucao.csv`, the previous main
`a0794a8` is an ancestor, and CI on `033042a` was green
(run 50331711998). That merge commit can only be produced by the
script's rejected-push retry path, so the hosted fetch/merge/retry
behaved as read. Two success-criteria observations remain named, not
claimed, at the time of writing: the run's full log (the host releases
it only when the run ends, after its 60-minute self-dispatch sleep)
and the following cycle running green on the merged tree. S20 as a
whole stays open on its alert half (see R12, reopened).

**Those two observations, read afterwards (2026-12-18, `OPERACAO.md`).**
Run 50331646124's full log shows the push rejected, origin merged and
"pushed on retry 1"; the next cycle (run 50343371613) ran on a tree
containing that merge, with tests, cycle and save green (state d113631;
still in its self-dispatch sleep at that reading, so its final
conclusion was not claimed there). Later the same day the checker chain
was observed live keeping cadence and collapsing a duplicate (scheduled
run 50360588558); S20 and R12 stay open on issue delivery to a human
alone -- the rehearsal is built, not dispatched, and needs the owner's
dated go-ahead (`REGUAS.md`).
