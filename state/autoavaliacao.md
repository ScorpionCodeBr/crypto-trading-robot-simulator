# Agent self-assessment — a report to itself

Updated at: 2026-12-21T10:23:58.570184+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 394 cycle(s) with decisions in the history; 393 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 5065 (buys: 12, sells: 5, shorts: 5, idle: 5043)
- Ledger rows, not decisions: 1366 (funding: 1247, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 6431 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,903.79
- Return: -0.96% | Gain/loss: US$ -96.21
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 45.15
- Cash in USDC: US$ 6,834.39 gross, of which US$ 789.06 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 6,045.33, before buyback fees

## Wins

- 12 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 6,045.33 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 2 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -0.96%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 139,227.73 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 139,175.53 | fees paid US$ 45.97 + estimated closing US$ 52.20
- Born 2026-12-18T17:57:23.057361+00:00 | age 2.69 day(s) | last cycle 2026-12-21T10:23:50.665728+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,872.08 (-1.28%) | vs buy-and-hold -0.42 pp | vs DCA -1.19 pp | fees US$ 4.00 + closing US$ 4.82 | cycles 63, trades 10, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/30 dias, 0/30 fechados)"
- reversao: net US$ 9,986.49 (-0.14%) | vs buy-and-hold +0.72 pp | vs DCA -0.05 pp | fees US$ 0.40 + closing US$ 0.47 | cycles 63, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,776.48 (-2.24%) | vs buy-and-hold -1.38 pp | vs DCA -2.15 pp | fees US$ 8.00 + closing US$ 9.68 | cycles 63, trades 10, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/30 dias, 0/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold +0.86 pp | vs DCA +0.09 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 63, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 9,994.69 (-0.05%) | vs buy-and-hold +0.81 pp | vs DCA +0.04 pp | fees US$ 1.20 + closing US$ 1.37 | cycles 63, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,003.12 (+0.03%) | vs buy-and-hold +0.89 pp | vs DCA +0.12 pp | fees US$ 3.03 + closing US$ 1.35 | cycles 63, trades 6, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/30 dias, 2/30 fechados)"
- momentum_top5: net US$ 9,954.62 (-0.45%) | vs buy-and-hold +0.41 pp | vs DCA -0.36 pp | fees US$ 2.40 + closing US$ 3.02 | cycles 63, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 9,969.18 (-0.31%) | vs buy-and-hold +0.55 pp | vs DCA -0.22 pp | fees US$ 2.43 + closing US$ 2.41 | cycles 63, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 9,919.11 (-0.81%) | vs buy-and-hold +0.05 pp | vs DCA -0.72 pp | fees US$ 7.51 + closing US$ 8.96 | cycles 63, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold +0.86 pp | vs DCA +0.09 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 63, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/60 dias, 0/3 eventos)"
- dca_queda: net US$ 9,995.44 (-0.05%) | vs buy-and-hold +0.81 pp | vs DCA +0.04 pp | fees US$ 1.60 + closing US$ 1.68 | cycles 63, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,799.03 (-2.01%) | vs buy-and-hold -1.15 pp | vs DCA -1.92 pp | fees US$ 6.60 + closing US$ 7.89 | cycles 63, trades 11, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.7/30 dias, 0/30 fechados)"
- buy_and_hold (ruler): net US$ 9,913.88 (-0.86%) | fees US$ 8.00 + closing US$ 9.59 | cycles 63, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,991.41 (-0.09%) | fees US$ 0.80 + closing US$ 0.96 | cycles 63, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
