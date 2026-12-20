# Agent self-assessment — a report to itself

Updated at: 2026-12-20T08:59:18.881551+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 370 cycle(s) with decisions in the history; 369 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 4585 (buys: 11, sells: 4, shorts: 5, idle: 4565)
- Ledger rows, not decisions: 1342 (funding: 1223, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 5927 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 10,021.33
- Return: 0.21% | Gain/loss: US$ 21.33
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 43.89
- Cash in USDC: US$ 6,794.19 gross, of which US$ 807.28 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 5,986.91, before buyback fees

## Wins

- 11 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 2 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- Return so far: 0.21%.
- USDC reserve preserved: US$ 5,986.91 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 2 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 140,797.01 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 140,744.09 | fees paid US$ 45.17 + estimated closing US$ 52.92
- Born 2026-12-18T17:57:23.057361+00:00 | age 1.63 day(s) | last cycle 2026-12-20T08:59:10.658377+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 10,010.39 (+0.10%) | vs buy-and-hold -2.09 pp | vs DCA -0.12 pp | fees US$ 4.00 + closing US$ 4.96 | cycles 39, trades 10, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/30 dias, 0/30 fechados)"
- reversao: net US$ 10,009.10 (+0.09%) | vs buy-and-hold -2.10 pp | vs DCA -0.13 pp | fees US$ 0.40 + closing US$ 0.50 | cycles 39, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 10,037.81 (+0.38%) | vs buy-and-hold -1.81 pp | vs DCA +0.16 pp | fees US$ 7.20 + closing US$ 9.03 | cycles 39, trades 9, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/30 dias, 0/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold -2.19 pp | vs DCA -0.22 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 39, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,023.07 (+0.23%) | vs buy-and-hold -1.96 pp | vs DCA +0.01 pp | fees US$ 1.20 + closing US$ 1.40 | cycles 39, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,057.91 (+0.58%) | vs buy-and-hold -1.61 pp | vs DCA +0.36 pp | fees US$ 3.03 + closing US$ 1.40 | cycles 39, trades 6, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/30 dias, 2/30 fechados)"
- momentum_top5: net US$ 10,056.64 (+0.57%) | vs buy-and-hold -1.62 pp | vs DCA +0.35 pp | fees US$ 2.40 + closing US$ 3.12 | cycles 39, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,041.48 (+0.41%) | vs buy-and-hold -1.78 pp | vs DCA +0.19 pp | fees US$ 2.43 + closing US$ 2.48 | cycles 39, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,194.03 (+1.94%) | vs buy-and-hold -0.25 pp | vs DCA +1.72 pp | fees US$ 7.51 + closing US$ 9.26 | cycles 39, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold -2.19 pp | vs DCA -0.22 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 39, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,043.87 (+0.44%) | vs buy-and-hold -1.75 pp | vs DCA +0.22 pp | fees US$ 1.60 + closing US$ 1.73 | cycles 39, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 10,029.40 (+0.29%) | vs buy-and-hold -1.90 pp | vs DCA +0.07 pp | fees US$ 6.60 + closing US$ 8.12 | cycles 39, trades 11, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.6/30 dias, 0/30 fechados)"
- buy_and_hold (ruler): net US$ 10,218.51 (+2.19%) | fees US$ 8.00 + closing US$ 9.93 | cycles 39, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,021.88 (+0.22%) | fees US$ 0.80 + closing US$ 0.99 | cycles 39, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
