# Agent self-assessment — a report to itself

Updated at: 2026-12-25T00:45:41.764309+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 478 cycle(s) with decisions in the history; 477 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 6745 (buys: 14, sells: 10, shorts: 5, idle: 6716)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 8148 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,888.57
- Return: -1.11% | Gain/loss: US$ -111.43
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
- Negative return so far: -1.11%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 140,310.71 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 140,239.84 | fees paid US$ 88.54 + estimated closing US$ 70.87
- Born 2026-12-18T17:57:23.057361+00:00 | age 6.28 day(s) | last cycle 2026-12-25T00:45:31.733097+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,889.43 (-1.11%) | vs buy-and-hold -2.83 pp | vs DCA -1.28 pp | fees US$ 6.29 + closing US$ 3.66 | cycles 147, trades 16, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/30 dias, 4/30 fechados)"
- reversao: net US$ 9,986.32 (-0.14%) | vs buy-and-hold -1.86 pp | vs DCA -0.31 pp | fees US$ 0.40 + closing US$ 0.47 | cycles 147, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,810.47 (-1.90%) | vs buy-and-hold -3.62 pp | vs DCA -2.07 pp | fees US$ 12.59 + closing US$ 7.32 | cycles 147, trades 16, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 9,997.35 (-0.03%) | vs buy-and-hold -1.75 pp | vs DCA -0.20 pp | fees US$ 2.40 + closing US$ 2.68 | cycles 147, trades 3, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,073.61 (+0.74%) | vs buy-and-hold -0.98 pp | vs DCA +0.57 pp | fees US$ 7.80 + closing US$ 9.62 | cycles 147, trades 13, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,018.25 (+0.18%) | vs buy-and-hold -1.54 pp | vs DCA +0.01 pp | fees US$ 3.98 + closing US$ 1.42 | cycles 147, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 10,063.98 (+0.64%) | vs buy-and-hold -1.08 pp | vs DCA +0.47 pp | fees US$ 2.40 + closing US$ 3.13 | cycles 147, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,185.13 (+1.85%) | vs buy-and-hold +0.13 pp | vs DCA +1.68 pp | fees US$ 2.43 + closing US$ 2.62 | cycles 147, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,160.40 (+1.60%) | vs buy-and-hold -0.12 pp | vs DCA +1.43 pp | fees US$ 7.51 + closing US$ 9.25 | cycles 147, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 9,924.33 (-0.76%) | vs buy-and-hold -2.48 pp | vs DCA -0.93 pp | fees US$ 22.25 + closing US$ 9.09 | cycles 147, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,090.24 (+0.90%) | vs buy-and-hold -0.82 pp | vs DCA +0.73 pp | fees US$ 1.60 + closing US$ 1.77 | cycles 147, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,850.82 (-1.49%) | vs buy-and-hold -3.21 pp | vs DCA -1.66 pp | fees US$ 10.09 + closing US$ 8.95 | cycles 147, trades 17, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.3/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 10,172.26 (+1.72%) | fees US$ 8.00 + closing US$ 9.90 | cycles 147, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,017.25 (+0.17%) | fees US$ 0.80 + closing US$ 0.99 | cycles 147, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
