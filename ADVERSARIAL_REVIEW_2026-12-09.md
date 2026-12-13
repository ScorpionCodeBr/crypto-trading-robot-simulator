# Adversarial Review — Crypto Paper-Trading Simulator (2026-12-09)

**Scope:** `~/workspace/simulador-que-vira-robo-trader-de-cripto/` — README.md,
ARCHITECTURE.md, STRATEGY.md, RELATORIO_TESE.md, ROADMAP.md, PLANO_FUTURO.md,
PLANO_SEGURANCA.md, `src/simulador/*.py`, `tests/`, `.github/workflows/`.
Test suite run during this review: **92 passed in 0.59s** (`.venv` Python 3.12).
No real trades, no real money, nothing pushed to GitHub. Local copy has no
`state/` and no `.git`, so live-cycle claims (cycle numbers, wallet values)
could **not** be verified from this copy and are taken from RELATORIO_TESE.md
as stated.

## Verdict

The project is unusually honest about its own failures — and that honesty is
what makes the review possible, because the damning numbers are already in
its own files. The verdict is still harsh: **the thesis is not credible yet,
and the single most dangerous thing in the repo is the day-10 go/no-go
checkpoint that could authorize real money on the strength of ~10 days of
paper trading.** The in-repo backtest does not test the live strategy at all;
the headline numbers (+3.92%, the 120-day comparison) come from an engine
that is not in the repo and cannot be reproduced from it; the live short
positions carry an unknown funding term that has never once been measured;
and the sleeve "experiments" are not experiments — theses are mutated in
place, swapped on three days of noise, and the 09/12 swap replaced the
backtest winner with three backtest losers. The code itself is clean and
well tested, which makes this worse, not better: 92 passing tests certify
that the machinery works, while the machinery measures the wrong thing.
Fix the engine, the data, the funding, and the governance — in that order —
before anyone talks about a real robot.

---

## Critical findings

### C1. The backtest in the repo does not test the strategy that trades live

**Files:** `src/simulador/backtest.py`, `src/simulador/agente.py`,
`RELATORIO_TESE.md` ("Thesis comparison", "The three new theses").

`backtest.py::_executar` is long-only, re-evaluates every 7 days, buys at
`score >= config.score_minimo` (60), never sells on score, never shorts,
never takes profit. The live agent (`agente.py::rodar_ciclo`) is hourly,
opens shorts, takes profit, sells on score, and applies cooldowns. These
are different strategies. Yet RELATORIO_TESE.md reports a "current thesis
(controle) +3.92% over 90 days, 14 trades" and a 120-day comparison table
(old controle +4.92%, new theses −0.67%/−1.41%/−1.74%) — and states the
120-day harness is "kept in the goal's hidden files, NOT in the repo".
The −48.35% backtest is admitted to use "another engine (long only, score
≥60, weekly)" — which *is* `backtest.py` — but the +3.92% engine is
nowhere in the repo either. **No headline number in the thesis report is
reproducible from the repository.** A backtest that cannot be re-run is not
evidence; it is a story.

### C2. The in-repo backtest silently breaches its own position limits

**File:** `src/simulador/backtest.py::_executar` + `src/simulador/portfolio.py::Carteira.comprar`.

`_executar` calls `comprar()` every 7 days whenever the score is ≥ 60,
whether or not a position is already open. `comprar()` adds to the
position without updating `preco_medio` (it stays at the first buy price)
and sizes each buy at 16% of *initial* capital. Reproduced locally
(synthetic data, seed 7, 90 days): bitcoin bought twice, ethereum twice,
cardano three times; cash ends at **US$ 0.00** — the backtest invested
100% of the capital, violating both the 16%-per-coin cap and the 20% USDC
reserve it claims to enforce. The stop level is then computed against a
stale entry price, and the win rate is computed against the *last* buy
price. Every backtest number that comes out of this engine — including the
−48.35% — is contaminated by position sizes the live agent never takes.

### C3. The CoinGecko fallback scores hourly data as if it were daily closes

**File:** `src/simulador/data.py::buscar_precos_coingecko`,
`src/simulador/main.py::_carregar_series`, `src/simulador/scoring.py`.

