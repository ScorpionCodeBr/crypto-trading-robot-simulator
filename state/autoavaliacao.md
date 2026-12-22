# Agent self-assessment — a report to itself

Updated at: 2026-12-22T03:52:31.344580+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 411 cycle(s) with decisions in the history; 410 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 5405 (buys: 12, sells: 9, shorts: 5, idle: 5379)
- Ledger rows, not decisions: 1383 (funding: 1264, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 6788 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,857.35
- Return: -1.43% | Gain/loss: US$ -142.65
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 47.37
- Cash in USDC: US$ 8,316.35 gross, of which US$ 798.35 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 7,518.00, before buyback fees

## Wins

- 12 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 7,518.00 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 6 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.43%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 138,984.20 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 138,938.38 | fees paid US$ 51.60 + estimated closing US$ 45.82
- Born 2026-12-18T17:57:23.057361+00:00 | age 3.41 day(s) | last cycle 2026-12-22T03:52:23.093043+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,837.27 (-1.63%) | vs buy-and-hold -0.25 pp | vs DCA -1.49 pp | fees US$ 5.49 + closing US$ 2.73 | cycles 80, trades 14, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/30 dias, 4/30 fechados)"
- reversao: net US$ 9,969.01 (-0.31%) | vs buy-and-hold +1.07 pp | vs DCA -0.17 pp | fees US$ 0.40 + closing US$ 0.46 | cycles 80, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,706.16 (-2.94%) | vs buy-and-hold -1.56 pp | vs DCA -2.80 pp | fees US$ 10.99 + closing US$ 5.47 | cycles 80, trades 14, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold +1.38 pp | vs DCA +0.14 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 80, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,006.71 (+0.07%) | vs buy-and-hold +1.45 pp | vs DCA +0.21 pp | fees US$ 1.80 + closing US$ 2.06 | cycles 80, trades 3, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 9,971.73 (-0.28%) | vs buy-and-hold +1.10 pp | vs DCA -0.14 pp | fees US$ 3.03 + closing US$ 1.32 | cycles 80, trades 6, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/30 dias, 2/30 fechados)"
- momentum_top5: net US$ 9,970.10 (-0.30%) | vs buy-and-hold +1.08 pp | vs DCA -0.16 pp | fees US$ 2.40 + closing US$ 3.03 | cycles 80, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,003.22 (+0.03%) | vs buy-and-hold +1.41 pp | vs DCA +0.17 pp | fees US$ 2.43 + closing US$ 2.44 | cycles 80, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 9,873.85 (-1.26%) | vs buy-and-hold +0.12 pp | vs DCA -1.12 pp | fees US$ 7.51 + closing US$ 8.91 | cycles 80, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold +1.38 pp | vs DCA +0.14 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 80, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,010.35 (+0.10%) | vs buy-and-hold +1.48 pp | vs DCA +0.24 pp | fees US$ 1.60 + closing US$ 1.69 | cycles 80, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,742.10 (-2.58%) | vs buy-and-hold -1.20 pp | vs DCA -2.44 pp | fees US$ 7.15 + closing US$ 7.23 | cycles 80, trades 12, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.4/30 dias, 1/30 fechados)"
- buy_and_hold (ruler): net US$ 9,861.68 (-1.38%) | fees US$ 8.00 + closing US$ 9.53 | cycles 80, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,986.20 (-0.14%) | fees US$ 0.80 + closing US$ 0.95 | cycles 80, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
