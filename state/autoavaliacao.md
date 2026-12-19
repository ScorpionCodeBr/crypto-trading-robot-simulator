# Agent self-assessment — a report to itself

Updated at: 2026-12-19T22:43:10.608377+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 360 cycle(s) with decisions in the history; 359 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 4385 (buys: 5, sells: 4, shorts: 5, idle: 4371)
- Ledger rows, not decisions: 1332 (funding: 1213, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 5717 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 10,051.89
- Return: 0.52% | Gain/loss: US$ 51.89
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 40.29
- Cash in USDC: US$ 9,194.10 gross, of which US$ 810.85 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 8,383.25, before buyback fees

## Wins

- 5 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 2 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- Return so far: 0.52%.
- USDC reserve preserved: US$ 8,383.25 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 2 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 141,285.56 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 141,243.85 | fees paid US$ 34.64 + estimated closing US$ 41.71
- Born 2026-12-18T17:57:23.057361+00:00 | age 1.2 day(s) | last cycle 2026-12-19T22:42:59.218171+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 10,047.75 (+0.48%) | vs buy-and-hold -2.64 pp | vs DCA +0.17 pp | fees US$ 1.60 + closing US$ 2.00 | cycles 29, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 0/30 fechados)"
- reversao: net US$ 10,016.99 (+0.17%) | vs buy-and-hold -2.95 pp | vs DCA -0.14 pp | fees US$ 0.40 + closing US$ 0.50 | cycles 29, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 10,095.45 (+0.95%) | vs buy-and-hold -2.17 pp | vs DCA +0.64 pp | fees US$ 3.20 + closing US$ 4.00 | cycles 29, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 0/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold -3.12 pp | vs DCA -0.31 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 29, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,042.77 (+0.43%) | vs buy-and-hold -2.69 pp | vs DCA +0.12 pp | fees US$ 0.60 + closing US$ 0.72 | cycles 29, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,076.55 (+0.77%) | vs buy-and-hold -2.35 pp | vs DCA +0.46 pp | fees US$ 2.50 + closing US$ 2.00 | cycles 29, trades 5, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 1/30 fechados)"
- momentum_top5: net US$ 10,123.25 (+1.23%) | vs buy-and-hold -1.89 pp | vs DCA +0.92 pp | fees US$ 2.40 + closing US$ 3.18 | cycles 29, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,068.85 (+0.69%) | vs buy-and-hold -2.43 pp | vs DCA +0.38 pp | fees US$ 2.43 + closing US$ 2.51 | cycles 29, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,274.96 (+2.75%) | vs buy-and-hold -0.37 pp | vs DCA +2.44 pp | fees US$ 7.51 + closing US$ 9.32 | cycles 29, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold -3.12 pp | vs DCA -0.31 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 29, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,055.89 (+0.56%) | vs buy-and-hold -2.56 pp | vs DCA +0.25 pp | fees US$ 1.60 + closing US$ 1.74 | cycles 29, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 10,098.46 (+0.98%) | vs buy-and-hold -2.14 pp | vs DCA +0.67 pp | fees US$ 3.60 + closing US$ 4.76 | cycles 29, trades 6, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.2/30 dias, 0/30 fechados)"
- buy_and_hold (ruler): net US$ 10,311.73 (+3.12%) | fees US$ 8.00 + closing US$ 9.98 | cycles 29, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,031.20 (+0.31%) | fees US$ 0.80 + closing US$ 1.00 | cycles 29, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
