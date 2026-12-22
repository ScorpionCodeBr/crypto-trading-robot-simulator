# Agent self-assessment — a report to itself

Updated at: 2026-12-22T22:22:42.696464+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 429 cycle(s) with decisions in the history; 428 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 5765 (buys: 12, sells: 9, shorts: 5, idle: 5739)
- Ledger rows, not decisions: 1401 (funding: 1282, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 7166 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,908.13
- Return: -0.92% | Gain/loss: US$ -91.87
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 47.37
- Cash in USDC: US$ 8,316.43 gross, of which US$ 836.93 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 7,479.50, before buyback fees

## Wins

- 12 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 7,479.50 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 6 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -0.92%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 140,672.45 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 140,625.21 | fees paid US$ 53.09 + estimated closing US$ 47.24
- Born 2026-12-18T17:57:23.057361+00:00 | age 4.18 day(s) | last cycle 2026-12-22T22:22:32.765783+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,927.23 (-0.73%) | vs buy-and-hold -3.17 pp | vs DCA -0.97 pp | fees US$ 5.49 + closing US$ 2.82 | cycles 98, trades 14, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/30 dias, 4/30 fechados)"
- reversao: net US$ 9,993.17 (-0.07%) | vs buy-and-hold -2.51 pp | vs DCA -0.31 pp | fees US$ 0.40 + closing US$ 0.48 | cycles 98, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,886.09 (-1.14%) | vs buy-and-hold -3.58 pp | vs DCA -1.38 pp | fees US$ 10.99 + closing US$ 5.65 | cycles 98, trades 14, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold -2.44 pp | vs DCA -0.24 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 98, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,058.01 (+0.58%) | vs buy-and-hold -1.86 pp | vs DCA +0.34 pp | fees US$ 1.80 + closing US$ 2.11 | cycles 98, trades 3, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,030.57 (+0.31%) | vs buy-and-hold -2.13 pp | vs DCA +0.07 pp | fees US$ 3.98 + closing US$ 1.70 | cycles 98, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 10,065.22 (+0.65%) | vs buy-and-hold -1.79 pp | vs DCA +0.41 pp | fees US$ 2.40 + closing US$ 3.13 | cycles 98, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,164.70 (+1.65%) | vs buy-and-hold -0.79 pp | vs DCA +1.41 pp | fees US$ 2.43 + closing US$ 2.60 | cycles 98, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,217.57 (+2.18%) | vs buy-and-hold -0.26 pp | vs DCA +1.94 pp | fees US$ 7.51 + closing US$ 9.47 | cycles 98, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold -2.44 pp | vs DCA -0.24 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 98, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,099.79 (+1.00%) | vs buy-and-hold -1.44 pp | vs DCA +0.76 pp | fees US$ 1.60 + closing US$ 1.78 | cycles 98, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,914.94 (-0.85%) | vs buy-and-hold -3.29 pp | vs DCA -1.09 pp | fees US$ 7.69 + closing US$ 6.36 | cycles 98, trades 13, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (4.2/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 10,243.54 (+2.44%) | fees US$ 8.00 + closing US$ 10.13 | cycles 98, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,024.38 (+0.24%) | fees US$ 0.80 + closing US$ 1.01 | cycles 98, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
