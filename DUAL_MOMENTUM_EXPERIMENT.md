# Dual Momentum Risk-Adjusted — isolated paper experiment

**Pre-registration:** 2026-12-31, before the sidecar's first cycle.  
**Strategy version:** `dual_momentum_risco-v1`.  
**Sample path:** `state/coorte_dual_momentum/`.  
**Status:** code registered; sample birth occurs only on a successful Binance-price + recorded-book cycle after this change reaches `main`. No result is claimed before that birth.

This is one new hypothesis, not a change to `controle-v2`, not a thirteenth wallet added to the existing `ROBOT_COHORT.md`, and not permission to trade real money. The original 12-thesis cohort remains frozen. The sidecar has three new wallets born together: this thesis, buy-and-hold and DCA. All three use the same market tape, costs, simulated executor, risk governor and pre-trade limits.

## Hypothesis

A long-only strategy can capture broad crypto-market advances while avoiding some prolonged declines if it requires both:

1. **Absolute momentum / broad regime:** Bitcoin's last closed daily close is above its 30-day simple moving average and its 30-day return is positive.
2. **Asset-level trend:** an eligible asset's last closed daily close is above its own 30-day simple moving average and its 30-day return is positive.
3. **Relative momentum adjusted for realised risk:** rank eligible assets by their 30-day return divided by their 20-day population standard deviation of daily returns; hold at most the five highest-ranked assets.

The ranking is a dimensionless historical-strength score, not a forecast or probability of future return. Bitcoin is the regime reference and is not itself ranked for the five slots.

## Frozen rules

| Item | Registered value / rule |
|---|---|
| Regime reference | Bitcoin |
| Broad trend | Close > SMA30 AND 30-day return > 0 |
| Asset trend | Close > SMA30 AND 30-day return > 0 |
| Ranking | 30-day return / 20-day daily-return volatility |
| Holdings | Top 5 eligible non-Bitcoin assets |
| Rebalance | Weekly, on the sidecar's birth cycle and every 168 hourly cycles after |
| Position target | 16% of initial capital per selected asset |
| Maximum target exposure | 5 × 16% = 80% of initial capital |
| Stablecoin reserve | At least 20%, enforced by the common wallet/guard |
| Hard stop | 12% below average entry; checked each cycle at the execution price |
| Asset exit | On any cycle, close when its closed close is at/below SMA30 or its 30-day return is non-positive |
| Broad risk-off exit | On any cycle, close all available long positions when BTC is no longer above SMA30 with positive 30-day return |
| Direction / leverage | Long only; no leverage; no shorts |
| Fees | Existing `Config` spot taker + slippage model |
| Execution | Existing faithful simulated executor, actual recorded top-of-book where available; declared fallback assumptions remain visible |
| Sample capital | Same fictitious US$ 10,000 initial wallet as each ruler |

The signal reads closed daily closes only. The current open day's price is used only for valuation, stops and simulated execution; it does not enter SMA, return or volatility calculations. A missing BTC regime reading blocks new positions. Existing asset positions can still exit when their own closed trend is measurable. Reduce-only exits remain available through the common execution/guard path.

## Frozen judgement floor

The sidecar report may say `elegivel_para_consideracao` only after all these conditions are met in the same recorded window:

- at least **90 whole live days**;
- at least **30 fully closed positions** (partial trims do not count);
- net return is **strictly positive** after paid fees and estimated closing costs;
- net value exceeds both same-window sidecar buy-and-hold and DCA, each re-run from the same birth and prices;
- maximum drawdown is at most **20%**.

This is eligibility for a later human review only. It is not a winner declaration, not P1 evidence, not permission to replace the control thesis and not P2/testnet approval. The ordinary P1 gate in `PORTAO.md` still requires its own corrected-engine live sample and historical-regime tests.

A change to any signal window, ranking, cap, rebalance frequency, exit, or criterion is a new version with a new sidecar name, manifest and clock. No threshold sweep, retuning, early winner selection or stopping a losing candidate under this version.

## Multiple comparisons

The declared comparison universe is **13 hypotheses**: the 12 hypotheses in the frozen original cohort plus this one new sidecar candidate. The two rulers are benchmarks, not hypotheses. At a naive 5% per-hypothesis threshold, 13 simultaneous hypotheses have a theoretical family-wise false-positive chance of about **48.7%** if tests were independent; a Bonferroni reference is `0.05 / 13 ≈ 0.00385`. These strategies are correlated, so this arithmetic is a warning, not a calibrated probability. The existing sidecar report prints the 13-hypothesis denominator alongside the candidate's one-wallet result.

## Historical research protocol

Before interpreting the first prospective cycle, run the frozen v1 rule on the recorded 121-day snapshots using the delayed-execution mode:

```bash
python -m simulador.main backtest --snapshot data/recorded/binance-20coins-121d-2026-12-15.json --variante dual_momentum_risco --execucao-atrasada --walk-forward
python -m simulador.main backtest --snapshot data/recorded/binance-20coins-121d-ate-2026-08-15.json --variante dual_momentum_risco --execucao-atrasada --walk-forward
python -m simulador.main backtest --snapshot data/recorded/binance-20coins-121d-ate-2025-08-17.json --variante dual_momentum_risco --execucao-atrasada --walk-forward
python -m simulador.main backtest --snapshot data/recorded/binance-20coins-121d-ate-2025-12-16.json --variante dual_momentum_risco --execucao-atrasada --walk-forward
python -m simulador.main backtest --snapshot data/recorded/binance-20coins-121d-ate-2026-04-16.json --variante dual_momentum_risco --execucao-atrasada --walk-forward
```

These existing snapshots have already been inspected while designing the project and are therefore **exploratory / model-development evidence**, not five independent untouched holdouts and not a route to P1 approval. Keep every result, including losses. The next formal confirmation must use a fresh, disjoint period chosen by a rule before its result is seen. For each qualifying historical regime, the target is positive net return, superiority to both same-window rulers, drawdown <20%, Sharpe >0.5 and a walk-forward test return no more than 10 percentage points below train. A passing single window is not enough.

The delayed mode is intentionally conservative relative to the legacy same-close backtest: it forms the signal from closes through yesterday and uses today's close as the execution-price proxy. It is still a daily-data sensitivity model, not intraday OHLC, queue, depth, partial-fill or market-impact truth. The sidecar's faithful executor does use recorded spreads and a declared impact/latency model, but depth remains unavailable and the report must continue to disclose assumed volume and fallback spread.

## Isolation and commands

The live scheduled cycle calls this sidecar only after the live wallets and original 12+2 cohort have been persisted. It uses the already-collected prices and book; it makes no extra market-data request. Its files live only in `state/coorte_dual_momentum/`.

Read its report:

```bash
python -m simulador.relatorio_coorte --coorte coorte_dual_momentum
python -m simulador.relatorio_coorte --coorte coorte_dual_momentum --json
```

The experiment is paper-only. There is no exchange key, account, order transport, mainnet path, or real-money authorisation in this work.