`buscar_precos_coingecko` requests `market_chart?days=90` and returns every
point as a "daily close". Verified live during this review: that endpoint
returns **2,161 hourly points** for a 90-day range (1-hour gaps). `pontuar`
then treats them as daily closes, so for a fallback coin the "7-day
momentum" is 7 *hours*, the "30-day average" is 30 *hours*, and the
volatility is hourly volatility. Worse, `_carregar_series` mixes sources
within one cycle: coins Binance returned are scored on daily closes while
missing coins are scored on hourly points — the sleeves then compare
scores computed on different timeframes. Any cycle in which Binance failed
for even one coin has corrupted scores, and nothing in the history flags
which source a coin's score came from.

### C4. Funding on shorts has never been measured — and it is not small

**Files:** `src/simulador/data.py::buscar_funding_rates`,
`src/simulador/agente.py::aplicar_funding`, `RELATORIO_TESE.md`.

The futures endpoint is region-blocked. Verified live during this review:
`fapi.binance.com/fapi/v1/premiumIndex?symbol=BTCUSDT` returns
`"Service unavailable from a restricted location"`. The live agent has
held shorts open since 06/12 with funding recorded as "não apurado" and
**zero charged**. Funding is typically 0.01–0.10% per 8h on notional; at
0.05%/8h that is ~4.5% per month on the short notional — against live
sleeve returns of −2.24% to +1.90%. The error term is the same order of
magnitude as the entire result. The direction cuts both ways: in a rally
funding is usually positive, so shorts *receive* — live short losses are
currently overstated; in a falling market shorts pay, and the backtest
gains would be overstated. The 120-day backtest also excludes funding.
**Every short P&L number in the project is missing an unknown term, and
the project keeps trading shorts anyway.** The honest move is to stop
opening shorts until a reachable funding source exists, or to label all
short returns as provisional. Neither has happened.

### C5. The sleeve "experiments" are not experiments

**Files:** `src/simulador/agente.py::VARIANTES`, `RELATORIO_TESE.md`
("Thesis swap — 07/12", "Thesis swap — the three losing theses replaced").

- **07/12 swap:** decided on a 3-hour window on a US$ 25.51 difference
  (controle −1.23% vs take_profit +0.00%). That is noise, and the report
  says so — then swaps anyway.
