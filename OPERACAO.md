# Operation — cycle push, token scope, labelled legacy residue

Paper trading only. This file records operational facts verified on
2026-12-17, so nobody has to rediscover them or guess.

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
