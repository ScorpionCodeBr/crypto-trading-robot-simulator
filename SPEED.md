# Speed, measured (2026-12-18)

Response speed is quality, checked like correctness: the main paths
are timed on real data, the places where third-party or supplied
data enters are timed on hostile synthetic inputs, and a regression
or a pathological cost is a defect. Speed is never bought by cutting
tests, security or verification; every optimisation below carries an
equivalence proof (same outputs, same refusals), and every ceiling
refuses explicitly -- nothing is silently truncated, subsampled or
approximated. No declared ceiling is not "fast", it is unbounded,
and where a ceiling was deliberately NOT set, the reason is named.

Method, honestly: a shared VM under other load (load average 3-11
during the runs, CPU throttled), Python 3.12. Every number is
therefore a ceiling, not a benchmark claim; medians and minima are
given where repeated, and before/after pairs matter more than
absolute values. Live state was only read; the cycle ran on a copy,
offline, with recorded series and no exchange network (the live
cycle's network stages -- price, funding and book fetches, with
their rate-limit waits -- are not in the local number). Hostile
inputs are synthetic and labelled as such. Paper trading only; the
live P1 sample was not touched: no fix here changes a live decision,
fee or wallet, and that is proved below, not asserted.

## Normal paths, real data (before; unchanged unless named)

State at measurement: 20 models, 2,382 evolution points in total,
control history 5,079 rows, recorded snapshot 20 coins x 121 days.

| Path | Median | Min | Reps |
|---|---|---|---|
| Panel, 20 models + gate clocks | 3,116 ms | 1,119 ms | 5 |
| State reconciliation, 20 models | 472 ms | 408 ms | 5 |
| Tournament judgement (tape + rulers recomputed) | 132 ms | 97 ms | 5 |
| Financial report (control) | 22 ms | 22 ms | 5 |
| Backtest, one thesis, 121 days | 1,125 ms | 892 ms | 5 |
| Three-number comparison, 121 days | 2,387 ms | 998 ms | 5 |
| Walk-forward train/test, 121 days | 1,606 ms | 1,006 ms | 5 |
| Rolling segments, 121 days | 1,116 ms | 1,017 ms | 5 |
| Monte Carlo, 2,000 sims x 40 trades (synthetic) | 397 ms | 318 ms | 3 |
| Full local cycle, 20 models, no network, state copy | 2,276 ms | 2,154 ms | 3 |

The panel after the fixes below: median 1,516 ms, min 1,069 ms on a
quieter machine -- and byte-identical output (same SHA-256 of the
whole panel dict, base code vs new code, same state, same instant).
At today's sample size the quadratic defect below was still small;
its cost is in the projection, which is the point of measuring it.

## Defects found and fixed, with equivalence

### 1. The P1 evidence was quadratic in the sample (the real one)

`_pior_dia` and `_perdas_sem_pausa` rebuilt the preceding-24h window
from `pontos[:indice]` for every point, in both functions, for every
wallet the panel collects (20 models plus the candidate comparison).
Hourly points, synthetic, per wallet:

| Points | Before (worst day + losses) | After |
|---|---|---|
| 720 (30 days) | 1.23 s + 1.89 s | 1.4 ms + 1.4 ms |
| 2,160 (90 days) | 10.42 s + 13.33 s | 4.0 ms + 4.1 ms |
| 4,380 (182 days) | 46.41 s + 32.29 s | 8.2 ms + 8.2 ms |
| 8,760 (1 year) | did not finish inside a 240 s budget with the rest | 17.6 ms + 78.7 ms |
| 43,800 (5 years) | -- | 214 ms + 285 ms |

A one-year hourly sample would have made the panel take hours, per
wallet arithmetic alone. Fix: one monotone-deque sliding window
(`_picos_24h_anteriores`), amortised O(1) per point; pause lookup by
bisect. Equivalence: the brute force lives in
`tests/test_rapidez_2026_12_18.py` as the oracle -- seeded records x
duplicate timestamps x gaps, unsorted input (keeps the original
index-order meaning), non-positive values, the exact 24h edge, the
same-instant edge -- plus, at measurement time, every real wallet
(20 wallets, 2,382 points, peaks and losses identical) and the
whole-panel hash above.

### 2. Shadow replay was quadratic

