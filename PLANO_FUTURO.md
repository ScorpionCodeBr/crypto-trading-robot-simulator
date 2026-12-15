# Future plan — for when (and if) the simulator proves it is worth it

> Nothing here is a promise. This is the plan the agent must follow IF
> the simulator demonstrates economic viability — that is, IF it beats
> buy-and-hold and DCA over the same period, with controlled risk.
> Until that happens, everything stays a simulation.

## 1. Adding 20 more cryptocurrencies — is it worth it?

Today there are 5 coins + USDC. Going to 25 coins is only worth it if:

- **Real diversification:** the 20 new ones cannot be copies of the
  5 we already have (same sector, same correlation). If they all fall
  together, 25 coins protect nothing.
- **Minimum liquidity:** only coins with high enough liquidity and
  daily volume to enter and exit without absurd slippage. The current
  anti-scam filter (liquidity >= US$ 10 thousand, volume >=
  US$ 1 thousand, pair >= 1 day old) is far too weak for 25 coins —
  it would have to rise to, for example, liquidity >= US$ 1 million
  and 24h volume >= US$ 100 thousand.
- **Data cost:** free CoinGecko limits requests. 25 coins every
  1 hour could blow the limit. Before expanding, measure how many
  calls per cycle and, if needed, space the cycles out or use another
  source.

### How to expand, in phases (not all at once)

1. **Phase 1 — 5 to 10:** add 5 large, liquid coins (e.g. the next
   ones in the top 20 by market cap). Run 30 days in simulation and
   compare with the original 5.
2. **Phase 2 — 10 to 25:** only if Phase 1 does not worsen
   risk-adjusted return (Sharpe). Add through a funnel: top 100 by
   market cap → liquidity/volume/age/anti-scam filter →
   score → top 20.
3. **Allocation rule:** with 25 coins, 16% per coin is too much.
   It would have to fall to something like 4% per coin (25 x 4% =
   100%), with a 20% reserve in USDC — that is, at most 20 coins
   holding a position at the same time. Less concentration, more
   trades, more fees: only worth it if the gain per trade keeps
   covering 0.8% + US$ 2.

### When NOT to expand

- If the backtest with 5 coins keeps losing (like the −48.35%
  in 90 days), expanding only multiplies the loss.
- If the correlation between coins is above 0.8 for most pairs,
  diversification is an illusion.

## 2. Security — for when it becomes real buy/sell software

Today there is no real money, private key, seed, or API key
anywhere. To become real, these rules are mandatory,
before the first trade with real money:

1. **Never store a private key, seed, or API key in the code,
   the repository, or the chat.** Only in a secrets vault, with
   audited access.
2. **API key with trade permission only, NEVER withdrawal.**
   Withdrawal only manual, with 2FA, to an address on the whitelist.
3. **Address and IP whitelist:** the exchange/DEX only accepts
   operations from the known IP and addresses.
4. **Hard limits:** maximum per trade, maximum per day, maximum
   loss per day — and an emergency button (kill switch)
   that stops everything and returns everything to USDC.
5. **Testnet first, mandatory (gate P2, `PORTAO.md`):** at least
   14 days operating on testnet, with fake money, before any real
   value — whatever the paper-trading result was. Then, start with a
   small amount the owner can afford to lose in full.
6. **Audit:** every decision recorded (which we already do in
   `state/historico.csv`), plus a log of who approved what.
7. **Separate money from code:** the robot never has direct access
   to the main wallet; it uses a sub-wallet only for trading,
   holding the amount the owner decided to risk.
8. **Updates and dependencies:** pin versions, review dependencies,
   never install a package without checking it.

## 3. Irreversible loss — how often to analyze

Irreversible loss here means: a loss from which the strategy,
as it stands, cannot recover without changing the thesis.

### Warning signs — accelerated pace (owner's decision, 2026-12-06)

The owner is an accelerationist: 30 days and 3 months are too long.
Analysis is in days, not months.

