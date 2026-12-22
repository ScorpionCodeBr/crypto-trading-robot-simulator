# Agent self-assessment — a report to itself

Updated at: 2026-12-22T04:54:12.117239+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 412 cycle(s) with decisions in the history; 411 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 5425 (buys: 12, sells: 9, shorts: 5, idle: 5399)
- Ledger rows, not decisions: 1384 (funding: 1265, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 6809 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,847.56
- Return: -1.52% | Gain/loss: US$ -152.44
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 47.37
- Cash in USDC: US$ 8,316.35 gross, of which US$ 794.06 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 7,522.29, before buyback fees

## Wins

- 12 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 7,522.29 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 6 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.52%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 138,821.31 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 138,775.46 | fees paid US$ 51.60 + estimated closing US$ 45.85
- Born 2026-12-18T17:57:23.057361+00:00 | age 3.46 day(s) | last cycle 2026-12-22T04:54:04.066691+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,823.20 (-1.77%) | vs buy-and-hold -0.09 pp | vs DCA -1.60 pp | fees US$ 5.49 + closing US$ 2.72 | cycles 81, trades 14, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/30 dias, 4/30 fechados)"
- reversao: net US$ 9,968.50 (-0.32%) | vs buy-and-hold +1.36 pp | vs DCA -0.15 pp | fees US$ 0.40 + closing US$ 0.45 | cycles 81, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,678.04 (-3.22%) | vs buy-and-hold -1.54 pp | vs DCA -3.05 pp | fees US$ 10.99 + closing US$ 5.44 | cycles 81, trades 14, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold +1.68 pp | vs DCA +0.17 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 81, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 9,998.44 (-0.02%) | vs buy-and-hold +1.66 pp | vs DCA +0.15 pp | fees US$ 1.80 + closing US$ 2.05 | cycles 81, trades 3, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 9,968.45 (-0.32%) | vs buy-and-hold +1.36 pp | vs DCA -0.15 pp | fees US$ 3.03 + closing US$ 1.31 | cycles 81, trades 6, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/30 dias, 2/30 fechados)"
- momentum_top5: net US$ 9,972.15 (-0.28%) | vs buy-and-hold +1.40 pp | vs DCA -0.11 pp | fees US$ 2.40 + closing US$ 3.03 | cycles 81, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 9,990.68 (-0.09%) | vs buy-and-hold +1.59 pp | vs DCA +0.08 pp | fees US$ 2.43 + closing US$ 2.43 | cycles 81, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 9,846.48 (-1.54%) | vs buy-and-hold +0.14 pp | vs DCA -1.37 pp | fees US$ 7.51 + closing US$ 8.93 | cycles 81, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold +1.68 pp | vs DCA +0.17 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 81, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,001.04 (+0.01%) | vs buy-and-hold +1.69 pp | vs DCA +0.18 pp | fees US$ 1.60 + closing US$ 1.68 | cycles 81, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,713.26 (-2.87%) | vs buy-and-hold -1.19 pp | vs DCA -2.70 pp | fees US$ 7.15 + closing US$ 7.29 | cycles 81, trades 12, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.5/30 dias, 1/30 fechados)"
- buy_and_hold (ruler): net US$ 9,832.00 (-1.68%) | fees US$ 8.00 + closing US$ 9.56 | cycles 81, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,983.22 (-0.17%) | fees US$ 0.80 + closing US$ 0.96 | cycles 81, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
