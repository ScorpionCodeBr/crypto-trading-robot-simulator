# Agent self-assessment — a report to itself

Updated at: 2026-12-30T18:41:38.113883+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 612 cycle(s) with decisions in the history; 611 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 9425 (buys: 15, sells: 16, shorts: 5, idle: 9389)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 10828 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,846.95
- Return: -1.53% | Gain/loss: US$ -153.05
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 53.51
- Cash in USDC: US$ 8,632.76 (no open short, so none of it is sale proceeds owed back)

## Wins

- 15 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 4 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 8,632.76 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 12 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.53%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 137,943.39 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 137,884.27 | fees paid US$ 118.48 + estimated closing US$ 59.12
- Born 2026-12-18T17:57:23.057361+00:00 | age 12.03 day(s) | last cycle 2026-12-30T18:41:28.187940+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,844.23 (-1.56%) | vs buy-and-hold +0.37 pp | vs DCA -0.97 pp | fees US$ 8.21 + closing US$ 1.36 | cycles 281, trades 21, closed 9, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/30 dias, 9/30 fechados)"
- reversao: net US$ 10,018.54 (+0.19%) | vs buy-and-hold +2.12 pp | vs DCA +0.78 pp | fees US$ 0.40 + closing US$ 0.50 | cycles 281, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.79 (-2.63%) | vs buy-and-hold -0.70 pp | vs DCA -2.04 pp | fees US$ 23.74 + closing US$ 0.00 | cycles 281, trades 30, closed 15, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/30 dias, 15/30 fechados)"
- rompimento_donchian: net US$ 9,895.00 (-1.05%) | vs buy-and-hold +0.88 pp | vs DCA -0.46 pp | fees US$ 6.30 + closing US$ 3.52 | cycles 281, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/30 dias, 2/30 fechados)"
- cruzamento_medias: net US$ 9,704.08 (-2.96%) | vs buy-and-hold -1.03 pp | vs DCA -2.37 pp | fees US$ 9.49 + closing US$ 7.86 | cycles 281, trades 16, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/30 dias, 2/30 fechados)"
- rsi_reversao: net US$ 10,032.75 (+0.33%) | vs buy-and-hold +2.26 pp | vs DCA +0.92 pp | fees US$ 3.98 + closing US$ 1.44 | cycles 281, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 9,777.07 (-2.23%) | vs buy-and-hold -0.30 pp | vs DCA -1.64 pp | fees US$ 9.47 + closing US$ 5.08 | cycles 281, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/60 dias, 2/30 fechados)"
- volatilidade_alvo: net US$ 10,125.92 (+1.26%) | vs buy-and-hold +3.19 pp | vs DCA +1.85 pp | fees US$ 2.92 + closing US$ 3.06 | cycles 281, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 9,814.57 (-1.85%) | vs buy-and-hold +0.08 pp | vs DCA -1.26 pp | fees US$ 7.70 + closing US$ 9.21 | cycles 281, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,587.83 (-4.12%) | vs buy-and-hold -2.19 pp | vs DCA -3.53 pp | fees US$ 22.25 + closing US$ 8.70 | cycles 281, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,062.09 (+0.62%) | vs buy-and-hold +2.55 pp | vs DCA +1.21 pp | fees US$ 1.60 + closing US$ 1.75 | cycles 281, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,537.99 (-4.62%) | vs buy-and-hold -2.69 pp | vs DCA -4.03 pp | fees US$ 12.82 + closing US$ 5.29 | cycles 281, trades 22, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (12.0/30 dias, 7/30 fechados)"
- buy_and_hold (ruler): net US$ 9,806.61 (-1.93%) | fees US$ 8.00 + closing US$ 9.48 | cycles 281, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,940.80 (-0.59%) | fees US$ 1.60 + closing US$ 1.87 | cycles 281, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
