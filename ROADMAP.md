# Roadmap — from alpha simulator to real robot (accelerated)

> State on 06/12/2026: **alpha, ~75% as a simulator, ~30% as a
> money-making strategy.** The real 90-day backtest lost 48%, and the
> agent has only done 1 real cycle so far. Nothing here is a promise
> of profit.
>
> **Deadline decided by the owner on 06/12/2026: everything ready in
> at most 10 days, real version (Phase 3) on day 11, Phase 4 right
> after.**
>
> ⚠️ **Honest warning, kept on record:** a deadline does not change
> numbers. If on day 10 the strategy is still losing on paper,
> launching with real money on day 11 is expected to lose real money.
> That is why day 10 has a go/no-go checkpoint (below): if the numbers
> are bad, Phase 3 starts on testnet and with a minimum amount, and
> only grows once it proves it wins. The owner decides on day 10,
> with the numbers in hand.

## Phase 0 — Alpha (now, day 0) — 75% of the simulator ready

**What already exists:**
- Coin score (trend, momentum, volume, volatility, stability)
- Backtest + walk-forward, metrics (Sharpe, Sortino, drawdown)
- Agent every 1h, real prices (Binance, CoinGecko as fallback)
- Buy (long) and short without leverage (BTC, ETH, BNB, SOL)
- 20% reserve in USDC, stops, per-trade limits
- Thesis self-assessment, financial report, security plan

**What is missing to leave alpha:**
- [ ] Scheduled cycle running on its own for 7 days in a row, without failure
- [ ] At least 20 real cycles recorded in `state/evolucao.csv`
- [ ] Short tested in a real cycle (open and close with profit or stop)
- [ ] Cycle failure rate from API limits below 5%

## Phase 1 — Simulator beta (24 hours — until 07/12/2026, 06:22)

**Goal:** prove the thesis pays for itself on paper.

- [ ] Intraday price (1h candles) instead of daily only
- [ ] Take-profit: sell part of the position when it hits the target
- [ ] Rebalancing: bring each coin back to its cap (16% long, 8% short)
- [ ] Buy, sell, short, and stop alerts
- [ ] Simple dashboard with capital evolution and trades
- [ ] Automatic comparison with buy-and-hold and DCA

**Criterion to move on:** 24 hours operating on its own, beating
buy-and-hold and DCA over the same period, with maximum drawdown below
20%. If it loses, the thesis is redone before moving on.

## Phase 2 — Simulator v1.0 (from 48 hours — 08/12/2026, 06:22 — until day 10)

**Goal:** a reliable simulator anyone can test with.

- [ ] Expand from 6 to 10 coins, only if Phase 1 proves it is worth it
- [ ] Test other theses in the backtest (mean reversion, grid)
      and keep the best, with numbers
- [ ] Complete documentation for contributing (README, guide, examples)
- [ ] News as a secondary brake (pause buys on grave news)
- [ ] 7-day final report becoming routine, with the thesis updated

**Go/no-go checkpoint — day 10:** with 10 days of simulated
operation, the owner decides with the numbers in hand: if the return
is positive and better than buy-and-hold and DCA, Phase 3 launches.
If it is negative, Phase 3 starts only on testnet and with a minimum
amount.

## Phase 3 — Real robot on Binance (right after, IF the simulator succeeds)

**Goal:** trade with real money, starting small.
Details in `PLANO_FUTURO.md` (section 4) and `PLANO_SEGURANCA.md`.

If the simulator succeeds at the day-10 checkpoint (positive return,
better than buy-and-hold and DCA, with a good probability of being
right), Phase 3 starts right away, without waiting: Binance account +
KYC, trade-only key, withdrawals off, validated testnet, swapping
paper execution for real orders (ccxt/python-binance) keeping the
same rules, cloud server, hard daily loss limits, kill switch,
starting with a small amount the owner accepts losing.

**Criterion to increase the amount:** keep winning in real trading,
with the same behavior as the simulation. If it loses 3 days in a
row, back to the testnet and the thesis is redone.

## If the simulator fails — keep testing

If at the checkpoint the simulator is losing, there is NO real
launch. The work goes back to the simulator and keeps testing until
it is ready: redo the thesis, test other strategies in the backtest
(mean reversion, grid), adjust parameters, and only leave this cycle
when it generates paper gains with a very good probability of being
right — positive and consistent return, better than buy-and-hold and
DCA, over more than one test period. Only then, right after, does
Phase 3 begin.

## Phase 4 — Expansion (right after Phase 3, if it succeeds)

- [ ] 25 coins, with harder liquidity filters and 4% per coin
- [ ] Version for perpetuals DEX (e.g. Hyperliquid) as a second front
- [ ] Automatic parameter tuning (without changing the thesis without a test)

## Rules that apply in all phases

1. Never trade with real money before its time, never ask for a
   private key, seed, or API key in the chat or in the code.
2. Never erase an error: a refuted thesis stays recorded with date and reason.
3. No phase moves on without numbers: backtest + walk-forward + real
   simulated operation, always comparing with buy-and-hold and DCA.
4. The owner decides the coins and the amounts; the agent decides the
   rest on its own and notifies when it needs a decision from him.
