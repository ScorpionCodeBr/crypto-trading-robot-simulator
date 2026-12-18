# Strategy

## The idea in one sentence

Buy (with paper money) a few coins with an uptrend, moderate momentum,
relevant volume, and controlled volatility — and sell at the stop if
they fall 15%.

## Score v2 (0 to 100)

| Component | Weight | Rule |
|---|---|---|
| Trend | 25 | Price vs. 30-day average |
| Momentum | 25 | 7-day change, capped at ±20% |
| Volume | 15 | 24h volume; with no data, it scores 7.5 (neutral) |
| Volatility | 20 | Less volatility = more points |
| Stability | 15 | Fewer sharp drops in 30 days |
| Liquidity | -10 to +5 | Adjustment: below US$ 10 thousand takes 10 pts off |

Buy/sell thresholds are per thesis, frozen and versioned in
`agente.VARIANTES` (the single source, gate P0.5 in PORTAO.md):
the control thesis buys at score >= 60 and sells below 55; other
sleeves differ on purpose, to be compared live. At most 4% of
capital per coin, 20 coins monitored, 20% USDC reserve floor.
The backtest runs the same cycle engine as the live agent.

## Short — betting on the fall (bitcoin, ethereum, BNB, and solana)

Shorts are currently SUSPENDED for new positions (gate P0.3):
funding was unmeasured before 2026-12-16 and is since
measured/applied via an OKX proxy that is not yet verified, so
short P&L is still missing most of its funding term. Already-open
shorts are still managed and closed. Short P&L in this result is provisional — funding term only
partly measured (gate P0.3, `PORTAO.md`): funding was unmeasured
before 2026-12-16 (the Binance futures endpoint is region-blocked
from the cloud runner); since then an OKX proxy rate is measured
and applied, but it is not yet verified (needs >= 7 consecutive
covered days), and new shorts are suspended until verification. When funding is verified, the restricted
rule in the shorting sleeves is: score <= 35 AND 7-day momentum
below −10%, unleveraged, 8% of capital, bitcoin/ethereum/BNB/solana
only, +10% stop.

## The 6th coin: stablecoin (USDC)

The cash is USDC, the dollar stablecoin. USDC is not scored or
bought like the others — it is the reserve. The 24/7 agent's rule
is: never let the USDC cash fall below 20% of the portfolio's total
value (US$ 2,000 out of US$ 10,000), and at most 4% per coin across
20 monitored coins — that is, up to 80% invested. Sales return to USDC. Buys are paused if they
would threaten that reserve. The cash rotates: sale money returns to
USDC and can be used for the next buy, so it doesn't sit idle
forever — it waits for the next strong signal or a dip to buy cheap.

## Limits — read before trusting the backtest

- **The score does not predict the future.** It ranks the past.
- **Overfitting is real.** A rule that works in one period may break
  in another. That is why walk-forward exists (70% train / 30%
  test): if the test is much worse than the train, be suspicious.
- **Synthetic data proves nothing.** `--demo` mode only proves the
  code runs.
- **Fees are Binance's, the same as the real robot.** Long (spot):
  taker 0.1% + slippage 0.05%; short (futures): taker 0.05% +
  slippage 0.05%; zero gas. Rates live only in `config.py`; the fee
  recorded in the history is the fee deducted from cash (gate
  P0.5). Funding on futures shorts is measured and applied every
  cycle through an OKX proxy rate since 2026-12-16 (before that it
  was charged as zero live and is re-measured from settled rates
  where reconstructable), but that proxy is not yet verified, which
  is why new shorts are suspended (gate P0.3). In the real market, an
  illiquid token costs much more to exit.
- **CAGR is only valid for periods of 1 year or more.** Annualizing
  90 days of gains would give an absurd number (e.g. 661%); that is
  why the simulator shows "—" in those cases. Win rate also only
  appears when there are closed trades.
- **Anti-scam does not guarantee safety.** Passing the filters only
  means it passed the filters. Rug pulls, honeypots, and malicious
  contracts are not detected by liquidity and volume.
