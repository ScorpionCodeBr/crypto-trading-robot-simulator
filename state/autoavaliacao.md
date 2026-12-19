# Agent self-assessment — a report to itself

Updated at: 2026-12-19T14:30:26.975855+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 352 cycle(s) with decisions in the history; 351 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 4225 (buys: 5, sells: 4, shorts: 5, idle: 4211)
- Ledger rows, not decisions: 1324 (funding: 1205, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 5549 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 10,032.46
- Return: 0.32% | Gain/loss: US$ 32.46
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 40.29
- Cash in USDC: US$ 9,194.02 gross, of which US$ 814.07 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 8,379.95, before buyback fees

## Wins

- 5 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 2 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- Return so far: 0.32%.
- USDC reserve preserved: US$ 8,379.95 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 2 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 141,107.56 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 141,065.86 | fees paid US$ 34.64 + estimated closing US$ 41.70
- Born 2026-12-18T17:57:23.057361+00:00 | age 0.86 day(s) | last cycle 2026-12-19T14:30:14.483093+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 10,031.87 (+0.32%) | vs buy-and-hold -2.56 pp | vs DCA +0.03 pp | fees US$ 1.60 + closing US$ 1.98 | cycles 21, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/30 dias, 0/30 fechados)"
- reversao: net US$ 10,007.57 (+0.08%) | vs buy-and-hold -2.80 pp | vs DCA -0.21 pp | fees US$ 0.40 + closing US$ 0.49 | cycles 21, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 10,063.68 (+0.64%) | vs buy-and-hold -2.24 pp | vs DCA +0.35 pp | fees US$ 3.20 + closing US$ 3.96 | cycles 21, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/30 dias, 0/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold -2.88 pp | vs DCA -0.29 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 21, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,028.48 (+0.28%) | vs buy-and-hold -2.60 pp | vs DCA -0.01 pp | fees US$ 0.60 + closing US$ 0.70 | cycles 21, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,062.11 (+0.62%) | vs buy-and-hold -2.26 pp | vs DCA +0.33 pp | fees US$ 2.50 + closing US$ 1.99 | cycles 21, trades 5, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/30 dias, 1/30 fechados)"
- momentum_top5: net US$ 10,082.37 (+0.82%) | vs buy-and-hold -2.06 pp | vs DCA +0.53 pp | fees US$ 2.40 + closing US$ 3.14 | cycles 21, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,077.11 (+0.77%) | vs buy-and-hold -2.11 pp | vs DCA +0.48 pp | fees US$ 2.43 + closing US$ 2.52 | cycles 21, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,257.98 (+2.58%) | vs buy-and-hold -0.30 pp | vs DCA +2.29 pp | fees US$ 7.51 + closing US$ 9.34 | cycles 21, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold -2.88 pp | vs DCA -0.29 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 21, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,060.41 (+0.60%) | vs buy-and-hold -2.28 pp | vs DCA +0.31 pp | fees US$ 1.60 + closing US$ 1.74 | cycles 21, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 10,077.17 (+0.77%) | vs buy-and-hold -2.11 pp | vs DCA +0.48 pp | fees US$ 3.60 + closing US$ 4.82 | cycles 21, trades 6, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.9/30 dias, 0/30 fechados)"
- buy_and_hold (ruler): net US$ 10,288.26 (+2.88%) | fees US$ 8.00 + closing US$ 10.02 | cycles 21, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,028.85 (+0.29%) | fees US$ 0.80 + closing US$ 1.00 | cycles 21, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
