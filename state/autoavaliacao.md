# Agent self-assessment — a report to itself

Updated at: 2026-12-24T22:42:22.288762+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 476 cycle(s) with decisions in the history; 475 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 6705 (buys: 13, sells: 10, shorts: 5, idle: 6677)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 8108 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,886.55
- Return: -1.13% | Gain/loss: US$ -113.45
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
- Negative return so far: -1.13%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 140,216.24 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 140,160.47 | fees paid US$ 75.94 + estimated closing US$ 55.77
- Born 2026-12-18T17:57:23.057361+00:00 | age 6.2 day(s) | last cycle 2026-12-24T22:42:09.947559+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,887.66 (-1.12%) | vs buy-and-hold -2.62 pp | vs DCA -1.27 pp | fees US$ 5.89 + closing US$ 3.22 | cycles 145, trades 15, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/30 dias, 4/30 fechados)"
- reversao: net US$ 9,982.89 (-0.17%) | vs buy-and-hold -1.67 pp | vs DCA -0.32 pp | fees US$ 0.40 + closing US$ 0.47 | cycles 145, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,806.92 (-1.93%) | vs buy-and-hold -3.43 pp | vs DCA -2.08 pp | fees US$ 11.79 + closing US$ 6.45 | cycles 145, trades 15, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,001.82 (+0.02%) | vs buy-and-hold -1.48 pp | vs DCA -0.13 pp | fees US$ 0.80 + closing US$ 0.94 | cycles 145, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,070.15 (+0.70%) | vs buy-and-hold -0.80 pp | vs DCA +0.55 pp | fees US$ 6.60 + closing US$ 8.21 | cycles 145, trades 11, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,008.25 (+0.08%) | vs buy-and-hold -1.42 pp | vs DCA -0.07 pp | fees US$ 3.98 + closing US$ 1.41 | cycles 145, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 10,047.92 (+0.48%) | vs buy-and-hold -1.02 pp | vs DCA +0.33 pp | fees US$ 2.40 + closing US$ 3.11 | cycles 145, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,172.65 (+1.73%) | vs buy-and-hold +0.23 pp | vs DCA +1.58 pp | fees US$ 2.43 + closing US$ 2.61 | cycles 145, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,141.84 (+1.42%) | vs buy-and-hold -0.08 pp | vs DCA +1.27 pp | fees US$ 7.51 + closing US$ 9.18 | cycles 145, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 9,944.70 (-0.55%) | vs buy-and-hold -2.05 pp | vs DCA -0.70 pp | fees US$ 14.85 + closing US$ 0.00 | cycles 145, trades 40, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/60 dias, 2/3 eventos)"
- dca_queda: net US$ 10,084.59 (+0.85%) | vs buy-and-hold -0.65 pp | vs DCA +0.70 pp | fees US$ 1.60 + closing US$ 1.77 | cycles 145, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,845.68 (-1.54%) | vs buy-and-hold -3.04 pp | vs DCA -1.69 pp | fees US$ 8.89 + closing US$ 7.60 | cycles 145, trades 15, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.2/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 10,150.34 (+1.50%) | fees US$ 8.00 + closing US$ 9.82 | cycles 145, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,015.06 (+0.15%) | fees US$ 0.80 + closing US$ 0.98 | cycles 145, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