- Drawdown (fall from the peak) greater than 15% in 3 days.
- Total capital below 85% of the initial amount (US$ 8,500 out of
  US$ 10,000) for more than 5 days.
- 3 days in a row with negative return and trades closing at the stop.
- Win rate below 40% over more than 10 closed trades.

### Analysis cadence — accelerated pace

| When | What to analyze |
|---|---|
| **Every day (automatic)** | Drawdown and the day's return. If drawdown > 10% in 1 day, pause new buys and notify. |
| **Every 3 days** | Win rate, fees paid vs. gain, how many trades closed at the stop. Is the thesis still paying for itself? |
| **Every 5 days (deep analysis)** | Compare with buy-and-hold and DCA over the same period. Is the thesis still beating them? If not, why? |
| **Every 7 days** | Full thesis review in `RELATORIO_TESE.md`: hypotheses confirmed or refuted, with numbers. |

### Emergency — cash at zero before the scheduled days

If the USDC cash hits zero before the scheduled 3, 5, or 7 days, do NOT
wait for the scheduled date. Monitoring (every 6 hours) applies the
final thesis report immediately: reasons for the loss with numbers,
which hypothesis failed and why, and automatic improvement proposals
in priority order. The user is notified right away.

### If there is an irreversible loss — what to do

1. **Stop buying immediately.** Everything still in a volatile coin
   goes back to USDC (in the simulation) — preserve what is left.
2. **Write the diagnosis** in `RELATORIO_TESE.md` and in
   `state/autoavaliacao.md`: what failed, which hypothesis broke,
   with the numbers.
3. **Redo the trading thesis:** propose a new thesis (e.g.
   mean reversion instead of momentum, or staying 100% in USDC
   in a falling market), with new testable hypotheses.
4. **Test the new thesis on the past** (backtest + walk-forward)
   before trading again — and only return with the new thesis if
   it beats buy-and-hold in the test.
5. **Never erase the error:** the old thesis stays recorded as
   refuted, with date and reason.

## 4. Binance version — only when the simulator succeeds

Owner's decision (2026-12-06): the real robot will trade on Binance,
not on a DEX, at least at first. Reason: low fees, no gas per trade,
deep liquidity, native short in futures, stable API. DEX stays as a
future second front (e.g. perpetuals on Hyperliquid), not as a
replacement.

Condition to start: the pre-registered gate (`PORTAO.md`, approved
2026-12-15) passing in sequence — P0 reliable measurement, P1 thesis
evidence (≥ 30 live days and ≥ 30 closed trades, beating buy-and-hold
and DCA live and in at least two backtest regimes), P2 mandatory
testnet (≥ 14 days) — plus a new express decision by the owner.
Until that happens, nothing here leaves the paper, and day 10 decides
nothing: it is only a P0 progress review.

Roadmap, in order:

1. **Account and key:** Binance account + KYC; generate an API key
   only for trading (Spot & Margin / Futures), with withdrawals OFF
   and an IP whitelist for the server.
2. **Testnet first (gate P2):** at least 14 days operating on the
   exchange testnet, with fake money, proving that orders, stops and
   execution work with no unexplained failure and a tested kill
   switch. Shorts additionally require verified funding (gate P0.3);
   while funding is unverified, new shorts stay suspended.
3. **Adapt the code:** switch the price source (CoinGecko →
   Binance) and the execution (pretend → send real orders, with
   `ccxt` or `python-binance`). The buy, sell, short, and stop rules
   stay the same.
4. **Run 24/7 in the cloud:** server, not PC; hard daily and
   per-trade loss limits; kill switch that sells everything and
   returns to USDC.
5. **Start small:** only after the testnet, with a small amount the
   owner accepts losing; increase only if it keeps winning for months.

## Summary in one sentence

Expand only after proving 5 coins work; go real only with the key
outside the code, without withdrawal permission, and with a kill
switch; and review every month — if the loss is irreversible, stop,
diagnose, and redo the thesis before trading again.
