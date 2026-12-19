# Agent self-assessment — a report to itself

Updated at: 2026-12-19T09:22:00.213437+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 347 cycle(s) with decisions in the history; 346 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 4125 (buys: 5, sells: 4, shorts: 5, idle: 4111)
- Ledger rows, not decisions: 1319 (funding: 1200, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 5444 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 10,042.84
- Return: 0.43% | Gain/loss: US$ 42.84
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 40.29
- Cash in USDC: US$ 9,193.97 gross, of which US$ 813.17 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 8,380.80, before buyback fees

## Wins

- 5 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 2 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- Return so far: 0.43%.
- USDC reserve preserved: US$ 8,380.80 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 2 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 141,362.58 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 141,320.81 | fees paid US$ 34.64 + estimated closing US$ 41.77
- Born 2026-12-18T17:57:23.057361+00:00 | age 0.64 day(s) | last cycle 2026-12-19T09:21:49.014609+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 10,041.29 (+0.41%) | vs buy-and-hold -3.15 pp | vs DCA +0.05 pp | fees US$ 1.60 + closing US$ 1.99 | cycles 16, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/30 dias, 0/30 fechados)"
- reversao: net US$ 10,017.17 (+0.17%) | vs buy-and-hold -3.39 pp | vs DCA -0.19 pp | fees US$ 0.40 + closing US$ 0.50 | cycles 16, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 10,082.54 (+0.83%) | vs buy-and-hold -2.73 pp | vs DCA +0.47 pp | fees US$ 3.20 + closing US$ 3.98 | cycles 16, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/30 dias, 0/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold -3.56 pp | vs DCA -0.36 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 16, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,035.62 (+0.36%) | vs buy-and-hold -3.20 pp | vs DCA +0.00 pp | fees US$ 0.60 + closing US$ 0.71 | cycles 16, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,082.59 (+0.83%) | vs buy-and-hold -2.73 pp | vs DCA +0.47 pp | fees US$ 2.50 + closing US$ 2.01 | cycles 16, trades 5, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/30 dias, 1/30 fechados)"
- momentum_top5: net US$ 10,111.00 (+1.11%) | vs buy-and-hold -2.45 pp | vs DCA +0.75 pp | fees US$ 2.40 + closing US$ 3.17 | cycles 16, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,064.78 (+0.65%) | vs buy-and-hold -2.91 pp | vs DCA +0.29 pp | fees US$ 2.43 + closing US$ 2.50 | cycles 16, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,315.79 (+3.16%) | vs buy-and-hold -0.40 pp | vs DCA +2.80 pp | fees US$ 7.51 + closing US$ 9.36 | cycles 16, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold -3.56 pp | vs DCA -0.36 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 16, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,058.24 (+0.58%) | vs buy-and-hold -2.98 pp | vs DCA +0.22 pp | fees US$ 1.60 + closing US$ 1.74 | cycles 16, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 10,120.14 (+1.20%) | vs buy-and-hold -2.36 pp | vs DCA +0.84 pp | fees US$ 3.60 + closing US$ 4.78 | cycles 16, trades 6, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (0.6/30 dias, 0/30 fechados)"
- buy_and_hold (ruler): net US$ 10,356.02 (+3.56%) | fees US$ 8.00 + closing US$ 10.03 | cycles 16, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,035.63 (+0.36%) | fees US$ 0.80 + closing US$ 1.00 | cycles 16, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
