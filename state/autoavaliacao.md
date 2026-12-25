# Agent self-assessment — a report to itself

Updated at: 2026-12-25T08:59:30.075367+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 486 cycle(s) with decisions in the history; 485 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 6905 (buys: 14, sells: 10, shorts: 5, idle: 6876)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 8308 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,932.10
- Return: -0.68% | Gain/loss: US$ -67.90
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
- Negative return so far: -0.68%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 141,168.16 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 141,096.77 | fees paid US$ 88.54 + estimated closing US$ 71.39
- Born 2026-12-18T17:57:23.057361+00:00 | age 6.63 day(s) | last cycle 2026-12-25T08:59:21.858957+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,933.00 (-0.67%) | vs buy-and-hold -3.63 pp | vs DCA -0.97 pp | fees US$ 6.29 + closing US$ 3.70 | cycles 155, trades 16, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/30 dias, 4/30 fechados)"
- reversao: net US$ 9,993.17 (-0.07%) | vs buy-and-hold -3.03 pp | vs DCA -0.37 pp | fees US$ 0.40 + closing US$ 0.48 | cycles 155, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,897.61 (-1.02%) | vs buy-and-hold -3.98 pp | vs DCA -1.32 pp | fees US$ 12.59 + closing US$ 7.40 | cycles 155, trades 16, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,017.59 (+0.18%) | vs buy-and-hold -2.78 pp | vs DCA -0.12 pp | fees US$ 2.40 + closing US$ 2.70 | cycles 155, trades 3, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,194.62 (+1.95%) | vs buy-and-hold -1.01 pp | vs DCA +1.65 pp | fees US$ 7.80 + closing US$ 9.65 | cycles 155, trades 13, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,035.60 (+0.36%) | vs buy-and-hold -2.60 pp | vs DCA +0.06 pp | fees US$ 3.98 + closing US$ 1.44 | cycles 155, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 10,078.46 (+0.78%) | vs buy-and-hold -2.18 pp | vs DCA +0.48 pp | fees US$ 2.40 + closing US$ 3.14 | cycles 155, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,227.50 (+2.27%) | vs buy-and-hold -0.69 pp | vs DCA +1.97 pp | fees US$ 2.43 + closing US$ 2.67 | cycles 155, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,270.53 (+2.71%) | vs buy-and-hold -0.25 pp | vs DCA +2.41 pp | fees US$ 7.51 + closing US$ 9.31 | cycles 155, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,038.16 (+0.38%) | vs buy-and-hold -2.58 pp | vs DCA +0.08 pp | fees US$ 22.25 + closing US$ 9.15 | cycles 155, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,118.90 (+1.19%) | vs buy-and-hold -1.77 pp | vs DCA +0.89 pp | fees US$ 1.60 + closing US$ 1.80 | cycles 155, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,965.61 (-0.34%) | vs buy-and-hold -3.30 pp | vs DCA -0.64 pp | fees US$ 10.09 + closing US$ 8.98 | cycles 155, trades 17, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.6/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 10,296.36 (+2.96%) | fees US$ 8.00 + closing US$ 9.97 | cycles 155, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,029.66 (+0.30%) | fees US$ 0.80 + closing US$ 1.00 | cycles 155, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
