# Agent self-assessment — a report to itself

Updated at: 2026-12-29T23:07:27.868712+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 593 cycle(s) with decisions in the history; 592 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 9045 (buys: 14, sells: 15, shorts: 5, idle: 9011)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 10448 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,819.11
- Return: -1.81% | Gain/loss: US$ -180.89
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 52.25
- Cash in USDC: US$ 8,593.75 (no open short, so none of it is sale proceeds owed back)

## Wins

- 14 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 8,593.75 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 12 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.81%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 137,649.63 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 137,585.32 | fees paid US$ 113.70 + estimated closing US$ 64.31
- Born 2026-12-18T17:57:23.057361+00:00 | age 11.22 day(s) | last cycle 2026-12-29T23:07:20.768382+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,820.57 (-1.79%) | vs buy-and-hold +0.30 pp | vs DCA -1.17 pp | fees US$ 8.21 + closing US$ 1.33 | cycles 262, trades 21, closed 9, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/30 dias, 9/30 fechados)"
- reversao: net US$ 9,993.17 (-0.07%) | vs buy-and-hold +2.02 pp | vs DCA +0.55 pp | fees US$ 0.40 + closing US$ 0.48 | cycles 262, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,740.99 (-2.59%) | vs buy-and-hold -0.50 pp | vs DCA -1.97 pp | fees US$ 21.37 + closing US$ 2.61 | cycles 262, trades 27, closed 12, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/30 dias, 12/30 fechados)"
- rompimento_donchian: net US$ 9,851.63 (-1.48%) | vs buy-and-hold +0.61 pp | vs DCA -0.86 pp | fees US$ 5.56 + closing US$ 4.26 | cycles 262, trades 7, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/30 dias, 1/30 fechados)"
- cruzamento_medias: net US$ 9,682.42 (-3.18%) | vs buy-and-hold -1.09 pp | vs DCA -2.56 pp | fees US$ 9.49 + closing US$ 7.93 | cycles 262, trades 16, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/30 dias, 2/30 fechados)"
- rsi_reversao: net US$ 10,000.08 (0.00%) | vs buy-and-hold +2.09 pp | vs DCA +0.62 pp | fees US$ 3.98 + closing US$ 1.41 | cycles 262, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 9,717.26 (-2.83%) | vs buy-and-hold -0.74 pp | vs DCA -2.21 pp | fees US$ 9.47 + closing US$ 5.02 | cycles 262, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/60 dias, 2/30 fechados)"
- volatilidade_alvo: net US$ 10,107.24 (+1.07%) | vs buy-and-hold +3.16 pp | vs DCA +1.69 pp | fees US$ 2.92 + closing US$ 3.04 | cycles 262, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 9,802.77 (-1.97%) | vs buy-and-hold +0.12 pp | vs DCA -1.35 pp | fees US$ 7.70 + closing US$ 9.24 | cycles 262, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,573.31 (-4.27%) | vs buy-and-hold -2.18 pp | vs DCA -3.65 pp | fees US$ 22.25 + closing US$ 8.74 | cycles 262, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,057.55 (+0.58%) | vs buy-and-hold +2.67 pp | vs DCA +1.20 pp | fees US$ 1.60 + closing US$ 1.74 | cycles 262, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,509.33 (-4.91%) | vs buy-and-hold -2.82 pp | vs DCA -4.29 pp | fees US$ 11.15 + closing US$ 7.11 | cycles 262, trades 19, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.2/30 dias, 4/30 fechados)"
- buy_and_hold (ruler): net US$ 9,791.25 (-2.09%) | fees US$ 8.00 + closing US$ 9.52 | cycles 262, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,937.75 (-0.62%) | fees US$ 1.60 + closing US$ 1.88 | cycles 262, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
