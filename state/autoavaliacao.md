# Agent self-assessment — a report to itself

Updated at: 2026-12-24T05:13:10.890589+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 459 cycle(s) with decisions in the history; 458 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 6365 (buys: 13, sells: 10, shorts: 5, idle: 6337)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 7768 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,859.25
- Return: -1.41% | Gain/loss: US$ -140.75
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 48.79
- Cash in USDC: US$ 7,096.74 (no open short, so none of it is sale proceeds owed back)

## Wins

- 13 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 7,096.74 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 7 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.41%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 139,412.24 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 139,357.26 | fees paid US$ 75.94 + estimated closing US$ 54.98
- Born 2026-12-18T17:57:23.057361+00:00 | age 5.47 day(s) | last cycle 2026-12-24T05:13:00.728916+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,860.37 (-1.40%) | vs buy-and-hold -1.28 pp | vs DCA -1.39 pp | fees US$ 5.89 + closing US$ 3.20 | cycles 128, trades 15, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/30 dias, 4/30 fechados)"
- reversao: net US$ 9,976.04 (-0.24%) | vs buy-and-hold -0.12 pp | vs DCA -0.23 pp | fees US$ 0.40 + closing US$ 0.46 | cycles 128, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,752.36 (-2.48%) | vs buy-and-hold -2.36 pp | vs DCA -2.47 pp | fees US$ 11.79 + closing US$ 6.39 | cycles 128, trades 15, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,000.13 (0.00%) | vs buy-and-hold +0.12 pp | vs DCA +0.01 pp | fees US$ 0.80 + closing US$ 0.94 | cycles 128, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 9,979.64 (-0.20%) | vs buy-and-hold -0.08 pp | vs DCA -0.19 pp | fees US$ 6.60 + closing US$ 8.12 | cycles 128, trades 11, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 9,991.95 (-0.08%) | vs buy-and-hold +0.04 pp | vs DCA -0.07 pp | fees US$ 3.98 + closing US$ 1.40 | cycles 128, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 10,003.44 (+0.03%) | vs buy-and-hold +0.15 pp | vs DCA +0.04 pp | fees US$ 2.40 + closing US$ 3.07 | cycles 128, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,076.50 (+0.77%) | vs buy-and-hold +0.89 pp | vs DCA +0.78 pp | fees US$ 2.43 + closing US$ 2.51 | cycles 128, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 9,997.95 (-0.02%) | vs buy-and-hold +0.10 pp | vs DCA -0.01 pp | fees US$ 7.51 + closing US$ 9.04 | cycles 128, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 9,944.70 (-0.55%) | vs buy-and-hold -0.43 pp | vs DCA -0.54 pp | fees US$ 14.85 + closing US$ 0.00 | cycles 128, trades 40, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/60 dias, 2/3 eventos)"
- dca_queda: net US$ 10,042.97 (+0.43%) | vs buy-and-hold +0.55 pp | vs DCA +0.44 pp | fees US$ 1.60 + closing US$ 1.73 | cycles 128, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,744.08 (-2.56%) | vs buy-and-hold -2.44 pp | vs DCA -2.55 pp | fees US$ 8.89 + closing US$ 7.49 | cycles 128, trades 15, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.5/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 9,988.28 (-0.12%) | fees US$ 8.00 + closing US$ 9.66 | cycles 128, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,998.85 (-0.01%) | fees US$ 0.80 + closing US$ 0.97 | cycles 128, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