- **09/12 swap:** replaced the three losing theses with candidates that
  *lost* in the 120-day backtest (−0.67%, −1.41%, −1.74%) while the old
  controle *won* it (+4.92%, Sharpe 1.09, win rate 60%). The swap is
  literally anti-evidence: the backtest winner was discarded because of
  3 days of live losses in a rally. The report admits this. Correction
  to the record, added 2026-12-09: the swap was not a whim — it followed
  an explicit owner rule ("a thesis the analysis shows losing must be
  discarded and replaced; only promote theses with evidence of gain"),
  applied as a bet on the rally regime. That makes the finding worse,
  not better: the *rule itself* is the defect. Three days of live P&L
  (−2.24% / −0.99% / −1.50%) is not "analysis shows losing" — it is
  noise — and under the owner's own rule the thesis with "evidence of
  gain" was the old controle (+4.92% backtest), which is the one that
  was discarded. The rule, as stated, has no minimum sample, no
  significance test, and no regime clause, so it mandates exactly the
  noise-chasing it was meant to prevent.
- **Label contamination:** `VARIANTES["controle"]` was mutated in place on
  07/12 (controle *became* take_profit), and again on 09/12 three
  theses were redefined while keeping their names, wallets, and open
  positions. A sleeve name no longer denotes a fixed thesis; its time
  series mixes two different strategies, and open positions from the old
  rules are managed under new ones.
- **Selection bias:** picking the best of 5 sleeves after days of data
  and promoting it is multiple-comparison snooping with no correction.
  The "winner" is expected to regress to the mean — which is exactly
  what happened to take_profit after its promotion.

There is no pre-registered swap criterion, no minimum sample size, no
statistical test. The sleeves generate motion, not knowledge.

### C6. The day-10 go/no-go checkpoint is statistically vacuous — and dangerous

**Files:** `ROADMAP.md` (Phase 1/2, go/no-go), `PLANO_FUTURO.md` §4.

The gate is: 10 days of paper trading, "positive return, better than
buy-and-hold and DCA". In 10 days the agent makes at most a few dozen
trades — far too few to distinguish skill from luck at any reasonable
confidence level. Worse, the benchmark is regime-trivial: in the crash
window in the report, buy-and-hold lost −40.63%, so *staying in cash*
beats it; in a rally, buy-and-hold beats most trend strategies. Beating
buy-and-hold over 10 days proves almost nothing in either regime. And
the DCA comparison does not exist anywhere in the code (see M7) — the
gate cannot even be evaluated as written. ROADMAP.md itself warns that
launching on day 11 after a losing 10 days "is expected to lose real
money", but the gate as specified can pass on a lucky 10 days just as
easily. **No amount of real money should be gated on this checkpoint.**
A real gate needs minimum trade counts, out-of-sample tests across
regimes, and a mandatory testnet phase that does not depend on the
10-day number at all.

---

## Major findings

### M1. The score double- (triple-) counts the same signal

**Files:** `src/simulador/scoring.py::pontuar`, `src/simulador/agente.py::ganho_esperado_pct`.

Trend (25 pts: price vs 30-day mean) and momentum (25 pts: 7-day change)
are two measurements of the same rising-price fact — 50 of 100 points
ride one underlying variable. Then the buy gate re-uses 7-day momentum a
third time as "expected gain" (`ganho_esperado_pct` = past 7-day return,
required ≥ 2%). The core predictive claim — H2, "7-day momentum predicts
short-term gain" — has never been tested as a prediction: the 90-day
walk-forward (train −3.53% / test +7.08%) rests on ~14 trades total.
Momentum is also asymmetric in the code: it is capped at ±20% on the upside
but the score's trend term saturates at +10% above the mean, so a coin
10% above its average already scores full trend points — the score
saturates early and cannot distinguish a healthy trend from a blow-off top.

### M2. The volume and liquidity components of the score never run

**Files:** `src/simulador/agente.py::rodar_ciclo`, `src/simulador/backtest.py`,
`src/simulador/scoring.py`, `STRATEGY.md`.

`pontuar()` is called with no `volume_24h` and no `liquidez_usd` in both
the live cycle and the backtest. The volume component is therefore always
the neutral 7.5, the liquidity adjustment always 0, and the effective
score ceiling is 92.5, not 100. STRATEGY.md documents weights that do not
execute. The same applies to the DEX/antigolpe modules: they are never
invoked by the live cycle — the agent only trades the 6 configured coins.
The anti-scam story is true of a CLI toy, not of the trading system.

### M3. Fee accounting is inconsistent: reported fees ≠ fees actually deducted

**Files:** `src/simulador/agente.py::rodar_ciclo`, `src/simulador/portfolio.py`,
`src/simulador/main.py::_rodar_uma_tese`.

- Score-sell and take-profit-long record `taxas_usd = custo`, where
  `custo` is computed on the *nominal* US$ 1,600 trade — but the cash
  deducts the fee on the *actual* position value. After a position grows
  (see C2) the two diverge.
- `Carteira.fechar_short` returns a "profit/loss" that *excludes* fees,
  and that gross number is what lands in `historico.csv` as the trade's
  result; the closing fee is recorded separately.
- `taxas_acumuladas` in `evolucao.csv` is the sum of the `taxas_usd`
  column — i.e. a sum of nominal fees, not of what the cash actually
  paid. Cash and fees are two different books that are never reconciled.
  Any claim of the form "fees were US$ X" is therefore approximate, and
  the approximation grows with position size.

### M4. Position sizing uses initial capital, not current value

**Files:** `src/simulador/config.py`, `src/simulador/portfolio.py::abrir_short`,
`src/simulador/agente.py::rodar_ciclo`.

Every long is US$ 1,600 (16% of the *initial* US$ 10,000) and every short
US$ 800, regardless of what the portfolio is worth now. After a 20%
drawdown, a "16%" buy is 20% of current value; after a 50% drawdown it
is 32%. Risk *grows* as the portfolio falls — the opposite of any sane
sizing rule (fixed-fraction / Kelly-style sizing would shrink it). The
20% USDC reserve check in `rodar_ciclo` is also computed against
`valor_total_atual`, so it partially compensates, but the sizing itself
is fixed in nominal dollars.

### M5. Stops are evaluated on daily closes only

**File:** `src/simulador/portfolio.py::Carteira.verificar_stop`.

Stops fire on the daily close price. An intraday breach of −15% that
recovers by the close is missed entirely; a close below the stop exits
at the close, not at the stop price, with no gap or slippage modelled
on the exit. In a crash — the regime this strategy lives in — the
difference between the stop price and the executable price is exactly
where the money is lost. The reported stop losses are therefore a
best-case version of stop losses.

### M6. Daily price, hourly decisions — and the data semantics differ between live and backtest

**Files:** `src/simulador/data.py::buscar_precos_binance`,
`RELATORIO_TESE.md` (H6).

The live cycle fetches 40 daily klines; the last kline is the *forming*
day candle, whose close is the live price (verified: BTC forming candle
open 47,328 / close 50,685 at fetch time). So the live series mixes 39
closed candles with 1 partial-day price, and the 7-day momentum compares
a partial-day price with a 7-day-old close. The backtest uses only closed
candles. Live and backtest therefore score different objects, and H6
("daily price is enough to decide every 1 hour") is not merely in doubt —
the live agent is not even using daily prices. Separately, when Binance
fails for a coin, `valor_total` falls back to `preco_medio`
(`portfolio.py::valor_total`), valuing positions at their entry price —
which hides losses exactly when the data is worst.

### M7. The DCA comparison required by the roadmap does not exist

**Files:** `ROADMAP.md`, `RELATORIO_TESE.md`, `src/`.

"Better than buy-and-hold and DCA" is the criterion for Phase 1, Phase 2,
and the day-10 checkpoint. Buy-and-hold appears in the thesis tables;
DCA appears nowhere in code — no implementation, no number, no test.
A gate whose inputs do not exist cannot be passed or failed; it can only
be asserted.

### M8. "Fees match the real robot exactly" is false in detail

**Files:** `src/simulador/config.py`, `README.md`, `STRATEGY.md`.

The model assumes VIP0 taker on every trade (spot 0.1%, futures 0.05%),
a flat 0.05% slippage, and zero everything else. It ignores: the BNB
fee discount (0.075% spot), the maker alternative (0.02% futures maker
vs 0.05% taker — a real robot would not always take), funding (C4),
transfer/withdrawal costs to move USDC, partial fills, rejected orders,
and exchange downtime. At US$ 1,600 per trade on BTC/ETH/SOL the
slippage assumption is defensible; as an absolute claim — "exactly" —
it is false, and it is the claim the whole "simulator predicts the robot"
argument rests on.

### M9. No risk governor exists in code

**Files:** `src/simulador/agente.py`, `src/simulador/portfolio.py`,
`PLANO_FUTURO.md` §3.

PLANO_FUTURO.md says: pause new buys if drawdown > 10% in a day, with
alerts at >15% in 3 days and capital below 85% for 5+ days. None of this
is implemented — it is a monitoring instruction, not code. The only risk
controls are per-position stops. Five longs can each lose 15% and four
shorts 10% in the same move with nothing stopping the next buy. A
simulator whose purpose is to decide whether real money is safe must
itself contain the safety rules it claims to test.

### M10. State persistence is fragile

**Files:** `src/simulador/main.py::_rodar_uma_tese`, `.github/workflows/agendado.yml`.

- No atomicity: decisions are appended to `historico.csv`, then
  `estado.json` is saved. A crash between the two leaves history and
  state inconsistent; the next cycle replays decisions from the saved
  state.
- `trades_total` is recomputed by *counting rows* in `historico.csv` —
  a duplicated row (e.g. a retried run) inflates the count permanently.
- The post-stop cooldown is measured in *cycle numbers*, not wall time:
  failed or skipped cycles stretch a "3-hour" cooldown across days.
- The workflow's self-dispatch step `sleep 3600` holds a runner idle for
  an hour and then triggers the next run — a cancelled or timed-out run
  breaks the chain, and `concurrency: cancel-in-progress: false` queues
  rather than dedupes overlapping runs.

### M11. Threshold drift: three different buy thresholds in three places

**Files:** `README.md` ("only trades if the score is >= 75"),
`src/simulador/agente.py` (`SCORE_COMPRA = 75.0` — now dead code;
`VARIANTES["controle"]["score_compra"] = 60.0`),
`src/simulador/config.py` (`score_minimo = 60.0`), `STRATEGY.md`
("score >= 60"). The live buy threshold is 60 for controle/take_profit
and 75 for entrada_antecipada/so_long, but the README — the first thing
a visitor reads — still says 75. There is no single source of truth for
the most important parameter in the system.

### M12. The demo is rigged to look good

**Files:** `src/simulador/data.py::gerar_dados_sinteticos`, `README.md`
("Example output").

The synthetic generator draws drift uniform in [−0.002, +0.004] — mean
+0.1%/day, i.e. a rising market by construction — and the README's
example output shows +38.84% return, Sharpe 7.71, Sortino 17.61. There
is a warning that synthetic data proves nothing, but the numbers are
still the showcase. A demo whose data is biased upward and whose
walk-forward "detects no overfitting" on that data teaches the wrong
lesson to every new contributor.

---

## Minor findings

- **M13. Sortino is nonstandard.** `metricas.py::sortino` divides the sum
  of squared negative returns by the count of *all* returns, not of
  negative returns — understating downside deviation and inflating
  Sortino.
- **M14. Win rate excludes shorts.** `backtest.py::_retornos_de_vendas`
  only matches "compra" → "venda"; short closes never enter the win
  rate, and fees are ignored in the per-trade return.
- **M15. Silent skips.** In `rodar_ciclo`, the `max_moedas` cap and the
  `valor <= custo` branch `continue` with no decision row — gaps in the
  history with no explanation.
- **M16. Funding pro-rata is an approximation.** `aplicar_funding`
  applies `lastFundingRate` hourly as if constant; real funding settles
  every 8h at the rate then in force.
- **M17. The 3-cycle cooldown is arbitrary and untested.** No
  sensitivity analysis (0 vs 3 vs 6 cycles) exists anywhere.
- **M18. PLANO_FUTURO.md §1 arithmetic.** "25 coins × 4% = 100%" with
  a 20% reserve is contradictory (80% max invested = 20 coins), and
  the "0.8% + US$ 2" cost figure carries over DEX gas that no longer
  exists on Binance.
- **M19. `SCORE_VENDA` and the `inverter` semantics are confusing.**
  For `reversao`, `score_venda = 65` means "sell when score ≥ 65" —
  the same field means opposite things per variant, and the take-profit
  check runs before the sell check, so a take-profit close can pre-empt
  a score-sell in the same cycle with different accounting.

---

## False or overstated claims (as written)

| Claim | Where | Status |
|---|---|---|
| "Fees match the future real robot exactly" | README, config.py, agente.py | False in detail (M8, C4) |
| "Trades only at score >= 75" | README ("How to follow it") | Stale (M11) — live controle buys at 60 |
| "+3.92% over 90 days" as the current thesis result | README, RELATORIO_TESE.md | Unreproducible from the repo (C1) |
| "Walk-forward shows no overfitting" | README example, RELATORIO_TESE.md | ~14 trades; the test window is noise (M1, C6) |
| "Funding is modeled from the real Binance rate each cycle" | README §6 | Misleading — the rate is fetched but never once obtained; charged amount is always zero (C4) |
| "The 120-day backtest uses the real agent engine" | RELATORIO_TESE.md | Harness not in the repo; unverifiable (C1) |
| "Beating buy-and-hold and DCA" as the gate | ROADMAP.md | DCA does not exist (M7) |
| "The cash rotates, it doesn't sit idle" (H5) | RELATORIO_TESE.md | Untested as a hypothesis; with scores mostly < 75 in the live window, the cash mostly *did* sit idle — which is fine, but H5 is not confirmed |
| "Automatic comparison with buy-and-hold and DCA" | ROADMAP.md Phase 1 | Checkbox unchecked; no code (M7) |

## Attacks that succeed

- **Data attack:** force any cycle onto the CoinGecko fallback (Binance
  outage or a coin Binance lacks) and every score that cycle is computed
  on the wrong timeframe (C3). No alarm fires.
- **Funding attack:** hold a short open for weeks in a market where
  funding is persistently negative and the reported P&L will be
  overstated by the entire funding term, forever (C4).
- **Swap attack:** invoke the owner's standing swap rule after any 3-day
  losing streak and the system will replace its best backtested thesis
  with a worse one, with no guardrail — the rule itself orders the
  noise-chasing (C5).
- **Backtest attack:** run `backtest` on any rising market and the
  engine will lever up to 100% invested through repeated buys, reporting
  a return no live rule could achieve (C2).
- **Gate attack:** wait for a 10-day window in which a crash makes
  buy-and-hold look terrible, and the checkpoint passes on a strategy
  that merely held cash (C6).

## Attacks that fail (and why)

- **"The code doesn't run / the tests are fake":** fails. 92 tests pass,
  including regression tests for the stop-accounting bug and the
  cooldown; the demo runs end to end. The machinery works — it measures
  the wrong thing (see verdict).
- **"There is lookahead bias in the scorer":** fails as stated.
  `pontuar` uses only past closes, and the backtest scores partial
  series up to the current day — no index peeking. The real problem is
  data *semantics* (forming candle, C6/M6), not peeking.
- **"The project hides its losses":** fails. The −48.35% backtest, the
  losing sleeves, and the anti-evidence 09/12 swap are all recorded in
  the project's own files with dates. The failure is in what the project
  *does* with the information, not in hiding it.
- **"Real money is at risk":** fails. There is no exchange-write code
  anywhere; the paper boundary is genuinely enforced. The risk is
  *future* real money authorized on the basis of these numbers.
- **"The agent invents data when sources fail":** fails. When both
  price sources fail the cycle trades nothing, and funding is recorded
  as "not calculated" rather than invented. These two decisions are
  correct — which is why the funding failure (C4) is a measurement gap,
  not a fabrication.

## What must change before the thesis is credible

1. **One engine, reproducible.** Make `backtest.py` run `rodar_ciclo` /
   `VARIANTES` (the live engine); delete or clearly quarantine the old
   long-only weekly engine; publish the 120-day harness in the repo.
   Every number in RELATORIO_TESE.md must be reproducible with one
   command. Until then, delete or downgrade the +3.92% claim.
2. **Fix the backtest's position logic.** No re-buy of an open position
   (or proper averaging with `preco_medio` updated); caps enforced on
   *current* portfolio value, in both backtest and live sizing (M4).
3. **Fix the data layer.** Resample CoinGecko to daily closes (or drop
   the fallback and fail the coin); never mix sources within a cycle;
   record the price source per coin per cycle; use only closed candles
   in the backtest and say so in the live agent.
4. **Resolve funding or stop shorting.** Get a reachable funding source
   (a host/region that can reach the futures API, or a funding index
   from another public source) — or stop opening shorts and mark all
   historical short P&L as provisional with an unknown funding term.
5. **Freeze thesis definitions and govern swaps.** Version theses
   immutably; swaps only on pre-registered criteria with minimum
   samples (e.g. ≥ 30 closed trades and ≥ 14 days) and a statistical
   test; a swap creates a new thesis version, never a mutation in place.
6. **Replace the day-10 checkpoint.** Minimum trade counts, walk-forward
   across multiple regimes, out-of-sample tests, drawdown/Sharpe
   thresholds — and a mandatory testnet phase before real money that
   does not depend on any 10-day number.
7. **Implement the risk governor in code** (daily loss limit, portfolio
   drawdown breaker) and reconcile fee accounting to actual cash
   movements (M3, M9).
8. **Make the score honest.** Either pass volume/liquidity to the scorer
   or remove them from the documented score; one source of truth for
   thresholds (M2, M11); test H2 as a prediction (does momentum_7d
   actually predict the next N days' return?) instead of assuming it.
9. **Fix the demo.** Zero-drift synthetic data, and stop showcasing
   Sharpe 7.71 anywhere a visitor can mistake it for a result.

---

## Resumo em português

O projeto é honesto sobre os próprios fracassos — e é por isso que a
crítica é possível: os números condenatórios já estão nos arquivos dele.
Mesmo assim, o veredicto é duro. O backtest que existe no repositório
não testa a estratégia que opera ao vivo (só compra, semanal, sem short,
sem take-profit); os números principais (+3,92%, a comparação de 120
dias) vêm de um motor que não está no repo e não pode ser reproduzido.
O backtest recompra posições abertas e chega a investir 100% do caixa,
furando o limite de 16% por moeda e a reserva de 20%. O fallback do
CoinGecko devolve 2.161 pontos horários tratados como fechamentos diários
— o "momentum de 7 dias" vira 7 horas. O funding dos shorts nunca foi
medido nenhuma vez (a API é bloqueada por região) e é da mesma ordem de
grandeza dos resultados ao vivo. As trocas de tese foram decididas com
3 dias de ruído — a de 09/12 substituiu o vencedor do backtest (+4,92%)
por três perdedores. E o checkpoint do dia 10, que poderia autorizar
dinheiro real, é estatisticamente vazio: bater buy-and-hold numa queda de
40% é trivial, e a comparação com DCA nem existe no código. Os 92 testes
passam e o código funciona — o problema é que ele mede a coisa errada.
Antes de qualquer robô real: um só motor reproduzível, dados corrigidos,
funding resolvido ou shorts suspensos, teses congeladas com regra de troca
pré-registrada, e um portão de lançamento com amostra mínima e testnet
obrigatória.
