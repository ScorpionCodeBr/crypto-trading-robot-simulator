# Agent self-assessment — a report to itself

Updated at: 2026-12-23T03:31:00.443515+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 434 cycle(s) with decisions in the history; 433 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 5865 (buys: 13, sells: 10, shorts: 5, idle: 5837)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 7268 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,814.11
- Return: -1.86% | Gain/loss: US$ -185.89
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
- Negative return so far: -1.86%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 138,664.64 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 138,601.78 | fees paid US$ 67.09 + estimated closing US$ 62.86
- Born 2026-12-18T17:57:23.057361+00:00 | age 4.4 day(s) | last cycle 2026-12-23T03:30:48.807914+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,814.93 (-1.85%) | vs buy-and-hold -0.63 pp | vs DCA -1.73 pp | fees US$ 5.89 + closing US$ 3.15 | cycles 103, trades 15, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/30 dias, 4/30 fechados)"
- reversao: net US$ 9,968.33 (-0.32%) | vs buy-and-hold +0.90 pp | vs DCA -0.20 pp | fees US$ 0.40 + closing US$ 0.45 | cycles 103, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,661.47 (-3.39%) | vs buy-and-hold -2.17 pp | vs DCA -3.27 pp | fees US$ 11.79 + closing US$ 6.30 | cycles 103, trades 15, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold +1.22 pp | vs DCA +0.12 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 103, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 9,877.83 (-1.22%) | vs buy-and-hold +0.00 pp | vs DCA -1.10 pp | fees US$ 6.00 + closing US$ 7.44 | cycles 103, trades 10, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 9,993.30 (-0.07%) | vs buy-and-hold +1.15 pp | vs DCA +0.05 pp | fees US$ 3.98 + closing US$ 1.66 | cycles 103, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 9,968.53 (-0.31%) | vs buy-and-hold +0.91 pp | vs DCA -0.19 pp | fees US$ 2.40 + closing US$ 3.03 | cycles 103, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,065.67 (+0.66%) | vs buy-and-hold +1.88 pp | vs DCA +0.78 pp | fees US$ 2.43 + closing US$ 2.50 | cycles 103, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 9,898.13 (-1.02%) | vs buy-and-hold +0.20 pp | vs DCA -0.90 pp | fees US$ 7.51 + closing US$ 9.20 | cycles 103, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 9,817.43 (-1.83%) | vs buy-and-hold -0.61 pp | vs DCA -1.71 pp | fees US$ 7.40 + closing US$ 9.14 | cycles 103, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/60 dias, 1/3 eventos)"
- dca_queda: net US$ 10,026.18 (+0.26%) | vs buy-and-hold +1.48 pp | vs DCA +0.38 pp | fees US$ 1.60 + closing US$ 1.71 | cycles 103, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,644.19 (-3.56%) | vs buy-and-hold -2.34 pp | vs DCA -3.44 pp | fees US$ 8.89 + closing US$ 7.48 | cycles 103, trades 15, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.4/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 9,877.97 (-1.22%) | fees US$ 8.00 + closing US$ 9.82 | cycles 103, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,987.82 (-0.12%) | fees US$ 0.80 + closing US$ 0.98 | cycles 103, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
