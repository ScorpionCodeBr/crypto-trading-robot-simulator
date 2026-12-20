# Agent self-assessment — a report to itself

Updated at: 2026-12-20T10:00:58.406719+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 371 cycle(s) with decisions in the history; 370 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 4605 (buys: 11, sells: 4, shorts: 5, idle: 4585)
- Ledger rows, not decisions: 1343 (funding: 1224, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 5948 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 10,016.47
- Return: 0.16% | Gain/loss: US$ 16.47
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 43.89
- Cash in USDC: US$ 6,794.20 gross, of which US$ 807.28 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 5,986.92, before buyback fees

## Wins

- 11 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 2 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- Return so far: 0.16%.
- USDC reserve preserved: US$ 5,986.92 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 2 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 140,728.47 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 140,675.71 | fees paid US$ 45.17 + estimated closing US$ 52.76
- Born 2026-12-18T17:57:23.057361+00:00 | age 1.67 day(s) | last cycle 2026-12-20T10:00:48.842666+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 10,005.60 (+0.06%) | vs buy-and-hold -2.00 pp | vs DCA -0.15 pp | fees US$ 4.00 + closing US$ 4.95 | cycles 40, trades 10, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/30 dias, 0/30 fechados)"
- reversao: net US$ 10,007.23 (+0.07%) | vs buy-and-hold -1.99 pp | vs DCA -0.14 pp | fees US$ 0.40 + closing US$ 0.49 | cycles 40, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 10,033.57 (+0.34%) | vs buy-and-hold -1.72 pp | vs DCA +0.13 pp | fees US$ 7.20 + closing US$ 9.02 | cycles 40, trades 9, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/30 dias, 0/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold -2.06 pp | vs DCA -0.21 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 40, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,019.14 (+0.19%) | vs buy-and-hold -1.87 pp | vs DCA -0.02 pp | fees US$ 1.20 + closing US$ 1.40 | cycles 40, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,051.84 (+0.52%) | vs buy-and-hold -1.54 pp | vs DCA +0.31 pp | fees US$ 3.03 + closing US$ 1.40 | cycles 40, trades 6, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/30 dias, 2/30 fechados)"
- momentum_top5: net US$ 10,049.34 (+0.49%) | vs buy-and-hold -1.57 pp | vs DCA +0.28 pp | fees US$ 2.40 + closing US$ 3.11 | cycles 40, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,035.75 (+0.36%) | vs buy-and-hold -1.70 pp | vs DCA +0.15 pp | fees US$ 2.43 + closing US$ 2.47 | cycles 40, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,181.67 (+1.82%) | vs buy-and-hold -0.24 pp | vs DCA +1.61 pp | fees US$ 7.51 + closing US$ 9.22 | cycles 40, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold -2.06 pp | vs DCA -0.21 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 40, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,041.61 (+0.42%) | vs buy-and-hold -1.64 pp | vs DCA +0.21 pp | fees US$ 1.60 + closing US$ 1.72 | cycles 40, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 10,022.80 (+0.23%) | vs buy-and-hold -1.83 pp | vs DCA +0.02 pp | fees US$ 6.60 + closing US$ 8.11 | cycles 40, trades 11, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (1.7/30 dias, 0/30 fechados)"
- buy_and_hold (ruler): net US$ 10,206.49 (+2.06%) | fees US$ 8.00 + closing US$ 9.88 | cycles 40, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,020.67 (+0.21%) | fees US$ 0.80 + closing US$ 0.99 | cycles 40, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