`reproduzir_sombra` handed the whole prefix to the shadow engine at
every point, which rescanned it twice. The engine reads exactly two
things from a prefix -- the all-time maximum and the last 24h -- so
the replay now passes the peak point plus the 24h window to the SAME
engine (no forked rule). 8,760 points: 0.79 s; 43,800: 4.92 s.
Equivalence against the whole-prefix replay (events and final mode)
is test-checked on seeded records with crashes.

### 3. Exponential and unbounded diagnostics now refuse by name

- **Simplified PBO** enumerates every half-split. 16 segments x 20
  variants: 21.4 s. 20 segments: not finished in 60 s. Two years of
  30-day segments (n=24) is 2,704,156 splits. Ceiling: splits x
  variants <= 400,000, else a refusal naming the count and the fix
  (fewer, longer segments). A sampled split set would be a different
  diagnostic and is not faked under the same name. Real use today:
  3 segments per snapshot; 12 x 20 still answers (924 splits).
  Refusal measured at 0.1 ms.
- **Monte Carlo**: simulations x trades <= 4,000,000 (the default
  2,000 simulations still fits 2,000 closed trades -- years of this
  simulator). 2,000 x 5,000 did not finish in 60 s before; it refuses
  in under a millisecond now. `simulacoes < 1` used to die with an
  `IndexError`; it is a named `ValueError`.
- **Purged folds**: more folds than trades, or over 1,000, refused.
  100,000 folds over 1,000 trades did not finish in 30 s before.
- **Rolling walk-forward**: a negative step walked the window
  backwards until an unrelated slice crashed; window and step < 1
  are refused by name.

### 4. A 292 KB zip could expand to 300 MB in the live cycle

The monthly settled-funding archive was decompressed and decoded
whole, unbounded: a synthetic 291,741-byte zip expanding to
~300 MB reached 1,732 MB RSS before the CSV field limit happened to
stop it. The real archive is ~93 rows, a few KB. Ceilings now:
8 MiB zipped, 32 MiB decompressed -- checked on the declared size
before decompressing AND on a bounded read (declared sizes can lie;
one byte past the ceiling is a refusal, not a cut). The same bomb is
refused in 0.9 ms. The settled-history answer is capped at 10,000
rows for a 100-row request. Collection was already fail-open (a bad
source never fails the cycle); it now also cannot eat the runner.
The real-shape archive parses identically (test-checked).

### 5. A nested or giant state file bypassed recovery

A `estado.json` nested 200,000 levels raised `RecursionError`
straight through `carregar_com_recuperacao` -- the backups existed
and were never tried. Recursion and size are now unreadable-file
cases that fall through to the backups, loudly. Ceiling 16 MiB: the
largest real state measured 2,231 bytes and positions are bounded by
the coin list, so the file does not grow with the years. Recorded
snapshots: 64 MiB ceiling (twenty years of daily closes for 20 coins
is ~2 MB; the real snapshot is 30 KB) and nested JSON refused as a
named `ValueError`.

### 6. Absurd API answers, and whole-file reads for one line

Price fetches refuse a coin whole above 200,000 candles/points (real
shapes: 91 candles, ~2,200 fallback points; a synthetic 1,000,000
candle answer took 2.4 s of pure processing, per coin, before).
Honest limit: `requests` has already downloaded and parsed the body
when a list length can be checked, so this bounds the work done on
an absurd answer, not the download; streaming every call site is a
separate named slice. The shadow-tape dedup checks and the evolution
header check no longer load a years-long file into memory to scan or
read one line -- same scan, same answer.

**Live-cycle equivalence, proved end to end:** one full local cycle
(all 20 models, shadows, recorded series, fixed instant, state copy)
under the base code and under this code produced 112 files with the
same names and zero differences outside `atualizado_em` timestamps.

## Measured, deliberately not changed here

- **Scoring is the backtest bottleneck, and it is live.**
  `statistics.mean`/`pstdev` use exact fraction arithmetic; profile
  of one 121-day backtest: ~90% of the time inside `pontuar`, most of
  it `statistics._ss`/`_sum`. Volatility also reads the whole series
  every day, so the backtest is quadratic in days: 121 days 0.89 s
  (min), 365 days 9.8 s, 730 days 37.8 s, 1,460 days not finished in
  120 s (synthetic, shared VM). A float rewrite can differ by an ulp
  and flip a borderline rounded score, so under the hard P1 gate it
  does NOT enter mid-sample. Named for the next sample, with an
  equivalence study (score-by-score over recorded and synthetic
  series) as its entry ticket -- the same door as the other
  next-sample changes. No day ceiling was invented: long backtests
  are legitimate research, now with their cost written down.
