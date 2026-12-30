# Agent self-assessment — a report to itself

Updated at: 2026-12-30T19:44:05.470585+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 613 cycle(s) with decisions in the history; 612 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 9445 (buys: 15, sells: 16, shorts: 5, idle: 9409)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 10848 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,843.18
- Return: -1.57% | Gain/loss: US$ -156.82
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 53.51
- Cash in USDC: US$ 8,632.76 (no open short, so none of it is sale proceeds owed back)

## Wins

- 15 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 4 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 8,632.76 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 12 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.57%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 137,750.45 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 137,691.28 | fees paid US$ 118.48 + estimated closing US$ 59.17
- Born 2026-12-18T17:57:23.057361+00:00 | age 12.07 day(s) | last cycle 2026-12-30T19:43:57.649420+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,840.25 (-1.60%) | vs buy-and-hold +0.67 pp | vs DCA -0.94 pp | fees US$ 8.21 + closing US$ 1.35 | cycles 282, trades 21, closed 9, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/30 dias, 9/30 fechados)"
- reversao: net US$ 10,023.50 (+0.24%) | vs buy-and-hold +2.51 pp | vs DCA +0.90 pp | fees US$ 0.40 + closing US$ 0.51 | cycles 282, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.79 (-2.63%) | vs buy-and-hold -0.36 pp | vs DCA -1.97 pp | fees US$ 23.74 + closing US$ 0.00 | cycles 282, trades 30, closed 15, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/30 dias, 15/30 fechados)"
- rompimento_donchian: net US$ 9,884.91 (-1.15%) | vs buy-and-hold +1.12 pp | vs DCA -0.49 pp | fees US$ 6.30 + closing US$ 3.51 | cycles 282, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/30 dias, 2/30 fechados)"
- cruzamento_medias: net US$ 9,669.28 (-3.31%) | vs buy-and-hold -1.04 pp | vs DCA -2.65 pp | fees US$ 9.49 + closing US$ 7.91 | cycles 282, trades 16, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/30 dias, 2/30 fechados)"
- rsi_reversao: net US$ 10,038.52 (+0.39%) | vs buy-and-hold +2.66 pp | vs DCA +1.05 pp | fees US$ 3.98 + closing US$ 1.44 | cycles 282, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 9,756.59 (-2.43%) | vs buy-and-hold -0.16 pp | vs DCA -1.77 pp | fees US$ 9.47 + closing US$ 5.06 | cycles 282, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/60 dias, 2/30 fechados)"
- volatilidade_alvo: net US$ 10,118.80 (+1.19%) | vs buy-and-hold +3.46 pp | vs DCA +1.85 pp | fees US$ 2.92 + closing US$ 3.05 | cycles 282, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 9,782.65 (-2.17%) | vs buy-and-hold +0.10 pp | vs DCA -1.51 pp | fees US$ 7.70 + closing US$ 9.22 | cycles 282, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,557.33 (-4.43%) | vs buy-and-hold -2.16 pp | vs DCA -3.77 pp | fees US$ 22.25 + closing US$ 8.73 | cycles 282, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,056.41 (+0.56%) | vs buy-and-hold +2.83 pp | vs DCA +1.22 pp | fees US$ 1.60 + closing US$ 1.74 | cycles 282, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,518.74 (-4.81%) | vs buy-and-hold -2.54 pp | vs DCA -4.15 pp | fees US$ 12.82 + closing US$ 5.27 | cycles 282, trades 22, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.1/30 dias, 7/30 fechados)"
- buy_and_hold (ruler): net US$ 9,773.29 (-2.27%) | fees US$ 8.00 + closing US$ 9.50 | cycles 282, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,934.22 (-0.66%) | fees US$ 1.60 + closing US$ 1.88 | cycles 282, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
