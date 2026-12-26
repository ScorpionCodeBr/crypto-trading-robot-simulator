# Agent self-assessment — a report to itself

Updated at: 2026-12-26T16:54:01.958509+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 517 cycle(s) with decisions in the history; 516 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 7525 (buys: 14, sells: 10, shorts: 5, idle: 7496)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 8928 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,864.62
- Return: -1.35% | Gain/loss: US$ -135.38
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 49.39
- Cash in USDC: US$ 6,696.74 (no open short, so none of it is sale proceeds owed back)

## Wins

- 14 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 6,696.74 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 7 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.35%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 139,544.15 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 139,467.06 | fees paid US$ 97.64 + estimated closing US$ 77.09
- Born 2026-12-18T17:57:23.057361+00:00 | age 7.96 day(s) | last cycle 2026-12-26T16:53:53.506307+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,865.06 (-1.35%) | vs buy-and-hold -1.88 pp | vs DCA -1.25 pp | fees US$ 6.29 + closing US$ 3.63 | cycles 186, trades 16, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 4/30 fechados)"
- reversao: net US$ 9,980.15 (-0.20%) | vs buy-and-hold -0.73 pp | vs DCA -0.10 pp | fees US$ 0.40 + closing US$ 0.47 | cycles 186, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,761.72 (-2.38%) | vs buy-and-hold -2.91 pp | vs DCA -2.28 pp | fees US$ 12.59 + closing US$ 7.27 | cycles 186, trades 16, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 9,972.99 (-0.27%) | vs buy-and-hold -0.80 pp | vs DCA -0.17 pp | fees US$ 4.00 + closing US$ 4.31 | cycles 186, trades 5, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 9,970.39 (-0.30%) | vs buy-and-hold -0.83 pp | vs DCA -0.20 pp | fees US$ 7.80 + closing US$ 9.43 | cycles 186, trades 13, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,000.77 (+0.01%) | vs buy-and-hold -0.52 pp | vs DCA +0.11 pp | fees US$ 3.98 + closing US$ 1.41 | cycles 186, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 9,974.79 (-0.25%) | vs buy-and-hold -0.78 pp | vs DCA -0.15 pp | fees US$ 8.42 + closing US$ 6.88 | cycles 186, trades 7, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/60 dias, 1/30 fechados)"
- volatilidade_alvo: net US$ 10,180.18 (+1.80%) | vs buy-and-hold +1.27 pp | vs DCA +1.90 pp | fees US$ 2.92 + closing US$ 3.11 | cycles 186, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 10,048.82 (+0.49%) | vs buy-and-hold -0.04 pp | vs DCA +0.59 pp | fees US$ 7.70 + closing US$ 9.45 | cycles 186, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,813.64 (-1.86%) | vs buy-and-hold -2.39 pp | vs DCA -1.76 pp | fees US$ 22.25 + closing US$ 8.93 | cycles 186, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,089.27 (+0.89%) | vs buy-and-hold +0.36 pp | vs DCA +0.99 pp | fees US$ 1.60 + closing US$ 1.77 | cycles 186, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,766.31 (-2.34%) | vs buy-and-hold -2.87 pp | vs DCA -2.24 pp | fees US$ 10.09 + closing US$ 8.78 | cycles 186, trades 17, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 10,053.42 (+0.53%) | fees US$ 8.00 + closing US$ 9.73 | cycles 186, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,989.55 (-0.10%) | fees US$ 1.60 + closing US$ 1.92 | cycles 186, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
