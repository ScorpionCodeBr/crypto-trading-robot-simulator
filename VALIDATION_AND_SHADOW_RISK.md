# Honest validation + shadow risk (2026-12-17)

> **Everything here is an auxiliary diagnostic over past data. It is
> not P1 evidence, it cannot approve or swap a thesis, and it cannot
> retune a parameter.** The gate (PORTAO.md) accepts only live time:
> ≥30 live days and ≥30 closed live trades, beating the rulers in the
> same window. Code cannot manufacture market time; it can only make
> self-deception harder. Fictitious money only, no live state touched.

## What was built

| Module | What it does |
|---|---|
| `src/simulador/validacao.py` | Rolling non-overlapping segments of the **frozen** engine (nothing is fitted, so a train/test split would be theatre); purged K-fold with 7-day embargo for labelled trades; Monte Carlo of closed trades (bootstrap + permutation, deterministic seed); costs stressed 2× (and 5×); pessimistic shadow fills (+0.40%/trade declared provision); minimum-sample floor (30 closed trades, same as the gate); closed-candle stripping; a metamorphic **lookahead detector** (poison the future — any earlier decision that changes was peeking); simplified PBO that **refuses** thin samples |
| `src/simulador/custos_diagnostico.py` | Full cost ruler per model: price gross − taker − slippage provision + funding = net marked; spread as a declared shadow memo (no book is recorded — never double-counted into the base); closing cost `None`/`n/m` when positions are not supplied, never zero |
| `src/simulador/risco_sombra.py` | Risk in **shadow only**: 6%/24h daily loss limit, 18% drawdown kill-switch (close everything, not merely cancel), a re-arm rule that needs a recorded human decision + ≥7 days + recovery or a new thesis version; aggregate exposure across models; correlation / effective bets; volatility and labelled pseudo-ATR (closes only); quarter-Kelly as a capped diagnostic, `aplicavel=False` always |
| `src/simulador/monitoramento.py` | Lean monitoring: structured JSON events (post-trade, stops, funding, shadow), cycle health with dead-man status (>2.5h late, >6h presumed dead, no data ≠ healthy). No metrics server, no dashboard stack |
| `scripts/demo_validacao_risco.py` | Deterministic synthetic demo by default; `--snapshot` runs the same diagnostics on a recorded snapshot |

Turning any shadow limit on live would change the pre-registered
sample being measured: that is a dated decision by the owner, never a
side effect. A test proves shadow evaluation leaves its inputs and a
live-shaped wallet byte-identical.

## Parameters are ours, calibrated, declared

No ready-made numbers were imported from any paper. Calibration data
(auxiliary): the five recorded 121-day snapshots through the live
engine — control thesis worst day −4.63%, worst drawdown 14.57%;
buy-and-hold worst day −15.43%, drawdown up to 43.25%.

- **Daily loss 6%/24h**: beyond the thesis's worst observed day, before
  the live governor's 10%/24h buy pause.
- **Kill at 18% drawdown**: above the worst observed thesis drawdown
  and above the stops' own envelope (≤80% exposed × 15% stop ≈ 12%);
  18% means gaps or a bug ate the stops.
- **30 closed trades** minimum: the gate's own floor. **30-day
  segments**: 121 closes give exactly 3 independent windows — few, and
  the report says few. **7-day embargo**: the score's fast input is
  7-day momentum.
- **Pessimistic shadow +0.40%/trade**: 0.20% full spread (10 bp/side)
  + 0.30% extra slippage. A provision, not a book measurement.
- **Kelly**: quarter Kelly on the Wilson 95% *lower* bound of the win
  rate, capped at the live 4% slice, refused under 30 closed trades.

## Demonstration numbers (auxiliary, past data — read the warnings)

Recorded snapshot ending 2026-12-15, control thesis, live engine:

- Cost ruler: gross **+US$ 653.46**, taker 47.80, slippage provision
  23.90, funding 0.00, net marked **+581.76**; spread memo 47.78;
  closing `n/m` (the plain backtest result does not expose position
  sizes). Score-baixo is the warning case: gross +25.34, costs 76.17,
  net **−50.83** — a "profit" that was only uncounted fees.
- Segments: **+8.25% / −1.63% / −0.80%** (1 positive, 2 negative;
  only the first segment reaches 30 closed trades). The full-period
  +5.82% is one good month carrying two bad ones.
- Cost stress: 1× +5.82%, **2× +5.09%**, 5× +2.92%, pessimistic shadow
  +3.88% — this snapshot survives stressed costs; that says nothing
  about the next regime.
- Monte Carlo (58 closed trades): bootstrap median +6.43%, p5 +0.08%,
  4.8% negative — **but** bootstrap drawdown p95 (4.09%) is about half
  the actual curve drawdown (7.88%), because closed sequential trades
  ignore correlation and open positions. Tails are understated, in
  writing, in the result itself.
- Kelly diagnostic: win rate 46.6%, Wilson lower bound 34.3%, payoff
  1.94 → **0.11%** suggested vs the live 4% slice. Sobering, and still
  only a diagnostic: sizing changes need a pre-registered version.
- Lookahead: future poisoned ×3 after day 80, 1,001 earlier decisions
  unchanged. One cut is a check, not a proof for every day.
- PBO: **refused** (3 segments < floor of 4). A PBO here would be a
  coin flip wearing a lab coat.
- Shadow replay: control curve fires nothing; buy-and-hold curve hits
  the shadow kill at 19.23% drawdown (before its −10.71% day, which
  correctly never fires — it is already halted) and never self-re-arms.
- Correlation: mean pairwise **0.723** over 30 days → 20 coins ≈
  **1.36 effective bets**. The list is one bet wearing 20 hats.

Synthetic demo (seed 42) shows the refusals working: 25 closed trades
→ insufficient sample, Kelly refused, PBO refused, and a +0.12% base
result that turns −0.19% at 2× costs.

## Honest limits

Daily closes only (intra-day stops fire at the close; true ATR is
unknowable without highs/lows); survivor universe of coins still
listed when recorded; 3 segments per snapshot; spread and shadow
fills are provisions, not measurements; Monte Carlo understates tails
(measured above); correlation in calm windows understates crash
correlation; shadow risk has never protected anything real — it
records what it *would* have done. P1 (live days/trades) and P2
(testnet days) remain market time, unfaked.
