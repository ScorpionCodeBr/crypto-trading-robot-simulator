# Agent self-assessment — a report to itself

Updated at: 2026-12-29T06:39:04.802841+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 577 cycle(s) with decisions in the history; 576 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 8725 (buys: 14, sells: 15, shorts: 5, idle: 8691)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 10128 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,843.18
- Return: -1.57% | Gain/loss: US$ -156.82
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 52.25
- Cash in USDC: US$ 8,593.75 (no open short, so none of it is sale proceeds owed back)

## Wins

- 14 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 8,593.75 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 12 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.57%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 138,669.44 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 138,601.01 | fees paid US$ 112.12 + estimated closing US$ 68.43
- Born 2026-12-18T17:57:23.057361+00:00 | age 10.53 day(s) | last cycle 2026-12-29T06:38:54.750448+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,844.59 (-1.55%) | vs buy-and-hold -0.70 pp | vs DCA -1.17 pp | fees US$ 8.21 + closing US$ 1.36 | cycles 246, trades 21, closed 9, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/30 dias, 9/30 fechados)"
- reversao: net US$ 9,981.86 (-0.18%) | vs buy-and-hold +0.67 pp | vs DCA +0.20 pp | fees US$ 0.40 + closing US$ 0.47 | cycles 246, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,787.50 (-2.12%) | vs buy-and-hold -1.27 pp | vs DCA -1.74 pp | fees US$ 21.37 + closing US$ 2.65 | cycles 246, trades 27, closed 12, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/30 dias, 12/30 fechados)"
- rompimento_donchian: net US$ 9,924.30 (-0.76%) | vs buy-and-hold +0.09 pp | vs DCA -0.38 pp | fees US$ 5.56 + closing US$ 4.34 | cycles 246, trades 7, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/30 dias, 1/30 fechados)"
- cruzamento_medias: net US$ 9,837.91 (-1.62%) | vs buy-and-hold -0.77 pp | vs DCA -1.24 pp | fees US$ 8.96 + closing US$ 8.80 | cycles 246, trades 15, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/30 dias, 1/30 fechados)"
- rsi_reversao: net US$ 9,983.78 (-0.16%) | vs buy-and-hold +0.69 pp | vs DCA +0.22 pp | fees US$ 3.98 + closing US$ 1.65 | cycles 246, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 9,891.41 (-1.09%) | vs buy-and-hold -0.24 pp | vs DCA -0.71 pp | fees US$ 8.42 + closing US$ 6.80 | cycles 246, trades 7, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/60 dias, 1/30 fechados)"
- volatilidade_alvo: net US$ 10,160.58 (+1.61%) | vs buy-and-hold +2.46 pp | vs DCA +1.99 pp | fees US$ 2.92 + closing US$ 3.09 | cycles 246, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 9,914.84 (-0.85%) | vs buy-and-hold +0.00 pp | vs DCA -0.47 pp | fees US$ 7.70 + closing US$ 9.53 | cycles 246, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,685.14 (-3.15%) | vs buy-and-hold -2.30 pp | vs DCA -2.77 pp | fees US$ 22.25 + closing US$ 9.00 | cycles 246, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,084.61 (+0.85%) | vs buy-and-hold +1.70 pp | vs DCA +1.23 pp | fees US$ 1.60 + closing US$ 1.77 | cycles 246, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,627.29 (-3.73%) | vs buy-and-hold -2.88 pp | vs DCA -3.35 pp | fees US$ 11.15 + closing US$ 7.23 | cycles 246, trades 19, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (10.5/30 dias, 4/30 fechados)"
- buy_and_hold (ruler): net US$ 9,915.18 (-0.85%) | fees US$ 8.00 + closing US$ 9.80 | cycles 246, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,962.02 (-0.38%) | fees US$ 1.60 + closing US$ 1.94 | cycles 246, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
