# Agent self-assessment — a report to itself

Updated at: 2026-12-19T01:09:13.480421+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 339 cycle(s) with decisions in the history; 338 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 3965 (buys: 5, sells: 4, shorts: 5, idle: 3951)
- Ledger rows, not decisions: 1311 (funding: 1192, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 5276 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 10,026.73
- Return: 0.27% | Gain/loss: US$ 26.73
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 40.29
- Cash in USDC: US$ 9,193.89 gross, of which US$ 797.99 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 8,395.90, before buyback fees

## Wins

- 5 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 2 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- Return so far: 0.27%.
- USDC reserve preserved: US$ 8,395.90 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 2 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 140,569.27 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 140,528.29 | fees paid US$ 34.64 + estimated closing US$ 40.98
- Born 2026-12-18T17:57:23.057361+00:00 | age 0.3 day(s) | last cycle 2026-12-19T01:09:06.708161+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 10,010.43 (+0.10%) | vs buy-and-hold -1.46 pp | vs DCA -0.06 pp | fees US$ 1.60 + closing US$ 1.96 | cycles 8, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/30 dias, 0/30 fechados)"
- reversao: net US$ 10,007.57 (+0.08%) | vs buy-and-hold -1.48 pp | vs DCA -0.08 pp | fees US$ 0.40 + closing US$ 0.49 | cycles 8, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 10,020.82 (+0.21%) | vs buy-and-hold -1.35 pp | vs DCA +0.05 pp | fees US$ 3.20 + closing US$ 3.92 | cycles 8, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/30 dias, 0/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold -1.56 pp | vs DCA -0.16 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 8, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,018.41 (+0.18%) | vs buy-and-hold -1.38 pp | vs DCA +0.02 pp | fees US$ 0.60 + closing US$ 0.69 | cycles 8, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,035.63 (+0.36%) | vs buy-and-hold -1.20 pp | vs DCA +0.20 pp | fees US$ 2.50 + closing US$ 1.96 | cycles 8, trades 5, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/30 dias, 1/30 fechados)"
- momentum_top5: net US$ 10,056.09 (+0.56%) | vs buy-and-hold -1.00 pp | vs DCA +0.40 pp | fees US$ 2.40 + closing US$ 3.12 | cycles 8, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,024.97 (+0.25%) | vs buy-and-hold -1.31 pp | vs DCA +0.09 pp | fees US$ 2.43 + closing US$ 2.46 | cycles 8, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,138.61 (+1.39%) | vs buy-and-hold -0.17 pp | vs DCA +1.23 pp | fees US$ 7.51 + closing US$ 9.18 | cycles 8, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold -1.56 pp | vs DCA -0.16 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 8, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,027.98 (+0.28%) | vs buy-and-hold -1.28 pp | vs DCA +0.12 pp | fees US$ 1.60 + closing US$ 1.71 | cycles 8, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 10,015.73 (+0.16%) | vs buy-and-hold -1.40 pp | vs DCA +0.00 pp | fees US$ 3.60 + closing US$ 4.68 | cycles 8, trades 6, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.3/30 dias, 0/30 fechados)"
- buy_and_hold (ruler): net US$ 10,156.38 (+1.56%) | fees US$ 8.00 + closing US$ 9.83 | cycles 8, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,015.67 (+0.16%) | fees US$ 0.80 + closing US$ 0.98 | cycles 8, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