- **The record grows linearly, and reads are linear.** Control
  history: 22 rows/cycle x 124 bytes = ~24 MB per model per year;
  evolution ~1 MB/year; the book tape ~46 MB/year. In five years the
  panel reads ~2.4 GB of history CSV (measured: one synthetic
  2,000,000-row, 168 MB history = 27.2 s and 1,469 MB RSS for one
  model; a 1,000,000-row evolution = 12.4 s in the cycle alert; a
  500,000-row intent tape dedup parse = 8.6 s). No ceiling was set
  on the project's own record, because legitimate years reach any
  number chosen today and refusing the record would be worse than
  reading it slowly. The honest fix is a dated design decision
  (rotation, an index, or aggregates beside the tape), not a cap.
  Two concrete wastes are named for that decision: the live cycle
  reads each thesis history three times (before-state, trade count,
  fee sum) where one pass plus the rows just written would do --
  money-adjacent, so it waits for its own equivalence round, not a
  speed drive-by -- and the shadow intent dedup parses the whole
  tape every cycle with a trade.
- **Settled-funding corrections** scan per settlement, but qualifying
  settlements are bounded by a fixed historical cut-off, so the real
  cost does not grow (synthetic 20,000 settlements x 20,000 prices:
  1.1 s, nothing qualified). Money code; left alone.
- **Regexes are clean.** The credential redactor on 200,000-character
  hostile payloads (unterminated secrets, near-miss headers, repeated
  tokens): 1-178 ms each, no exponential or quadratic blow-up. The
  remaining patterns are anchored or single-class. A regression test
  keeps the measured payloads.
- **CSV field bombs** already refuse: a 20 MB single field hits the
  csv module's 131,072-byte field limit in under a second.
- **Absurd numbers are fast but not honest** (correctness, not speed,
  named here because the hostile run found it): a state with
  `qtd=1e308` and an `inf` recorded price made the panel print
  `inf` values instead of refusing. **Closed later on 2026-12-18**
  (re-verified by the 0.5.0 hidden clients on a mutated state copy:
  `qtd=1e308`, infinite cash and NaN cash each exit 1 with a named
  refusal, no traceback). The same review found the remaining
  non-finite door elsewhere — NaN liquidity/volume/age passed the
  DEX anti-scam filter approved, because every comparison with NaN
  is False — and closed it there too, with malformed DEX pairs
  skipped instead of killing the search and snapshot shape refused
  by name. Measured hostile costs that day, shared VM: 20,000
  hostile anti-scam evaluations 2.0 s; a 20,000-coin snapshot loads
  in 4.3 s and a 200,000-close series in 0.6 s (loading is linear;
  the quadratic backtest cost above is the real ceiling, still
  deliberately not capped); a 100,000-day demo backtest did not
  finish in 60 s, which is the caller's declared choice, never a
  silent truncation.

### Hidden clients of 0.6.0 (2026-12-18): rotation + short design

Shared VM under load (load average 1.1-11.4 across the pair, so
ratios and memory, not absolutes); synthetic hostile inputs,
declared sizes, 3 reps unless named.

- **Header union was quadratic**: `ler_segmentado` tested membership
  in the ordered list. One row under 5,001 columns: median 1,097 ms;
  20,001 columns: 10,813 ms. A set beside the list: 7.8 ms and
  71.1 ms, same first-seen order and rows (test-checked).
- **"The inventory streams" did not**: `_medir` materialised every
  timestamp first -- 22.4 MB traced peak for a 300,000-row,
  10,988,903-byte tape. Streamed with local counters: under 0.1 MB
  peak, identical counts, and a corrupt tape still reports the error
  with zero counts (test-checked). Wall time under tracemalloc is
  not quoted; the plan over the same tape is linear (~6.7 s loaded,
  one tape in memory, declared in RECORD_ROTATION.md).
- **Honest linear / refused, measured**: JSONL nested 200,000 deep
  refused in ~2-5 ms; one 50,000,049-byte JSONL line plans in
  ~1.0-1.8 s (linear, and **unbounded** -- no line ceiling is set on
  a maintenance tool reading the owner's own record; the tape in
  memory is the declared cost); a 5 MB CSV field is refused by the
  csv field limit in tens of ms; 2,000-file inventory ~0.7-1.0 s;
  the only regex in the new modules (sample id, capped, fullmatch)
  answers a 1 MB hostile string in under a millisecond, and a 1 MB
  timestamp refuses in ~3 ms. No ReDoS surface found.

