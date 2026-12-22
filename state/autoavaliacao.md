# Agent self-assessment — a report to itself

Updated at: 2026-12-22T16:12:58.733953+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 423 cycle(s) with decisions in the history; 422 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 5645 (buys: 12, sells: 9, shorts: 5, idle: 5619)
- Ledger rows, not decisions: 1395 (funding: 1276, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 7040 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,817.33
- Return: -1.83% | Gain/loss: US$ -182.67
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 47.37
- Cash in USDC: US$ 8,316.41 gross, of which US$ 790.49 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 7,525.92, before buyback fees

## Wins

- 12 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 7,525.92 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 6 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.83%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 138,245.68 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 138,201.57 | fees paid US$ 53.09 + estimated closing US$ 44.11
- Born 2026-12-18T17:57:23.057361+00:00 | age 3.93 day(s) | last cycle 2026-12-22T16:12:51.816693+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,789.30 (-2.11%) | vs buy-and-hold +0.91 pp | vs DCA -1.81 pp | fees US$ 5.49 + closing US$ 2.69 | cycles 92, trades 14, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/30 dias, 4/30 fechados)"
- reversao: net US$ 9,953.93 (-0.46%) | vs buy-and-hold +2.56 pp | vs DCA -0.16 pp | fees US$ 0.40 + closing US$ 0.44 | cycles 92, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,610.26 (-3.90%) | vs buy-and-hold -0.88 pp | vs DCA -3.60 pp | fees US$ 10.99 + closing US$ 5.37 | cycles 92, trades 14, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold +3.02 pp | vs DCA +0.30 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 92, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 9,985.43 (-0.15%) | vs buy-and-hold +2.87 pp | vs DCA +0.15 pp | fees US$ 1.80 + closing US$ 2.04 | cycles 92, trades 3, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 9,949.43 (-0.51%) | vs buy-and-hold +2.51 pp | vs DCA -0.21 pp | fees US$ 3.98 + closing US$ 1.35 | cycles 92, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 9,953.29 (-0.47%) | vs buy-and-hold +2.55 pp | vs DCA -0.17 pp | fees US$ 2.40 + closing US$ 3.01 | cycles 92, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 9,977.48 (-0.23%) | vs buy-and-hold +2.79 pp | vs DCA +0.07 pp | fees US$ 2.43 + closing US$ 2.42 | cycles 92, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 9,733.04 (-2.67%) | vs buy-and-hold +0.35 pp | vs DCA -2.37 pp | fees US$ 7.51 + closing US$ 8.77 | cycles 92, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold +3.02 pp | vs DCA +0.30 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 92, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/60 dias, 0/3 eventos)"
- dca_queda: net US$ 9,986.94 (-0.13%) | vs buy-and-hold +2.89 pp | vs DCA +0.17 pp | fees US$ 1.60 + closing US$ 1.67 | cycles 92, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,594.83 (-4.05%) | vs buy-and-hold -1.03 pp | vs DCA -3.75 pp | fees US$ 7.69 + closing US$ 6.04 | cycles 92, trades 13, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (3.9/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 9,697.83 (-3.02%) | fees US$ 8.00 + closing US$ 9.37 | cycles 92, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,969.81 (-0.30%) | fees US$ 0.80 + closing US$ 0.94 | cycles 92, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
