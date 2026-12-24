# Agent self-assessment — a report to itself

Updated at: 2026-12-24T15:30:00.130183+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 469 cycle(s) with decisions in the history; 468 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 6565 (buys: 13, sells: 10, shorts: 5, idle: 6537)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 7968 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,932.23
- Return: -0.68% | Gain/loss: US$ -67.77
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
- Negative return so far: -0.68%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 141,019.60 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 140,963.02 | fees paid US$ 75.94 + estimated closing US$ 56.58
- Born 2026-12-18T17:57:23.057361+00:00 | age 5.9 day(s) | last cycle 2026-12-24T15:29:49.051198+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,933.39 (-0.67%) | vs buy-and-hold -3.70 pp | vs DCA -0.97 pp | fees US$ 5.89 + closing US$ 3.27 | cycles 138, trades 15, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/30 dias, 4/30 fechados)"
- reversao: net US$ 9,990.09 (-0.10%) | vs buy-and-hold -3.13 pp | vs DCA -0.40 pp | fees US$ 0.40 + closing US$ 0.48 | cycles 138, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,898.39 (-1.02%) | vs buy-and-hold -4.05 pp | vs DCA -1.32 pp | fees US$ 11.79 + closing US$ 6.54 | cycles 138, trades 15, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,001.54 (+0.02%) | vs buy-and-hold -3.01 pp | vs DCA -0.28 pp | fees US$ 0.80 + closing US$ 0.94 | cycles 138, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,210.78 (+2.11%) | vs buy-and-hold -0.92 pp | vs DCA +1.81 pp | fees US$ 6.60 + closing US$ 8.35 | cycles 138, trades 11, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,028.19 (+0.28%) | vs buy-and-hold -2.75 pp | vs DCA -0.02 pp | fees US$ 3.98 + closing US$ 1.43 | cycles 138, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 10,067.07 (+0.67%) | vs buy-and-hold -2.36 pp | vs DCA +0.37 pp | fees US$ 2.40 + closing US$ 3.13 | cycles 138, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,197.22 (+1.97%) | vs buy-and-hold -1.06 pp | vs DCA +1.67 pp | fees US$ 2.43 + closing US$ 2.64 | cycles 138, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,276.94 (+2.77%) | vs buy-and-hold -0.26 pp | vs DCA +2.47 pp | fees US$ 7.51 + closing US$ 9.32 | cycles 138, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 9,944.70 (-0.55%) | vs buy-and-hold -3.58 pp | vs DCA -0.85 pp | fees US$ 14.85 + closing US$ 0.00 | cycles 138, trades 40, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/60 dias, 2/3 eventos)"
- dca_queda: net US$ 10,110.43 (+1.10%) | vs buy-and-hold -1.93 pp | vs DCA +0.80 pp | fees US$ 1.60 + closing US$ 1.79 | cycles 138, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,971.39 (-0.29%) | vs buy-and-hold -3.32 pp | vs DCA -0.59 pp | fees US$ 8.89 + closing US$ 7.72 | cycles 138, trades 15, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.9/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 10,302.61 (+3.03%) | fees US$ 8.00 + closing US$ 9.97 | cycles 138, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,030.28 (+0.30%) | fees US$ 0.80 + closing US$ 1.00 | cycles 138, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