### Re-measured 2026-12-18 evening (0.7.5, cohort live)

Shared VM under heavy parallel load (load average 2.6-16.3 across
the runs), so wall times are ceilings and CPU time is given where
the load would otherwise lie. Three reps, median, real state
(20 models, cohort of 14 wallets x 3 cycles) unless labelled
synthetic: panel read-only 4,812 ms wall (min 2,988; 1.01 s CPU in
a later single run), cohort report 177 ms (min 102), financial
report 321 ms, self-assessment 111 ms, recorded 20-coin x 121-day
backtest 1,703 ms, three-number comparison 1,744 ms, walk-forward
1,602 ms, rolling segments 1,076 ms, offline cycle of all
20 wallets on a state copy with recorded series 2,685 ms (no
network, funding fetch, shadows or cohort -- the live cycle's
fetches and rate-limit waits are not in this number). No regression
is separable from the load; the panel's CPU is ~1 s.

Three entries with no ceiling measured before, synthetic:

- **The cohort tape is linear, unbounded, and the panel inherits
  it.** Last real line repeated hourly with no events, 14 wallets:
  90 days (2,163 cycles/wallet, 36.8 MB) 2.53 s CPU, 235 MB RSS;
  365 days (8,763 cycles, 149.1 MB) 11.37 s CPU, 884 MB RSS --
  4.5x the CPU for 4.1x the data, no quadratic found. But every
  panel call re-reads and replays the whole tape, so at one year
  the panel alone carries ~11 s CPU and most of a gigabyte before
  the live record is read. No ceiling was set here: refusing the
  project's own record is worse than reading it slowly, and the
  tape's validation is a dated queue item (items 9/16) whose slice
  should carry this number -- rotation, an index or aggregates
  beside the tape, decided with the record-rotation design, not a
  cap invented in a speed round.
- **The funding clock, five hourly years** (43,800 cycles,
  175,200 observations): 1.27 s CPU, linear, unbounded for the
  same reason; it is read by every panel call.
- **200 sleeves** (synthetic copies of a small sleeve beside the
  real 20): panel median 9,206 ms wall under load (min 5,083),
  201 models -- linear in wallets, no cross-wallet quadratic
  found. Sleeves are code-defined, so this is headroom, not a
  third-party door.

No optimisation landed in this round: the costs above are linear
record growth, and the only smaller wastes sit inside frozen
evidence or tape code, where a constant-factor gain is not worth
touching a running sample's definitions.

### Re-measured 2026-12-18 21:51-21:53 UTC (0.7.7, cohort in the self-assessment)

The one genuinely new path since the 0.7.5 reading is the
self-assessment carrying the cohort section, and it runs inside the
hourly live cycle, so it is measured here rather than assumed.
Shared VM, 4 CPUs, 1-minute load average 3.7 rising to 10.7 across
the runs, so wall time is load, not code: CPU medians (5 reps,
in-process, imports already loaded) are the comparable number, with
the cold subprocess wall median (5 reps, same window) beside them.
Real state only, read-only (the self-assessment written to a
temporary file): 20 models, cohort 14 wallets x 4 cycles, control
history 5,190 lines, last cycle 2026-12-18T21:02:32Z.

| Path | CPU median, in-process | Wall median, subprocess |
|---|---|---|
| Panel, 20 models + clocks + cohort | 815 ms | 5,116 ms (min 3,396) |
| Cohort report | 18 ms | 816 ms (min 521) |
| Self-assessment, now with cohort section | 42 ms | 613 ms (min 483) |
| State reconciliation, 20 models | 223 ms | 1,307 ms (min 1,034) |
| Tournament judgement | 79 ms | 812 ms (min 509) |

No regression is separable from the load, and the panel's CPU is
below the ~1.01 s single run at 0.7.5. The reconciliation timing is
the full path including its honest exit 1 on the known, named
legacy divergence -- a checker that diverges does not exit 0, and
the timing does not hide that. Subprocess walls are mostly the
shared machine plus interpreter and imports; nobody should quote
them as the code's cost.

