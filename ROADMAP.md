# Roadmap — from alpha simulator to real robot (accelerated)

> State on 06/12/2026: **alpha, ~75% as a simulator, ~30% as a
> money-making strategy.** The real 90-day backtest lost 48%, and the
> agent has only done 1 real cycle so far. Nothing here is a promise
> of profit.
>
> **Gate approved by the owner on 2026-12-15 (`PORTAO.md`,
> `src/simulador/portao.py`): the old day-10 go/no-go checkpoint is
> revoked.** It could have authorised real money on ~10 days of paper
> trading, a DCA benchmark that did not exist in code, numbers nobody
> could re-run from this repository, short P&L missing its funding
> term, and theses redefined in place without a registered swap
> criterion. In its place, three sequential pre-registered gates:
> **P0** reliable measurement → **P1** thesis evidence (≥ 30 live days
> and ≥ 30 closed trades, beating buy-and-hold and DCA in more than
> one regime) → **P2** mandatory testnet (≥ 14 days, whatever the
> paper result was). Day 10 is only a P0 progress review; no
> real-money decision is taken that day. The earliest real money
> could even be discussed is P0 + 30 live days + 14 testnet days, and
> only with a new express decision by the owner.
>
> ⚠️ **Honest warning, kept on record:** a deadline does not change
> numbers. If the strategy is still losing on paper, launching with
> real money is expected to lose real money — which is why the gate,
> not the calendar, decides.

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

**Day 10 is a P0 progress review, not a decision** (gate approved
2026-12-15, `PORTAO.md`): what measurement defects are fixed, what
remains. No real-money decision is taken on day 10, whatever the
10-day return is — 10 days cannot distinguish skill from luck.

## Phase 3 — Real robot (only after the gate: P0 → P1 → P2)

**Goal:** trade with real money, starting small.
Details in `PORTAO.md`, `PLANO_FUTURO.md` (section 4) and
`PLANO_SEGURANCA.md`.

Phase 3 starts only after **all three gates pass in sequence** and
the owner records a new express decision: P0 (reliable, reproducible
measurement; funding resolved or shorts suspended), P1 (≥ 30 live
days and ≥ 30 closed trades, positive net return beating buy-and-hold
and DCA live and in backtests over at least two regimes, drawdown
< 20%, Sharpe > 0.5), and P2 (≥ 14 days of mandatory testnet with no
unexplained execution failure and a tested kill switch). Only then:
exchange account + identity verification by the owner, trade-only
key, withdrawals off, swapping paper execution for real orders
keeping the same rules, cloud server, hard daily loss limits, kill
switch, starting with a small amount the owner accepts losing in
full. Passing the gates alone authorises nothing.

**Criterion to increase the amount:** keep winning in real trading,
with the same behavior as the simulation. If it loses 3 days in a
row, back to the testnet and the thesis is redone.

## If the simulator fails — keep testing

If any gate fails, there is NO real launch and no shortcut around
the failed gate. The work goes back to the simulator and keeps
testing: fix the measurement (P0), redo the thesis under the
pre-registered swap rule (≥ 30 closed trades, ≥ 14 comparison days,
candidate ahead by > 2 p.p. with the current thesis negative,
candidate backtest positive in ≥ 2 periods, new immutable version —
never an in-place mutation), and only leave this cycle when P1's
evidence bar is met. Testnet (P2) is mandatory even then.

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
5. The gate (`PORTAO.md`) is pre-registered: thresholds change only in
   a new dated version, never retroactively. Theses are frozen and
   versioned; new shorts stay suspended while funding is unverified;
   testnet is mandatory before any real money, whatever the paper
   result was.
