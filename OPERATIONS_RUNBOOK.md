# Operations runbook — where this would run 24/7, deploys, backup, incidents

> **Status (2026-12-17): paper trading only, no account created, no
> server rented, no key in existence.** This is slice R18 of
> [REGUAS.md](REGUAS.md): the hosting and operations plan rehearsed on
> paper before anything needs it. It authorises nothing. Testnet still
> needs gate P1 plus an express dated decision
> ([RUNBOOK_TESTNET.md](RUNBOOK_TESTNET.md)); real money needs P1 + P2 +
> a further express decision. Where this file and older text disagree
> about the kill switch, [RUNBOOK_TESTNET.md](RUNBOOK_TESTNET.md) wins:
> the switch stops new orders and **never liquidates positions on its
> own** — closing is a separate, human, reduce-only decision.

## What runs today, and why it is enough for paper

The hourly cycle runs on a hosted CI scheduler (one job, tests first,
state committed back to this repository, a concurrency group so only
one cycle chain runs at a time). Measured 2026-12-17: the agent cycle
step itself took about 35 seconds; the rest of the hour is the job
waiting to dispatch the next cycle. For fictitious money this is the
right size: free, state is public and auditable, and a lost hour costs
an hour of sample, never money.

It is **not** a home for a robot with a key, for reasons that are
structural, not cosmetic:

- no stable outbound IP, so an exchange IP allowlist cannot pin the key;
- shared, ephemeral runners are the wrong place for a signing secret;
- scheduling is best-effort (runs can be delayed or dropped), and a
  long sleeping job is a workaround, not a scheduler;
- robot state must never be committed to a public repository.

## Where a robot would run (decision made on paper, no account)

**One small, single-purpose cloud virtual machine**, chosen at P2 time
against the criteria below — no provider is picked here, because prices
and terms must be read then, not remembered now.

Requirements, each tied to a failure it prevents:

| Requirement | Why |
|---|---|
| Static public IPv4 | Exchange key allowlisted to that address only |
| 1–2 vCPU, 2 GB RAM, SSD | The cycle is seconds of Python per hour; bigger is waste, smaller risks OOM during reports |
| Linux LTS, automatic security updates, reboot window outside cycle times | Unpatched single-purpose boxes are how keys leak |
| NTP synchronised, clock drift monitored | Signed requests die on drift; never widen `recvWindow` to mask it |
| Region near the exchange's endpoints, jurisdiction reviewed by the owner then | Latency is irrelevant at hourly cadence; legal/terms fit is not |
| SSH key only, no password, firewall default-deny, no inbound port except SSH from the owner's address | [PLANO_SEGURANCA.md](PLANO_SEGURANCA.md) §5 |
| Nothing else on the box: no web server, no dashboard, no other project | Every extra service is attack surface next to a key |
| Disk and memory alerts; logs rotated | A full disk mid-write is a state-corruption classic |

