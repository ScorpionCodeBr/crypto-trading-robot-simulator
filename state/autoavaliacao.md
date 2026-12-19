# Agent self-assessment — a report to itself

Updated at: 2026-12-19T21:41:40.239721+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 359 cycle(s) with decisions in the history; 358 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 4365 (buys: 5, sells: 4, shorts: 5, idle: 4351)
- Ledger rows, not decisions: 1331 (funding: 1212, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 5696 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 10,045.53
- Return: 0.46% | Gain/loss: US$ 45.53
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 40.29
- Cash in USDC: US$ 9,194.09 gross, of which US$ 811.21 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 8,382.88, before buyback fees

## Wins

- 5 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 2 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- Return so far: 0.46%.
- USDC reserve preserved: US$ 8,382.88 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 2 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 141,189.68 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 141,148.01 | fees paid US$ 34.64 + estimated closing US$ 41.67
- Born 2026-12-18T17:57:23.057361+00:00 | age 1.16 day(s) | last cycle 2026-12-19T21:41:29.417809+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 10,041.79 (+0.42%) | vs buy-and-hold -2.46 pp | vs DCA +0.13 pp | fees US$ 1.60 + closing US$ 1.99 | cycles 28, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 0/30 fechados)"
- reversao: net US$ 10,013.56 (+0.14%) | vs buy-and-hold -2.74 pp | vs DCA -0.15 pp | fees US$ 0.40 + closing US$ 0.50 | cycles 28, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 10,083.53 (+0.84%) | vs buy-and-hold -2.04 pp | vs DCA +0.55 pp | fees US$ 3.20 + closing US$ 3.98 | cycles 28, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 0/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold -2.88 pp | vs DCA -0.29 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 28, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,041.17 (+0.41%) | vs buy-and-hold -2.47 pp | vs DCA +0.12 pp | fees US$ 0.60 + closing US$ 0.71 | cycles 28, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,069.61 (+0.70%) | vs buy-and-hold -2.18 pp | vs DCA +0.41 pp | fees US$ 2.50 + closing US$ 2.00 | cycles 28, trades 5, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 1/30 fechados)"
- momentum_top5: net US$ 10,111.85 (+1.12%) | vs buy-and-hold -1.76 pp | vs DCA +0.83 pp | fees US$ 2.40 + closing US$ 3.17 | cycles 28, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,073.72 (+0.74%) | vs buy-and-hold -2.14 pp | vs DCA +0.45 pp | fees US$ 2.43 + closing US$ 2.51 | cycles 28, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,254.80 (+2.55%) | vs buy-and-hold -0.33 pp | vs DCA +2.26 pp | fees US$ 7.51 + closing US$ 9.32 | cycles 28, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold -2.88 pp | vs DCA -0.29 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 28, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,057.04 (+0.57%) | vs buy-and-hold -2.31 pp | vs DCA +0.28 pp | fees US$ 1.60 + closing US$ 1.74 | cycles 28, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 10,084.16 (+0.84%) | vs buy-and-hold -2.04 pp | vs DCA +0.55 pp | fees US$ 3.60 + closing US$ 4.75 | cycles 28, trades 6, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 0/30 fechados)"
- buy_and_hold (ruler): net US$ 10,287.96 (+2.88%) | fees US$ 8.00 + closing US$ 10.00 | cycles 28, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,028.82 (+0.29%) | fees US$ 0.80 + closing US$ 1.00 | cycles 28, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
