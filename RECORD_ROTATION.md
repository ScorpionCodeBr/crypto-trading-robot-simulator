# Record rotation: the dated design decision (2026-12-18)

SPEED.md measured the problem and refused the easy answer: the record
grows linearly, reads are linear, and "the honest fix is a dated
design decision (rotation, an index, or aggregates beside the tape),
not a cap". ROBOT_COHORT.md named the same debt for the cohort tape.
This is that decision, plus the part that is safe to ship while the
live P1 sample is running: a read-only inventory, a dry-run plan, and
a rehearsal tool that rotates **copies** and proves equivalence on
the spot (`simulador/rotacao_registro.py`). Nothing here rotated the
live record, and the shipped tool contains no in-place mode at all --
that absence is deliberate and tested. Fictitious money only.

## The decision

**Segment, never delete, never summarise away.** A tape's closed
calendar months (UTC) become immutable segment files beside it, under
a manifest that pins each segment's SHA-256, row count, time range
and header. The hot file keeps the current month, the previous month,
and always the newest month present. A segment-aware reader yields
exactly the rows the unsegmented tape yielded, in tape order, and
skips whole segments outside a time window from the manifest's ranges
alone.

```
state/historico.csv                    hot: previous + current month
state/historico.arquivo/manifesto.json segments pinned by hash
state/historico.arquivo/2026-12.csv    immutable, own header
state/historico.arquivo/2027-01.csv
```

The archive is discoverable from the tape's path alone
(`<stem>.arquivo/`), so a reader needs no configuration and a wallet
folder stays self-contained. Segments keep the header of their day;
the reader yields the union of every header, old rows blank in a
column added later -- exactly what the live schema migration in
`agente.registrar_historico` writes today when it rewrites the whole
file (a rewrite that, after rotation, only ever touches the hot
file). One declared exception to check at wiring time: the evolution
migration fills `funding_acumulado_usd` with `0.0`, not blank, on old
rows; every real evolution tape already carries the column, and any
future non-blank fill must be declared in the reader in the same
change that adds the column, with its equivalence test.

Why not the alternatives:

- **A cap** refuses the project's own record one day. Already refused
  in SPEED.md; still refused.
- **Deleting quiet rows** (most history rows are `parado`) destroys
  evidence: the decision tape proves what was *not* traded and at
  what score and price source, funding coverage keys on recorded
  instants, and the reconciliation reports count decisions against
  ledger rows. A cheaper record that proves less is a worse record.
- **Aggregates instead of the tape** create a second source of truth
  that can drift, and money sums are order-sensitive floats (below).
  Aggregates may one day ride *beside* the segments as a verified
  cache; they never replace a row.
- **An index alone** (byte offsets) speeds window reads but leaves
  the hard wall standing: the current git host rejects a single file
  over 100 MB, every hourly append re-hashes the whole growing file,
  and clones carry it forever. Segmentation solves the file, the
  push and the window read in one mechanism; the manifest's ranges
  *are* the index, at month grain.

Monthly, uniformly: a month of the fastest tape (the book) is a few
megabytes, a month of history about two, so no segment ever nears a
host limit, and one rule for every tape beats a size table nobody
re-derives. Compression is not in v1: git already delta-compresses
immutable segments well, and plain CSV/JSONL keeps the record
auditable with `cat` -- a property this project has never traded for
disk.

## What rotates, what never does

Rotates (append-only, time-ordered): `historico.csv`,
`evolucao.csv`, `intencoes_sombra.csv` per wallet;
`livro_sombra.csv`, `qualidade_sombra.csv`,
`funding_observacoes.csv`; the cohort's `ciclos.jsonl` (timestamp in
`chave`); the testnet `registro.jsonl` when it exists.

Never in v1, each with its reason:

