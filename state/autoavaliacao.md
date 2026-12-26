# Agent self-assessment — a report to itself

Updated at: 2026-12-26T18:57:28.418671+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 519 cycle(s) with decisions in the history; 518 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 7565 (buys: 14, sells: 10, shorts: 5, idle: 7536)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 8968 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,870.56
- Return: -1.29% | Gain/loss: US$ -129.44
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
- Negative return so far: -1.29%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 139,747.95 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 139,670.66 | fees paid US$ 97.64 + estimated closing US$ 77.29
- Born 2026-12-18T17:57:23.057361+00:00 | age 8.04 day(s) | last cycle 2026-12-26T18:57:17.202247+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,871.06 (-1.29%) | vs buy-and-hold -2.10 pp | vs DCA -1.24 pp | fees US$ 6.29 + closing US$ 3.64 | cycles 188, trades 16, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 4/30 fechados)"
- reversao: net US$ 9,981.69 (-0.18%) | vs buy-and-hold -0.99 pp | vs DCA -0.13 pp | fees US$ 0.40 + closing US$ 0.47 | cycles 188, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,773.73 (-2.26%) | vs buy-and-hold -3.07 pp | vs DCA -2.21 pp | fees US$ 12.59 + closing US$ 7.28 | cycles 188, trades 16, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 9,988.64 (-0.11%) | vs buy-and-hold -0.92 pp | vs DCA -0.06 pp | fees US$ 4.00 + closing US$ 4.32 | cycles 188, trades 5, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 9,990.11 (-0.10%) | vs buy-and-hold -0.91 pp | vs DCA -0.05 pp | fees US$ 7.80 + closing US$ 9.45 | cycles 188, trades 13, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,002.35 (+0.02%) | vs buy-and-hold -0.79 pp | vs DCA +0.07 pp | fees US$ 3.98 + closing US$ 1.41 | cycles 188, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 9,989.77 (-0.10%) | vs buy-and-hold -0.91 pp | vs DCA -0.05 pp | fees US$ 8.42 + closing US$ 6.90 | cycles 188, trades 7, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/60 dias, 1/30 fechados)"
- volatilidade_alvo: net US$ 10,199.03 (+1.99%) | vs buy-and-hold +1.18 pp | vs DCA +2.04 pp | fees US$ 2.92 + closing US$ 3.13 | cycles 188, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 10,072.72 (+0.73%) | vs buy-and-hold -0.08 pp | vs DCA +0.78 pp | fees US$ 7.70 + closing US$ 9.47 | cycles 188, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,838.50 (-1.62%) | vs buy-and-hold -2.43 pp | vs DCA -1.57 pp | fees US$ 22.25 + closing US$ 8.95 | cycles 188, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,097.07 (+0.97%) | vs buy-and-hold +0.16 pp | vs DCA +1.02 pp | fees US$ 1.60 + closing US$ 1.78 | cycles 188, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,790.32 (-2.10%) | vs buy-and-hold -2.91 pp | vs DCA -2.05 pp | fees US$ 10.09 + closing US$ 8.81 | cycles 188, trades 17, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (8.0/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 10,080.75 (+0.81%) | fees US$ 8.00 + closing US$ 9.75 | cycles 188, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,994.92 (-0.05%) | fees US$ 1.60 + closing US$ 1.93 | cycles 188, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
