# Agent self-assessment — a report to itself

Updated at: 2026-12-29T19:00:07.572071+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 589 cycle(s) with decisions in the history; 588 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 8965 (buys: 14, sells: 15, shorts: 5, idle: 8931)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 10368 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,816.54
- Return: -1.83% | Gain/loss: US$ -183.46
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
- Negative return so far: -1.83%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 137,487.90 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 137,422.12 | fees paid US$ 112.65 + estimated closing US$ 65.78
- Born 2026-12-18T17:57:23.057361+00:00 | age 11.04 day(s) | last cycle 2026-12-29T18:59:59.412795+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,817.97 (-1.82%) | vs buy-and-hold +0.55 pp | vs DCA -1.14 pp | fees US$ 8.21 + closing US$ 1.33 | cycles 258, trades 21, closed 9, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/30 dias, 9/30 fechados)"
- reversao: net US$ 9,989.91 (-0.10%) | vs buy-and-hold +2.27 pp | vs DCA +0.58 pp | fees US$ 0.40 + closing US$ 0.48 | cycles 258, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.03 (-2.64%) | vs buy-and-hold -0.27 pp | vs DCA -1.96 pp | fees US$ 21.37 + closing US$ 2.60 | cycles 258, trades 27, closed 12, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/30 dias, 12/30 fechados)"
- rompimento_donchian: net US$ 9,843.72 (-1.56%) | vs buy-and-hold +0.81 pp | vs DCA -0.88 pp | fees US$ 5.56 + closing US$ 4.26 | cycles 258, trades 7, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/30 dias, 1/30 fechados)"
- cruzamento_medias: net US$ 9,663.52 (-3.36%) | vs buy-and-hold -0.99 pp | vs DCA -2.68 pp | fees US$ 9.49 + closing US$ 7.91 | cycles 258, trades 16, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/30 dias, 2/30 fechados)"
- rsi_reversao: net US$ 9,995.09 (-0.05%) | vs buy-and-hold +2.32 pp | vs DCA +0.63 pp | fees US$ 3.98 + closing US$ 1.40 | cycles 258, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 9,714.07 (-2.86%) | vs buy-and-hold -0.49 pp | vs DCA -2.18 pp | fees US$ 8.42 + closing US$ 6.62 | cycles 258, trades 7, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/60 dias, 1/30 fechados)"
- volatilidade_alvo: net US$ 10,094.25 (+0.94%) | vs buy-and-hold +3.31 pp | vs DCA +1.62 pp | fees US$ 2.92 + closing US$ 3.03 | cycles 258, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 9,777.77 (-2.22%) | vs buy-and-hold +0.15 pp | vs DCA -1.54 pp | fees US$ 7.70 + closing US$ 9.22 | cycles 258, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,547.07 (-4.53%) | vs buy-and-hold -2.16 pp | vs DCA -3.85 pp | fees US$ 22.25 + closing US$ 8.72 | cycles 258, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,052.55 (+0.53%) | vs buy-and-hold +2.90 pp | vs DCA +1.21 pp | fees US$ 1.60 + closing US$ 1.74 | cycles 258, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,495.23 (-5.05%) | vs buy-and-hold -2.68 pp | vs DCA -4.37 pp | fees US$ 11.15 + closing US$ 7.10 | cycles 258, trades 19, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.0/30 dias, 4/30 fechados)"
- buy_and_hold (ruler): net US$ 9,762.83 (-2.37%) | fees US$ 8.00 + closing US$ 9.49 | cycles 258, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,932.11 (-0.68%) | fees US$ 1.60 + closing US$ 1.88 | cycles 258, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