The limit that does move: the cohort tape's linear, uncapped read
(365 hourly days x 14 wallets measured above at 11.37 s CPU /
884 MB) is no longer only a panel and report cost. The
self-assessment reuses the same collector, so the hourly live
cycle now re-reads and replays the whole tape every cycle too --
trivial at 4 cycles (the whole self-assessment is 42 ms CPU),
roughly eleven seconds and most of a gigabyte inside every hourly
cycle at one year, by construction from the measurement above, not
re-measured on a second synthetic copy. That still sets no cap
here: refusing the project's own record inside its own cycle would
be worse, and rotation, an index or aggregates belong with the
dated tape slice (DATED_QUEUE.md items 9/16/18), which now has a
live-cycle reason, not only a reader's. No other third-party entry
point opened since 0.7.5: the new code reads the project's own
record through readers already measured hostile above.

### Re-measured 2026-12-18 22:30 UTC (0.7.9, wallet alert + tape validation)

The genuinely new paths are the per-wallet silence alert
(`alerta_carteiras`, run by the checker every check) and validation
by name at every cohort tape load. Shared VM, 4 CPUs, 1-minute load
average 2.0-4.2 across the runs (5-minute up to 6.3), so wall time
is load, not code: CPU medians (`time.process_time`, in-process,
imports loaded, one warm-up) are the comparable number. Real state
read-only, self-assessment to a temporary file, the tape tail on a
temporary copy (its reader may cut a truncated final line, so it
never ran on the live record): 20 models, 19 sleeves + 14 cohort
wallets x 5 cycles, 335 control instants, control history 5,212
lines, last cycle 2026-12-18T22:04:13Z.

| Path | CPU median | Reps |
|---|---|---|
| Wallet alert, real tree (33 wallets, control instants preloaded; 33 verified, 0 problems) | 4.0 ms | 21 |
| Control check feeding it (whole `evolucao.csv`, 335 rows) | 1.3 ms | 11 |
| Panel collect + format, 20 models + clocks + cohort | 851 ms | 5 |
| Cohort report + text | 16 ms | 11 |
| Self-assessment, with cohort section | 47 ms | 11 |
| Validated whole-tape load, 14 wallets x 5 lines (`ler_todos_ciclos`) | 4.9 ms | 21 |
| Validated tape tail, 14 wallets (temporary copy) | 5.5 ms | 21 |

Against 0.7.7 above (panel 815 ms, cohort 18 ms, self-assessment
42 ms) no regression is separable from the load and one more cycle
of record; nobody should quote the walls (panel median 2,593 ms
here) as the code's cost.

The new surfaces at scale, synthetic and labelled, in a temporary
tree:

- **The wallet alert is linear in wallets, and its tail is really
  bounded.** 1,000 sleeves 71 ms CPU, 10,000 sleeves 772 ms (3 reps
  each, real 335-instant control). One wallet with a 500,001-row,
  28,500,174-byte evolution answers in 0.34 ms -- kilobytes read,
  not the record -- and a 3 MiB last line, past the declared 1 MiB
  window, alerts `ilegivel` by name in 0.39 ms. The one product
  term is honest: missed cycles are counted by scanning the control
  instants per wallet, so 33 wallets x 43,800 instants (five hourly
  years) is 70 ms and 1,000 x 43,800 is 1.43 s. At the real wallet
  count that is years of headroom; a bisect would erase the term,
  and it is named here rather than patched in a measurement round.
  The control read feeding it stays whole-file and unbounded:
  43,800 rows (2,496,710 bytes) 158 ms CPU, linear, the project's
  own record again -- no cap invented. Fingerprint + issue body for
  1,000 problems: 2.5 ms, and the body measured 212,905 characters
  unbounded -- past the host's 65,536 limit, so the alert write
  itself would have failed. Fixed the same round (0.7.10): names
  capped at 80 characters for display, at most 100 wallets listed
  with the omitted count named, fingerprint still covering the
  whole set.
- **Validated tape load is linear, still uncapped, and the tail is
  constant but not free.** One wallet, last real `buy_and_hold` line
  (2,816 bytes) repeated with hourly keys: 2,160 cycles 278 ms CPU,
  8,760 cycles (24,640,773 bytes) 1,344 ms whole-tape and 1,315 ms
  through the report's reader (3 reps each) -- validation by name
  did not change the shape, and these lines are larger than the
  0.7.5 synthetic, so the absolutes are not a regression pair.
  Fourteen such wallets by construction put ~19 s CPU of tape
  reading alone inside every panel, cohort report and hourly
  self-assessment at one hourly year, which is the same dated
  rotation/index item (9/16/18), now with validation included. The
  cycle's own tail reader is flat -- 39 ms at 2,160 cycles, 40 ms
  at 8,760 -- because the 1 MiB window still parses and validates
  every whole line inside it (~370 lines at this size) before
  keeping the last 300: bounded, honest, and roughly half a second
  per live cycle across 14 wallets once every tape passes 1 MiB.
  No ceiling was set here: refusing the project's own record is
  worse than reading it slowly, and the fix belongs to that dated
  slice, not a speed drive-by.

