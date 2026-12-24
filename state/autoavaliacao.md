# Agent self-assessment — a report to itself

Updated at: 2026-12-24T09:19:48.798613+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 463 cycle(s) with decisions in the history; 462 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 6445 (buys: 13, sells: 10, shorts: 5, idle: 6417)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 7848 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,917.56
- Return: -0.82% | Gain/loss: US$ -82.44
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
- Negative return so far: -0.82%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 140,412.12 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 140,356.16 | fees paid US$ 75.94 + estimated closing US$ 55.96
- Born 2026-12-18T17:57:23.057361+00:00 | age 5.64 day(s) | last cycle 2026-12-24T09:19:40.541334+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,918.86 (-0.81%) | vs buy-and-hold -2.51 pp | vs DCA -0.98 pp | fees US$ 5.89 + closing US$ 3.25 | cycles 132, trades 15, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/30 dias, 4/30 fechados)"
- reversao: net US$ 9,986.84 (-0.13%) | vs buy-and-hold -1.83 pp | vs DCA -0.30 pp | fees US$ 0.40 + closing US$ 0.47 | cycles 132, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,869.32 (-1.31%) | vs buy-and-hold -3.01 pp | vs DCA -1.48 pp | fees US$ 11.79 + closing US$ 6.51 | cycles 132, trades 15, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,001.25 (+0.01%) | vs buy-and-hold -1.69 pp | vs DCA -0.16 pp | fees US$ 0.80 + closing US$ 0.94 | cycles 132, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,134.89 (+1.35%) | vs buy-and-hold -0.35 pp | vs DCA +1.18 pp | fees US$ 6.60 + closing US$ 8.28 | cycles 132, trades 11, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,020.02 (+0.20%) | vs buy-and-hold -1.50 pp | vs DCA +0.03 pp | fees US$ 3.98 + closing US$ 1.42 | cycles 132, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 10,036.47 (+0.36%) | vs buy-and-hold -1.34 pp | vs DCA +0.19 pp | fees US$ 2.40 + closing US$ 3.10 | cycles 132, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,126.68 (+1.27%) | vs buy-and-hold -0.43 pp | vs DCA +1.10 pp | fees US$ 2.43 + closing US$ 2.57 | cycles 132, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,158.98 (+1.59%) | vs buy-and-hold -0.11 pp | vs DCA +1.42 pp | fees US$ 7.51 + closing US$ 9.20 | cycles 132, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 9,944.70 (-0.55%) | vs buy-and-hold -2.25 pp | vs DCA -0.72 pp | fees US$ 14.85 + closing US$ 0.00 | cycles 132, trades 40, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/60 dias, 2/3 eventos)"
- dca_queda: net US$ 10,077.63 (+0.78%) | vs buy-and-hold -0.92 pp | vs DCA +0.61 pp | fees US$ 1.60 + closing US$ 1.76 | cycles 132, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,893.65 (-1.06%) | vs buy-and-hold -2.76 pp | vs DCA -1.23 pp | fees US$ 8.89 + closing US$ 7.64 | cycles 132, trades 15, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (5.6/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 10,169.85 (+1.70%) | fees US$ 8.00 + closing US$ 9.84 | cycles 132, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,017.02 (+0.17%) | fees US$ 0.80 + closing US$ 0.98 | cycles 132, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
