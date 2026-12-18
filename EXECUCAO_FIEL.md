# Faithful execution, data breakers and atomic state (2026-12-17)

Fictitious money only. No key, no account, no real order, and no
provider name or endpoint in the new modules. This slice closes the
engineering gaps named in the 2026-12-17 audit — instant idealised
execution, no data circuit breakers, non-atomic state, and a
rate-limit path that retried a ban — **without touching the running
P1 measurement**.

## The decision: shadow, not retroactive vigour

The P1 sample and the pre-registered thesis criteria were registered
under the live execution model (instant, in full, last price, taker
fee + fixed 0.05% slippage provision). Switching execution or
activating breakers inside the sample would change which trades
happen, at what price and in what size, and make before/after
incomparable — the sample would stop being evidence about anything.

So, technically judged and registered here:

| Slice | Status | Why |
|---|---|---|
| Faithful execution (`execucao_simulada.py`) | **Shadow, off** (`ATIVO_NO_VIVO = False`; the live cycle does not import it) | Prices every intent ideal-vs-faithful and measures the delta. Becomes the default only in a **new** sample, by dated decision |
| Data breakers (`qualidade_dados.py`) | **Shadow by default** (`modo="sombra"` records what would have been blocked, blocks nothing) | Activating changes which cycles trade. Exception in principle: NaN/zero refusal is a bug fix in any sample |
| Atomic state (`estado_atomico.py`) | **Wired into the live path** (`agente.salvar_estado`/`carregar_estado`) | Durability is not part of the thesis: no decision, size or score changes, and a truncated state would destroy the sample it protects |
| Rate-limit/ban policy (`rede.py`) | **Wired into `data.py`** | The old code retried HTTP 418 (IP ban) after at most 60s and capped `Retry-After` at 60s. Respecting a provider's limit is not a strategy parameter; it can only make a cycle fetch less, loudly |

Declared shared-file changes, and only these: `agente.py` (state
save/load), `data.py` (the two 429/418 branches), `.gitignore`
(atomic-state sidecars). Nothing in `state/`, theses, scores, fees or
the gate was touched.

## What each module does

**Faithful execution.** A strategy emits an *intent* (deterministic
client id, side, USD notional, reference price, signal age), never an
order. Refusals first, in venue order: downtime, NaN/zero/negative,
absurd spread, expired signal (signal decay: 10 min for an hourly
cycle), price band / fat-finger, minimum notional, quantity grid and
minimum. Then the price: latency (measured later price when supplied,
otherwise a declared adverse-drift model), half-spread, square-root
size/volatility impact capped at 5%, tick grid rounded **against**
us. Depth caps the fill (partial), the quantity grid rounds down.
Fees are taker only — the live all-in rate already contains a fixed
slippage provision, and charging modelled slippage on top of it would
count slippage twice. There is no maker fee in `config.py` and none
is invented: a limit intent needs an explicit maker rate, queue
position is not modelled, and the result says so.

**Timeout = unknown.** `ExecutorSombra` records the first outcome
under the client id. A simulated timeout returns `desconhecido` —
never "failed"; `consultar(id)` resolves it; a blind resend returns
the recorded outcome instead of a second fill; the same id with a
different payload is a loud conflict. This is the single most valuable
practical rule in the material studied for this slice.

**Breakers.** NaN/inf/zero/negative, short series and future
timestamps are refused. A >35% jump versus the last close is
*quarantined* when unconfirmed and *released with an alert* when a
second source confirms it — bad data and a real crash look identical
from one source, and a naive breaker would block the stop-loss exactly
when it is needed. A spike that reverts is a corrupt point; a jump the
following closes sustain is real history and must not ban a coin for a
month. Also: cross-source divergence >3%, stale price/close, frozen
feed, local-vs-source clock drift, cash-stablecoin depeg (pauses
entries), and systemic failure (>34% of coins unusable pauses the
whole cycle, fail-closed). Every pause carries a written reason and a
flat log row. Thresholds are pre-registered defaults with reasons in
the code, not tuned on results.

**Atomic state.** Temp file beside the target, fsync, `os.replace`,
directory fsync; backups rotated only from a file that still parses
(a corrupt file never overwrites a good backup); recovery reports
which copy it used and raises rather than inventing an empty wallet;
NaN raises before the existing state is touched; a lock serialises
writers where `fcntl` exists. A hash-chained checkpoint journal
detects truncation and tampering and replays the last *verified*
checkpoint.

**Network policy.** `Retry-After` (seconds or HTTP-date) is a floor,
never a cap; if it exceeds the cycle budget the source stops for the
cycle instead of retrying early. Exponential backoff otherwise, jitter
only ever adds wait. 418 stops the source: no retry, no secondary
route, no workaround. A persistent per-IP limit stops the whole source
instead of hammering the next coin.

## Measured in the synthetic demo

`PYTHONPATH=src python examples/demo_execucao_fiel.py` (synthetic,
declared assumptions — not market evidence):

- US$ 400 in a deep coin: faithful execution is **US$ 0.06 cheaper**
  than the live fixed provision (-0.015%). The honest answer for the
  sizes this simulator actually trades may be that the provision is
  generous; the shadow is built to be able to say so.
- US$ 800 / US$ 8,000 in an illiquid coin: **+1.14% / +1.95%** over the
  ideal price. Fidelity bites where liquidity does not exist, which is
  an argument about the coin universe, not about the fee table.
- A US$ 3 residual the live engine fills is rejected below the minimum
  notional; partial depth, stale signal and downtime produce no
  invented fill.

## Honest limits

- Impact coefficient, adverse drift, depth and every threshold are
  **declared assumptions**, not measurements of any venue. Stress them
  (2x, 5x) instead of trusting them. Real spread/depth/volume per coin
  are not collected today, so the shadow cannot yet be run truthfully
  over the live history — collecting them (public, read-only) is the
  activation step, together with real timestamps on `SeriePrecos`
  (until then staleness is reported as *unknown*, never passed in
  silence) and a second source for jump confirmation.
- No queue position, no order book, no intraday gap model for stops
  (stops are still checked once per hour), no margin/liquidation for
  shorts, no funding change of any kind.
- The journal replays **checkpoints, not trades**: `historico.csv`
  records USD value and price but not quantity or cash after the trade,
  so exact trade replay is not possible today and is not pretended.
  Appending to a truncated journal raises loudly until it is repaired.
- CSV appends are still appends (the JSON state is the atomic part);
  the lock is POSIX-only. A ban mid-fetch returns the coins already
  fetched, so that cycle is partial and recorded as such, per the
  existing no-source-mixing rule.
- None of this is P1 or P2 progress. Thesis evidence and testnet time
  are market time; code does not accelerate them.

## Dated update, 2026-12-18: the new sample exists, beside P1

The sentence above -- "the live cycle does not import it" -- needs its
dated correction, not a workaround. By the owner's order of
2026-12-18, the simulated robot cohort (`ROBOT_COHORT.md`) runs
faithful execution in a new, separate, dated sample: `_cmd_ciclo`
imports the cohort lazily, in one block after the live P1 sample has
persisted, behind a fail-safe, and the cohort imports this module.
`ATIVO_NO_VIVO = False` stays true about P1: the live decision path is
unedited, no live decision, fee or wallet reads faithful execution,
and a cycle with and without the cohort is proven identical outside
`state/coorte_robo/` (`tests/test_coorte_equivalencia.py`). Real book
spread and mid, depth `None`, assumed volume and the rest of the
declared limits are frozen in the cohort manifest. The cohort is not
P1, not P2, and calibrates nothing by itself.