No optimisation landed in this round; the new code measured clean
at the real size and its two growth terms are named with numbers.

### Re-measured 2026-12-18 22:48-22:54 UTC (0.7.10, tournament at scale)

Measurement round only; no code changed. The committed state is the
same one the 0.7.9 reading above measured -- last cycle
2026-12-18T22:04:13Z, 20 models, 335 control instants, cohort 14
wallets x 5 cycles -- so nothing below is record growth. Shared VM,
4 CPUs, 1-minute load average 0.8 rising to 17.2 across the runs and
heavy CPU throttling (the panel's wall median was 7.0 s against ~1.0 s
of CPU), so CPU medians (`time.process_time`, in-process, imports
loaded, one warm-up) are the comparable number and walls are not
quoted as code cost. Real state read-only; the self-assessment was
written to a temporary file.

| Path | CPU median | Min | Reps |
|---|---|---|---|
| Panel collect + format, 20 models + clocks + cohort | 1,003 ms | 922 ms | 5 |
| Cohort report + text | 18 ms | 16 ms | 11 |
| Self-assessment, with cohort section | 55 ms | 47 ms | 11 |
| Wallet alert, real tree (33 verified, 0 problems) | 5.2 ms | 4.4 ms | 21 |
| State reconciliation, 20 models (honest divergence kept) | 252 ms | 236 ms | 11 |
| Tournament judgement + format, 9 theses | 79 ms | 73 ms | 5 |

The panel is the only path that moved against 0.7.9 (851 ms), and the
move was tested rather than excused: the 0.7.9 code and this code ran
alternately on the same machine, same state, same fixed instant, six
timed panels each -- 0.7.9 920-987 ms CPU, 0.7.10 846-976 ms. The
ranges overlap, so that rise is this machine, not a regression. That
evidence is the panel's alone; the other paths sit within a few
milliseconds of their 0.7.7/0.7.9 readings (cohort 16-18 ms,
self-assessment 42-47 ms, alert 4.0 ms, reconciliation 223 ms,
tournament 79 ms) under a machine that was visibly slower per CPU
second, which is consistent with no change but is not an A/B proof.

Two costs never measured at scale before, synthetic and labelled, in
a temporary tree:

- **The tournament is linear per piece, with a product term nobody
  had priced.** The price tape (`fita_de_precos`, both ruler histories
  merged and conflict-checked) is read once per judgement -- and once
  per panel call, which shares the reader: 2,160 hourly cycles x 20
  coins x 2 rulers (86,400 rows, 4.8 MB) 391 ms CPU; 8,760 cycles
  (350,400 rows, 19.6 MB) 1,674 ms, 179 MB RSS -- 4.1x the cycles,
  4.3x the CPU, no quadratic. But each thesis then re-runs both
  rulers through the live engine over its own window
  (`recomputar_regua`, measured per ruler over a full synthetic tape,
  20 coins, one price per coin per cycle): 720 cycles ~30 ms CPU,
  2,160 ~90-97 ms, 8,760 ~362-371 ms, buy-and-hold and DCA alike.
  By construction from those pieces -- the full judgement at one year
  was NOT timed end to end -- nine theses whose windows all spanned
  an hourly year would pay ~6.6 s CPU of ruler replay plus the single
  ~1.7 s tape read, and every thesis added multiplies the replay
  again: theses x modes x cycles x coins, uncapped, the project's own
  record. Trivial today (the whole judgement is 79 ms at 135 tape
  cycles); the honest fix, when it stops being trivial, is replaying
  each distinct window once and sharing it, or aggregates beside the
  tape with the dated rotation slice (items 9/16/18) -- named here,
  not patched in a measurement round, and no ceiling invented on the
  record.