Rejected, with reasons: **home PC** (power, network, no static IP, a
machine people also browse on); **serverless/functions** (no stable IP
without extra plumbing, state and locking get harder, not easier);
**several replicas** (at hourly cadence, two writers are a bug factory;
one writer plus a dead-man's switch beats fake high availability);
**the CI scheduler** (above).

Process model: a system timer fires one cycle process per hour, a lock
file refuses a second concurrent cycle, the process exits when done.
No long-lived daemon holding state in memory — every cycle starts from
the state on disk, reconciles against the exchange before deciding,
and writes state atomically (tmp + fsync + replace, as
`estado_atomico.py` already does for paper).

Cost honesty: this file invents no price. At P2 time the owner gets
current quotes for the smallest tier meeting the table, plus backup
storage, and decides with those numbers. Until then the cost is zero
because nothing is rented.

## Deploys, gated by tests

1. Nothing deploys from a dirty tree. A deploy is a **named commit**
   whose full test suite passed in CI (`PYTHONPATH=src python -m
   pytest tests/ -q`) and which was reviewed if it touches orders,
   stops, limits or keys.
2. On the box: fetch, check out that exact commit in a fresh directory,
   install pinned dependencies into its own virtual environment, run
   the suite again on the box, and only then flip a `current` symlink.
   A red test anywhere means the old version keeps running.
3. Never deploy inside a cycle window. For paper this is already a
   lived lesson: a code push landing while the hourly cycle commits
   state used to reject the cycle's push and lose the hour; since
   2026-12-17 the safe push fetches, merges and retries instead
   (proved live 2026-12-18, run 50331646124, merge e7a5e8a; a real
   same-file state conflict still stays red by design)
   ([OPERACAO.md](OPERACAO.md), [SAFE_PUSH.md](SAFE_PUSH.md), S20). The robot version of that
   rule is stricter: deploy only when no cycle is running and the next
   is not imminent, and watch the first cycle after a deploy end to end.
4. Rollback is flipping the symlink back to the previous named commit
   and reconciling state against the exchange before the next cycle.
   State written by a newer version is never silently read by an older
   one: if the state format changed, the rollback plan is written
   before the deploy, or there is no deploy.
5. Strategy changes are not deploys like the others: theses are frozen
   and versioned, and a swap happens only under the pre-registered
   criterion ([PORTAO.md](PORTAO.md)). Operations never retunes a thesis
   to fix a bad week.

## State, backup and restore

Paper: the repository **is** the backup — every cycle commits `state/`,
so any clone holds the full history. Robot: state and logs live only on
the box, backed up **encrypted, off the box, after every cycle**, with
retention covering at least the whole testnet/evidence window, and the
backup key held by the owner, never on the box next to the data it
protects. Secrets are not in the backup: a restored box gets its key
again through the vault/0600 path in
[RUNBOOK_TESTNET.md](RUNBOOK_TESTNET.md), or not at all.

Restore order: stop the timer → restore state to a fresh directory →
verify hashes against the backup manifest → run the read-only panel
and the gate collectors and compare with the last known reading →
reconcile against the exchange (open orders, positions, balances) →
only then let a cycle decide anything. A divergence is investigated,
never auto-fixed; an open order unknown locally is a possible
intrusion until understood.

### Rehearsal record (paper, 2026-12-17)

Done twice, in throwaway clones, live state untouched:

- Clone of `4665e7b`: `state/` deleted in the copy, restored from git,
  36 files SHA-256 identical, `funding-evidencia` output identical.
- Clone of `2941677` at 2026-12-17T17:06Z (after the nine tournament
  sleeves were born, so the bigger state): `state/` deleted, restored
  with `git checkout -- state/`, **65 files SHA-256 identical** to the
  pre-deletion manifest, `funding-evidencia` output byte-identical
  (19.39 h / 20 covered cycles at that reading).

Honest limit: this rehearses the paper restore and the verify-then-run
discipline. The encrypted off-box backup cannot be rehearsed before a
box exists; its first restore drill is part of the P2 checklist, before
the first strategy order, and a backup that has never been restored
counts as no backup.

## Monitoring and the dead-man's switch

The failure that matters most at hourly cadence is silence. An external
watcher (not a process on the same box) alerts a human when:

- no successful cycle for more than 3 hours, or a cycle ran but state
  did not advance;
- a funding cycle is uncovered or the covered streak breaks (paper:
  the 7-day clock; the collector's output decides, not edited text);
- cash or total value at zero (emergency: final thesis report at once,
  buys stopped, owner notified — never wait for a scheduled report);
- drawdown beyond the pre-registered limit, a trade above its cap, a
  repeated error, clock drift, disk nearly full, backup older than one
  cycle, or any kill-switch engagement.

Routine success stays silent. Alerts say what stopped, what a human
must decide, and what happens if nobody does.

## Incidents (first move, then the file that owns the detail)

| Incident | First move | Detail |
|---|---|---|
| Cycle stalled / scheduler silent | Check the watcher, then the job log; never run two cycles to "catch up" | This file; [OPERACAO.md](OPERACAO.md) |
| Code error in a cycle | State from the last good cycle stands; fix with a test, deploy by the rules above | §Deploys |
| Price source down or absurd | No source, no trade; breakers refuse the datum | `qualidade_dados.py` (S16) |
| Timeout on an order write | Unknown, never failed: query the client order id, adopt what exists | [RUNBOOK_TESTNET.md](RUNBOOK_TESTNET.md) |
| Rate limit / ban | Back off; a ban is a hard stop, never routed around | [RUNBOOK_TESTNET.md](RUNBOOK_TESTNET.md) |
| Suspected key leak | Revoke first, investigate second; kill switch on | [PLANO_SEGURANCA.md](PLANO_SEGURANCA.md) §8 |
| Box lost or disk dead | New box, restore by the order above, reconcile before trading | §State, backup and restore |
| Cash / total value zero | Buys stopped, final thesis report with numbers, owner notified now | [PORTAO.md](PORTAO.md) |

Every incident stays recorded with date, cause and what changed. The
record is never erased to make a chart look better.

## What this does not do

No account, no server, no transport, no key, no price quote, no
provider chosen, and no claim that hourly paper cycles prove anything
about live execution. R18 closes as a **plan rehearsed on paper**,
which is what its criterion asks; standing the box up is P2 work, gated
by P1 and an express decision.

⚠️ Simulation project. Not a forecast or investment advice.
