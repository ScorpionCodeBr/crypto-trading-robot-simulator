# Agent self-assessment — a report to itself

Updated at: 2027-01-02T01:59:08.597710+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

HYPOTHESIS UNDER TEST (not a verified relationship): coins with positive momentum, relevant volume and controlled volatility may outperform after costs. Past momentum is an entry filter, not a forecast; forward outcomes must be measured independently. The fee assumptions are the Binance-model fees documented in Config.

## Numbers so far

- Cycles, reconciled: 665 cycle(s) with decisions in the history; 664 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 10485 (buys: 17, sells: 17, shorts: 5, idle: 10446)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 11888 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,794.34
- Return: -2.06% | Gain/loss: US$ -205.66
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 55.26
- Cash in USDC: US$ 8,199.82 (no open short, so none of it is sale proceeds owed back)

## Wins

- 17 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 4 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 8,199.82 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 13 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -2.06%. The thesis is not paying for itself in this recorded sample. Consult a current, version-matched backtest; this report does not repeat a stale historical result.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 136,814.24 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 136,754.83 | fees paid US$ 130.91 + estimated closing US$ 59.41
- Born 2026-12-18T17:57:23.057361+00:00 | age 14.33 day(s) | last cycle 2027-01-02T01:58:57.903097+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,788.15 (-2.12%) | vs buy-and-hold +1.85 pp | vs DCA -1.13 pp | fees US$ 10.23 + closing US$ 1.76 | cycles 334, trades 26, closed 11, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/30 dias, 11/30 fechados)"
- reversao: net US$ 10,043.33 (+0.43%) | vs buy-and-hold +4.40 pp | vs DCA +1.42 pp | fees US$ 1.24 + closing US$ 0.63 | cycles 334, trades 3, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/90 dias, 1/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.79 (-2.63%) | vs buy-and-hold +1.34 pp | vs DCA -1.64 pp | fees US$ 23.74 + closing US$ 0.00 | cycles 334, trades 30, closed 15, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/30 dias, 15/30 fechados)"
- rompimento_donchian: net US$ 9,773.27 (-2.27%) | vs buy-and-hold +1.70 pp | vs DCA -1.28 pp | fees US$ 8.67 + closing US$ 4.30 | cycles 334, trades 11, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/30 dias, 3/30 fechados)"
- cruzamento_medias: net US$ 9,630.33 (-3.70%) | vs buy-and-hold +0.27 pp | vs DCA -2.71 pp | fees US$ 12.94 + closing US$ 5.16 | cycles 334, trades 22, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/30 dias, 7/30 fechados)"
- rsi_reversao: net US$ 10,057.61 (+0.58%) | vs buy-and-hold +4.55 pp | vs DCA +1.57 pp | fees US$ 6.59 + closing US$ 3.73 | cycles 334, trades 13, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/30 dias, 4/30 fechados)"
- momentum_top5: net US$ 9,675.57 (-3.24%) | vs buy-and-hold +0.73 pp | vs DCA -2.25 pp | fees US$ 9.47 + closing US$ 4.98 | cycles 334, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/60 dias, 2/30 fechados)"
- volatilidade_alvo: net US$ 10,045.02 (+0.45%) | vs buy-and-hold +4.42 pp | vs DCA +1.44 pp | fees US$ 2.92 + closing US$ 2.98 | cycles 334, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 9,627.12 (-3.73%) | vs buy-and-hold +0.24 pp | vs DCA -2.74 pp | fees US$ 7.70 + closing US$ 9.07 | cycles 334, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,402.71 (-5.97%) | vs buy-and-hold -2.00 pp | vs DCA -4.98 pp | fees US$ 22.25 + closing US$ 8.57 | cycles 334, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,033.13 (+0.33%) | vs buy-and-hold +4.30 pp | vs DCA +1.32 pp | fees US$ 1.60 + closing US$ 1.72 | cycles 334, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,437.56 (-5.62%) | vs buy-and-hold -1.65 pp | vs DCA -4.63 pp | fees US$ 13.96 + closing US$ 5.33 | cycles 334, trades 24, closed 8, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.3/30 dias, 8/30 fechados)"
- buy_and_hold (ruler): net US$ 9,603.48 (-3.97%) | fees US$ 8.00 + closing US$ 9.33 | cycles 334, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,900.76 (-0.99%) | fees US$ 1.60 + closing US$ 1.85 | cycles 334, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
