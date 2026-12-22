# Agent self-assessment — a report to itself

Updated at: 2026-12-22T21:21:12.939971+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 428 cycle(s) with decisions in the history; 427 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 5745 (buys: 12, sells: 9, shorts: 5, idle: 5719)
- Ledger rows, not decisions: 1400 (funding: 1281, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 7145 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,876.74
- Return: -1.23% | Gain/loss: US$ -123.26
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 47.37
- Cash in USDC: US$ 8,316.42 gross, of which US$ 817.28 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 7,499.14, before buyback fees

## Wins

- 12 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 7,499.14 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 6 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.23%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 139,760.72 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 139,715.11 | fees paid US$ 53.09 + estimated closing US$ 45.61
- Born 2026-12-18T17:57:23.057361+00:00 | age 4.14 day(s) | last cycle 2026-12-22T21:21:04.625516+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,876.39 (-1.24%) | vs buy-and-hold -1.57 pp | vs DCA -1.27 pp | fees US$ 5.49 + closing US$ 2.77 | cycles 97, trades 14, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/30 dias, 4/30 fechados)"
- reversao: net US$ 9,981.35 (-0.19%) | vs buy-and-hold -0.52 pp | vs DCA -0.22 pp | fees US$ 0.40 + closing US$ 0.47 | cycles 97, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,784.41 (-2.16%) | vs buy-and-hold -2.49 pp | vs DCA -2.19 pp | fees US$ 10.99 + closing US$ 5.54 | cycles 97, trades 14, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold -0.33 pp | vs DCA -0.03 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 97, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,038.38 (+0.38%) | vs buy-and-hold +0.05 pp | vs DCA +0.35 pp | fees US$ 1.80 + closing US$ 2.09 | cycles 97, trades 3, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,004.01 (+0.04%) | vs buy-and-hold -0.29 pp | vs DCA +0.01 pp | fees US$ 3.98 + closing US$ 1.41 | cycles 97, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 10,039.32 (+0.39%) | vs buy-and-hold +0.06 pp | vs DCA +0.36 pp | fees US$ 2.40 + closing US$ 3.10 | cycles 97, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,084.93 (+0.85%) | vs buy-and-hold +0.52 pp | vs DCA +0.82 pp | fees US$ 2.43 + closing US$ 2.52 | cycles 97, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,028.78 (+0.29%) | vs buy-and-hold -0.04 pp | vs DCA +0.26 pp | fees US$ 7.51 + closing US$ 9.07 | cycles 97, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold -0.33 pp | vs DCA -0.03 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 97, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,053.03 (+0.53%) | vs buy-and-hold +0.20 pp | vs DCA +0.50 pp | fees US$ 1.60 + closing US$ 1.74 | cycles 97, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,788.21 (-2.12%) | vs buy-and-hold -2.45 pp | vs DCA -2.15 pp | fees US$ 7.69 + closing US$ 6.23 | cycles 97, trades 13, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.1/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 10,032.98 (+0.33%) | fees US$ 8.00 + closing US$ 9.70 | cycles 97, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,003.32 (+0.03%) | fees US$ 0.80 + closing US$ 0.97 | cycles 97, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