- `funding_liquidado.csv` -- not an append-only tape at all:
  `mesclar_liquidado` rewrites it sorted whole, with backfill.
  Slicing it would break the merge that owns it. It grows slowly
  (settlements, not cycles); it gets its own design if it ever
  matters.
- `estado.json`, `risco_sombra.json`, crash journals -- current
  state and caches, bounded by the coin list, not by the years.
- `autoavaliacao.md` -- regenerated, not a record.
- The manifest itself -- one small entry per month.
- Anything not in the policy table: the inventory labels it
  `desconhecida` and it rotates only after a human decision
  classifies it.

Retention is forever. Rotation changes where rows live, never whether
they exist; there is no expiry, no cold tier, no deletion path in the
tool.

## The retention rule, and why the tail is sacred

A month rotates only when it is older than the previous calendar
month **and** is not the newest month present. The second clause
matters: a tape that stopped months ago must not rotate into an empty
hot file. Every bounded-tail consumer reads the hot file alone -- the
idempotent-tape dedup (256 KB tails, `fitas_idempotentes.py`), the
cohort's book for its exact instant (`coorte_robo.livro_do_ciclo`),
the cohort's last cycle line (`coorte_livro.ler_cauda_ciclos`, where
an empty tape means a thesis not yet born), the legacy last-cycle
fallback. Keeping the previous month guarantees at least a month of
tail after any rotation, far more than any retry, dedup or 72-hour
governor window can reach for. The cohort tail is test-proved on a
segmented copy: the cohort's own reader finds the last cycle in the
hot file alone.

What the hot file alone can *never* answer, and therefore what makes
wiring a real round and not a rename:

- The governor's days-below-the-floor walk is unbounded backwards (a
  wallet below the floor for a year needs the year).
- Cycle health reports all-time counts, worst gap and estimated
  missed cycles (`monitoramento.saude_do_ciclo`) -- which is also why
  no "just read the tail" speed fix was taken for the cycle alert in
  this round: it would change the reported numbers, and changing a
  meaning is a decision, not an optimisation.
- The live cycle recomputes all-time trades, accumulated fees and
  "has this history ever held a short" from the whole history, and
  settled-funding corrections scan it too.
- P1 evidence, the tournament, the panel, the financial report and
  the self-assessment read windows or everything, per wallet.

## Honest scope: what segmentation does and does not buy

It buys: no file ever hits the host's 100 MB wall; hourly pushes
re-hash a month or two, not years; window readers (P1 evidence since
the sample start, a 90-day report) open only the segments their
window touches; schema migrations rewrite the hot file, not history;
and immutable segments pinned by hash make tampering or rot visible
(`verificar` names a changed segment, an orphan, a partial rotation
with rows in both places).

It does not buy, and this document does not claim: a faster all-time
read. Everything is still everything, in more files. The live cycle's
all-time arithmetic stays linear in the record until a separate,
named slice carries exact counters forward (the wallet state already
carries the trade count; accumulated fees do not survive exactly
anywhere today -- the evolution rounds them to cents) with a
reconciliation against the tape. That slice is money-adjacent and its
entry ticket is below; smuggling it into a rotation round would be
exactly the drive-by SPEED.md refused.

The two wastes SPEED.md named for this decision, rechecked against
the code as it stands on 2026-12-18: the shadow intent dedup no
longer parses the whole tape (bounded tails landed with the
idempotent tapes), and the live cycle's normal path reads each
history once and reuses the copy for trade count, fee sum and the
journal apply -- the remaining whole-history reads are the recovery
path and the all-time arithmetic itself, which is the counter slice
above, not waste a rotation can remove.

## Refusals are the mechanism's spine

