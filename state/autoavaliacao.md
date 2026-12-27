# Agent self-assessment — a report to itself

Updated at: 2026-12-27T19:39:25.490197+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 543 cycle(s) with decisions in the history; 542 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 8045 (buys: 14, sells: 13, shorts: 5, idle: 8013)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 9448 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,893.62
- Return: -1.06% | Gain/loss: US$ -106.38
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 51.14
- Cash in USDC: US$ 7,854.43 (no open short, so none of it is sale proceeds owed back)

## Wins

- 14 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 7,854.43 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 10 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.06%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 140,170.27 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 140,101.24 | fees paid US$ 105.17 + estimated closing US$ 69.03
- Born 2026-12-18T17:57:23.057361+00:00 | age 9.07 day(s) | last cycle 2026-12-27T19:39:15.567775+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,895.93 (-1.04%) | vs buy-and-hold -2.32 pp | vs DCA -1.08 pp | fees US$ 7.44 + closing US$ 2.25 | cycles 212, trades 19, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/30 dias, 7/30 fechados)"
- reversao: net US$ 9,984.61 (-0.15%) | vs buy-and-hold -1.43 pp | vs DCA -0.19 pp | fees US$ 0.40 + closing US$ 0.47 | cycles 212, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,766.76 (-2.33%) | vs buy-and-hold -3.61 pp | vs DCA -2.37 pp | fees US$ 18.97 + closing US$ 0.00 | cycles 212, trades 24, closed 12, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/30 dias, 12/30 fechados)"
- rompimento_donchian: net US$ 10,017.18 (+0.17%) | vs buy-and-hold -1.11 pp | vs DCA +0.13 pp | fees US$ 4.00 + closing US$ 4.35 | cycles 212, trades 5, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,041.84 (+0.42%) | vs buy-and-hold -0.86 pp | vs DCA +0.38 pp | fees US$ 7.80 + closing US$ 9.50 | cycles 212, trades 13, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,005.82 (+0.06%) | vs buy-and-hold -1.22 pp | vs DCA +0.02 pp | fees US$ 3.98 + closing US$ 1.41 | cycles 212, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 10,065.12 (+0.65%) | vs buy-and-hold -0.63 pp | vs DCA +0.61 pp | fees US$ 8.42 + closing US$ 6.97 | cycles 212, trades 7, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/60 dias, 1/30 fechados)"
- volatilidade_alvo: net US$ 10,233.17 (+2.33%) | vs buy-and-hold +1.05 pp | vs DCA +2.29 pp | fees US$ 2.92 + closing US$ 3.17 | cycles 212, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 10,113.33 (+1.13%) | vs buy-and-hold -0.15 pp | vs DCA +1.09 pp | fees US$ 7.70 + closing US$ 9.51 | cycles 212, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,880.63 (-1.19%) | vs buy-and-hold -2.47 pp | vs DCA -1.23 pp | fees US$ 22.25 + closing US$ 9.00 | cycles 212, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,117.57 (+1.18%) | vs buy-and-hold -0.10 pp | vs DCA +1.14 pp | fees US$ 1.60 + closing US$ 1.80 | cycles 212, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,847.21 (-1.53%) | vs buy-and-hold -2.81 pp | vs DCA -1.57 pp | fees US$ 10.09 + closing US$ 8.86 | cycles 212, trades 17, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (9.1/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 10,127.95 (+1.28%) | fees US$ 8.00 + closing US$ 9.80 | cycles 212, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,004.12 (+0.04%) | fees US$ 1.60 + closing US$ 1.94 | cycles 212, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