- **Reconciliation is linear in CPU and unbounded in output.** One
  wallet whose history is nothing but non-finite rows: 50,000 rows
  (2.8 MB) 242 ms CPU, 200,000 rows (11.2 MB) 1,056 ms, 281 MB RSS --
  linear, and it refuses honestly (`ok` false) at every size. But
  every bad row appends a full divergence string and a second
  unreproducible string, with no ceiling on either list: the 200,000
  row result serialises to 48.0 MB of JSON, 4.3x the corrupt input,
  and the CLI prints every divergence in text mode too. Nothing caps
  it today, so a sufficiently corrupt record makes the checker's own
  output the largest artefact in the room -- the same shape as the
  wallet alert's issue body fixed in 0.7.10, one checker over. Named
  for the queue with this reproduction: cap the listed divergences
  with the omitted count named, keep the verdict and the counts over
  the whole record, never truncate in silence.

No optimisation landed in this round; the panel's apparent regression
was disproved by A/B, and the two growth terms above are named with
numbers instead of capped by invention.

### Re-measured 2026-12-18 23:29-23:31 UTC (0.7.12, hidden clients)

State: last cycle 2026-12-18T23:05:48Z, 20 models, cohort 14
wallets x 6 cycles, wallet alert 33 verified / 0 problems. Shared
VM, 1-minute load 1.6 falling to 0.7 (5-minute ~4-5, other fronts
running), CPU medians (`time.process_time`, in-process, one
warm-up), real state read-only, self-assessment to a temporary file.

| Path | CPU median | Min | Reps |
|---|---|---|---|
| Panel collect + format | 955 ms | 810 ms | 5 |
| Cohort report | 22 ms | 16 ms | 11 |
| Self-assessment, with cohort | 57 ms | 46 ms | 11 |
| State reconciliation, 20 models | 249 ms | 230 ms | 11 |
| Tournament judgement + format (shared windows) | 47 ms | 44 ms | 5 |
| Wallet alert (33 verified) | 4.0 ms | 3.2 ms | 21 |

No path regressed against the 0.7.10 reading (panel 1,003 ms,
cohort 18, self-assessment 55, reconciliation 252, tournament 79,
alert 5.2); the machine was quieter here, so the tournament's
79 -> 47 ms is consistent with the shared-window cache but is NOT
an A/B proof of its size, and is not claimed as one. The hidden
clients of this round fixed correctness, not speed (reconciliation
overflow/400-digit/bool/control characters, tournament cache key
missing the config class and instance; see
`tests/test_clientes_0712_2026_12_18.py`), at no measured cost.

One unbounded string named, not capped here: a cohort tape line
whose `tese` is 100,000 characters produces a 100,036-character
identity reason (`coorte_livro.problema_identidade_tese`, repr, so
control-safe). The cohort report already cuts the displayed error
to 200 characters, so its output is bounded; the cycle path's
refusal carries the full reason. Bounding the repr in the shared
question is a live-path wording slice of its own, queued with this
reproduction rather than drive-by patched.

### Re-measured 2026-12-18 23:53 UTC (0.7.13 state, capped state read)

Same committed state as the 0.7.12 reading above -- last cycle
2026-12-18T23:05:48Z, 20 models, cohort 14 wallets x 6 cycles, wallet
alert 33 verified / 0 problems -- so nothing below is record growth.
Shared VM, 4 CPUs, 1-minute load 4.4 falling to 3.0 (5-minute ~6),
CPU medians (`time.process_time`, in-process, one warm-up), real state
read-only, self-assessment to a temporary file.

| Path | CPU median | Min | Reps |
|---|---|---|---|
| Panel collect + format | 885 ms | 781 ms | 5 |
| Cohort report + text | 25 ms | 21 ms | 11 |
| Self-assessment, with cohort | 55 ms | 52 ms | 11 |
| State reconciliation, 20 models | 267 ms | 211 ms | 11 |
| Tournament judgement + format | 45 ms | 43 ms | 5 |
| Wallet alert (33 verified) | 3.8 ms | 3.5 ms | 21 |
| Control check feeding it (whole `evolucao.csv`) | 1.4 ms | 1.1 ms | 11 |

Against 0.7.12 (panel 955, cohort 22, self-assessment 57,
reconciliation 249, tournament 47, alert 4.0) the small moves go both
ways under a busier machine; no regression is claimed or excused
without an A/B, and none was run, because this round changed none of
these paths' work -- a refusal code beside the message the guards
already picked, and the state read below.