The plan and the rehearsal refuse, by name, a tape with: a torn final
line (no trailing newline -- a crash mid-append or a writer
mid-cycle; the tape's own reader settles it first), a row with no
timezone-aware timestamp, an out-of-order row (segment assignment and
window skipping both break), a blank line, a record misaligned with
its header, corrupt or non-object JSON, a missing segment the
manifest names, an unreadable manifest. A tape in any of those states
is a tape to understand, not to slice. The inventory never refuses a
whole tree: corruption is counted per tape (`erro`, invalid instants,
inversions) and printed.

Crash shape, designed now so the wiring round inherits it: segments
are written first, the manifest second (atomically, the
`estado_atomico` way), the hot file last. A crash before the manifest
leaves orphans `verificar` names and the reader ignores; a crash
before the hot rewrite leaves rows in both places, which `verificar`
names as a partial rotation and which is safe to redo because the
segments are byte-identical slices. Rotation runs as maintenance,
never inside a cycle, and never while a cycle may be writing -- the
torn-line refusal is the guard, not a lock this project does not have.

## When it may activate: the entry tickets

Not mid-P1, and not because the calendar says a month closed. The
live sample's readers still open single paths; rotating under them
would silently shorten the evidence they see. Activation is a
next-sample change (the same door as intention-first and the scoring
rewrite), and each ticket is proved, not asserted:

1. **Segment-aware readers, all of them, with equivalence.** Every
   consumer named above reads through `ler_segmentado` (or its
   successor); the proof is the SPEED.md standard -- same state,
   same instant, byte-identical panel, evidence, tournament and
   reports before and after, on a copy with real segments, plus one
   full offline cycle producing the same files outside timestamps.
2. **The all-time counter slice, separately** (optional for
   correctness, required for the cycle to stop being linear): exact
   counters carried in the wallet state, reconciled against the tape
   on a schedule, float-sum order studied score by score -- the
   accumulated-fee float must be the same float, or the difference
   must be a dated decision, never a rounding discovered later.
3. **The in-place wrapper**: maintenance command, crash order above,
   dry-run plan printed first, `verificar` clean after, and the
   safe-push discipline for the resulting commit (a rotation commit
   is large and must never race a cycle push).
4. **A rehearsal on the real record of that day**, every tape, before
   the first live rotation -- the tool shipped here is exactly that
   rehearsal.

Until then the dry-run is the deliverable, and it is enough: measured
below, no real tape has a rotatable month yet, and the nearest wall
is years away at observed rates. The decision was needed before the
wall, not the rotation.

## The real record, measured (2026-12-18, read-only)

47 tapes, 4,602,966 bytes of state in total; zero inversions, zero
invalid instants, zero unreadable tapes, and **zero rows rotatable
today** -- every tape was born in the current or previous month, so
the honest dry-run answer is "nothing to rotate yet".

| Tape | Files | Bytes | Rows | Largest | 5-year projection, observed |
|---|---|---|---|---|---|
| `historico.csv` | 20 | 4,118,409 | 36,379 | 631,335 (control) | ~1.02 GB across wallets |
| `evolucao.csv` | 20 | 268,647 | 2,402 | 35,739 | ~100 MB |
| `livro_sombra.csv` | 1 | 84,005 | 320 | 84,005 | none: under a day old |
| `funding_liquidado.csv` | 1 | 93,677 | 776 | -- | never rotates in v1 |
| `funding_observacoes.csv` | 1 | 6,726 | 104 | -- | ~12 MB |
| `qualidade_sombra.csv` | 1 | 3,526 | 25 | -- | ~6 MB |
| `intencoes_sombra.csv` | 3 | 3,221 | 7 | 1,554 | none: too young |

The control history observed: 5,101 rows over 12.46 days, 50,676
bytes a day -- 19.1 MB in a year, 93.1 MB in five, the 100 MB wall in
2032 at the observed rate. Observed is a floor: the scheduler drops
cycles (SPEED.md, ruler R12), and at the full hourly cadence SPEED.md
measured (~24 MB a year per model, ~46 MB for the book) the book tape
is the nearest wall, roughly two years out, and a history roughly
four. That is the real deadline for the entry tickets above: not this
sample, and not "someday" either. The cohort tape does not exist in
the committed state yet; fourteen lines an hour is tens of megabytes
a year when it does (ROBOT_COHORT.md), same mechanism, same rule.

## Speed, measured

Shared VM under other load (load average 0.6-5.2 across the runs),
Python 3.12; medians and minima, before/after pairs over absolutes,
the SPEED.md method. Live state only read; the large tape is
synthetic and labelled.

- **Inventory of the real record**: median 1.18 s, min 1.11 s (47
  tapes, 4.6 MB, streaming).
- **Synthetic three-year history** (22 rows an hour, 578,160 rows,
  56,975,110 bytes -- one wallet, full cadence, shorter motivos than
  the real tape, so if anything flattering): whole `DictReader`
  median 10.69 s / min 9.10 s. Rehearsal with all proofs 45.4 s
  (maintenance, several full reads by design; 35 segments, hot file
  1,561,030 bytes, byte and row equivalence true). Segmented whole
  read median 8.61 s / min 8.00 s -- the same cost as unsegmented
  within noise, claimed as nothing else. **90-day window: median
  0.88 s / min 0.59 s segmented (3 files opened, 33 segments skipped
  from the manifest) against 8.98 s / 8.42 s scanning the whole tape,
  rows identical** -- and the gap grows with every year the window
  does not touch. `verificar` over all 35 segments: 10.0 s, intact.

Equivalence, test-checked (`tests/test_rotacao_registro.py`): byte
reconstruction including quoted commas, quotes and a newline inside a
field and CRLF endings; row equality against the plain `DictReader`;
inclusive window equality with skipped segments counted; identical
output from the real row-taking consumers -- financial report
summary, risk governor, cycle health, and the live cycle's all-time
float arithmetic recomputed in tape order; the cohort's own tail
reader on a segmented JSONL copy; a new column reading blank on old
segments; and the hostile set refused or named (truncated tail,
undated row, out-of-order row, blank line, misaligned record, corrupt
JSON, dangerous destinations, partial rotation, orphan segment,
tampered segment, missing segment). The real-state test pins every
file's mtime and hash around the inventory: read-only is proved, not
promised.

## Using the tool

```bash
PYTHONPATH=src python3 -m simulador.rotacao_registro inventario --state state
PYTHONPATH=src python3 -m simulador.rotacao_registro plano --arquivo state/historico.csv
PYTHONPATH=src python3 -m simulador.rotacao_registro ensaiar \
    --arquivo state/historico.csv --destino /tmp/ensaio-historico
PYTHONPATH=src python3 -m simulador.rotacao_registro verificar \
    --arquivo /tmp/ensaio-historico/historico.csv
```

`ensaiar` reports success only after the copy reconstructs the source
byte for byte and reads back row for row, whole and windowed; a failed
proof is a refusal, and the destination is evidence, not a record.
Exit codes: 0 clean, 1 problems named by `verificar`, 2 refused.
Hidden clients (2026-12-18) hardened the edges: a mistyped state or
tape path is refused (never an empty/clean record), a manifest names
plain segment files beside itself or nothing is read from it (an
absolute path used to read outside the archive), repeated columns
and misaligned records refuse in the reader too, naive instants and
swapped window bounds are named, and the inventory truly streams.

## Limits, in one place

Month grain means a window read may open up to a month it mostly
discards; finer segments would trade files for precision nobody has
measured a need for. The rehearsal holds one tape's raw records in
memory -- declared, linear, fine for maintenance, never a cycle path;
the inventory streams. Projections are observed growth over the span
shown, a floor with noise while the scheduler drops cycles, and a tape
under a day old gets none. The cohort and testnet tapes are proved on
synthetic copies because neither exists in the committed state yet.
And the largest limit, plainly: this round decided and rehearsed;
the live record is exactly as unsegmented as it was, by design, until
the entry tickets above are paid in a next-sample round.