The one ceiling that stopped being a stat: `estado_atomico` statted
before reading, in the `.bak1` rotation and in recovery alike, so a
file growing between the two calls was read whole past the declared
16 MiB -- and giant bytes that happened to be a valid object were
rotated over the good backup or loaded as the state. The read itself
is now capped at the ceiling plus one byte, a refusal and never a
cut; a file already giant at the stat is still refused unread, with
its size named, and every normal case keeps the base's verdict,
wording and backup bytes (A/B over 17 file shapes x with/without a
backup, plus the tape and cycle guards over 18 offsets on a frozen
copy of this state). Synthetic, page cache: a 134,217,768-byte state
answers the capped read in 2.0 ms CPU (median of 5) against 93.2 ms
and 128 MiB in memory for the whole read the base did after a small
stat. The bound is the ceiling whatever the file does; the journal's
whole-file reads beside it are the project's own record, linear and
already named above, not a third-party door.

### Re-measured 2026-12-19 00:17 UTC (0.7.14 state, workflow pinning)

State read at the round's base commit: last cycle
2026-12-19T00:07:29Z, 337 control instants, 20 models, cohort 14
wallets x 7 cycles, wallet alert 33 verified / 0 problems -- one
hourly cycle more than the 0.7.13 reading above. Shared VM, 4 CPUs,
1-minute load 1.3 falling to 1.0 (5-minute ~5, other fronts
finishing), CPU medians (`time.process_time`, in-process, one
warm-up), real state read-only, self-assessment to a temporary file.

| Path | CPU median | Min | Reps |
|---|---|---|---|
| Panel collect + format | 888 ms | 828 ms | 5 |
| Cohort report + text | 16 ms | 15 ms | 11 |
| Self-assessment, with cohort | 51 ms | 46 ms | 11 |
| State reconciliation, 20 models | 250 ms | 220 ms | 11 |
| Tournament judgement + format | 50 ms | 45 ms | 5 |
| Wallet alert (33 verified) | 3.3 ms | 3.1 ms | 21 |
| Control check feeding it (whole `evolucao.csv`) | 1.1 ms | 1.1 ms | 11 |

Against 0.7.13 (panel 885, cohort 25, self-assessment 55,
reconciliation 267, tournament 45, alert 3.8, control 1.4) the small
moves go both ways on a differently loaded machine, over a record one
cycle larger; no regression and no improvement is claimed without an
A/B, and none was run, because this round changed no code path at all
-- it pinned the workflows' actions to verified commit SHAs and their
Python dependencies to a hash lock (item 13), proved in read-only CI
before landing. The install those workflows now run was exercised
whole in that proof (locked install, full test suite, synthetic demo,
artifact upload, all success); its wall time on a hosted runner is
not a number this file compares, and no ceiling changed.

The same round's other front (0.7.15) did change a code path: the
last unbounded refusal text. Measured on the hostile shapes,
before against after: a cohort cycle refusal over a
million-character value went from 1,000,036 characters in 1.728 ms
CPU to 200 characters in 0.003 ms (the identity reason's own
200-character ceiling now holds every reason that question
returns, cut before scanning); the cycle alert's unreadable
reading went from 20,223 characters to its 500-character ceiling,
the file and the error still named, rendered inert. Equivalence
over a frozen copy of the real state: tape loads, cohort report
JSON and text, the alert and its CLI byte-identical; in a 57-case
table the accepted/refused set is identical and every reason that
already fit is byte-identical. One linear residue stays named in
DATED_QUEUE.md: the shared wallet question still builds a giant
cash repr in memory before the cut (about 1.7 ms per million
characters), so the refusal text is bounded while that one
intermediate is not yet.

## Ceilings at a glance

| Ceiling | Value | Real shape |
|---|---|---|
| PBO splits x variants | 400,000 | 924 splits at 12 segments |
| Monte Carlo sims x trades | 4,000,000 | 2,000 x tens of trades |
| Purged folds | min(1,000, trades) | 4 |
| Funding zip, zipped / decompressed | 8 / 32 MiB | a few KB / ~5 KB |
| Settled-history rows | 10,000 | 100 requested |
| State file | 16 MiB | <= 2,231 bytes |
| Recorded snapshot | 64 MiB | 30 KB |
| API candles/points per coin | 200,000 | 91 / ~2,200 |

Every ceiling refuses the whole input with the count and the ceiling
in the message. Tests: `tests/test_rapidez_2026_12_18.py` (38 tests;
suite 654 green at writing). Fictitious money only, no forecast, no
claim that any model has proved anything.
