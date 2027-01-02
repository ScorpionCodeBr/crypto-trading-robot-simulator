# Agent self-assessment — a report to itself

Updated at: 2027-01-02T06:06:00.795347+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

HYPOTHESIS UNDER TEST (not a verified relationship): coins with positive momentum, relevant volume and controlled volatility may outperform after costs. Past momentum is an entry filter, not a forecast; forward outcomes must be measured independently. The fee assumptions are the Binance-model fees documented in Config.

## Numbers so far

- Cycles, reconciled: 669 cycle(s) with decisions in the history; 668 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 10565 (buys: 17, sells: 17, shorts: 5, idle: 10526)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 11968 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,760.96
- Return: -2.39% | Gain/loss: US$ -239.04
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
- Negative return so far: -2.39%. The thesis is not paying for itself in this recorded sample. Consult a current, version-matched backtest; this report does not repeat a stale historical result.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 136,138.78 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 136,076.59 | fees paid US$ 139.25 + estimated closing US$ 62.19
- Born 2026-12-18T17:57:23.057361+00:00 | age 14.51 day(s) | last cycle 2027-01-02T06:05:48.621147+00:00 | recorded refusals 1
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,755.19 (-2.45%) | vs buy-and-hold +2.37 pp | vs DCA -1.23 pp | fees US$ 10.23 + closing US$ 1.73 | cycles 338, trades 26, closed 11, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 11/30 fechados)"
- reversao: net US$ 10,036.54 (+0.37%) | vs buy-and-hold +5.19 pp | vs DCA +1.59 pp | fees US$ 1.24 + closing US$ 0.62 | cycles 338, trades 3, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/90 dias, 1/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.79 (-2.63%) | vs buy-and-hold +2.19 pp | vs DCA -1.41 pp | fees US$ 23.74 + closing US$ 0.00 | cycles 338, trades 30, closed 15, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 15/30 fechados)"
- rompimento_donchian: net US$ 9,702.18 (-2.98%) | vs buy-and-hold +1.84 pp | vs DCA -1.76 pp | fees US$ 8.67 + closing US$ 4.23 | cycles 338, trades 11, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 3/30 fechados)"
- cruzamento_medias: net US$ 9,562.41 (-4.38%) | vs buy-and-hold +0.44 pp | vs DCA -3.16 pp | fees US$ 12.94 + closing US$ 5.09 | cycles 338, trades 22, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 7/30 fechados)"
- rsi_reversao: net US$ 10,030.41 (+0.30%) | vs buy-and-hold +5.12 pp | vs DCA +1.52 pp | fees US$ 7.06 + closing US$ 2.89 | cycles 338, trades 14, closed 5, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 5/30 fechados)"
- momentum_top5: net US$ 9,577.22 (-4.23%) | vs buy-and-hold +0.59 pp | vs DCA -3.01 pp | fees US$ 15.28 + closing US$ 6.40 | cycles 338, trades 13, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/60 dias, 4/30 fechados)"
- volatilidade_alvo: net US$ 10,022.95 (+0.23%) | vs buy-and-hold +5.05 pp | vs DCA +1.45 pp | fees US$ 4.18 + closing US$ 4.22 | cycles 338, trades 3, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/60 dias, 3/6 eventos)"
- paridade_risco: net US$ 9,546.01 (-4.54%) | vs buy-and-hold +0.28 pp | vs DCA -3.32 pp | fees US$ 7.70 + closing US$ 9.16 | cycles 338, trades 21, closed 0, refusals 1 — verdict in the cohort report's own words: "cedo demais (14.5/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,323.25 (-6.77%) | vs buy-and-hold -1.95 pp | vs DCA -5.55 pp | fees US$ 22.25 + closing US$ 8.63 | cycles 338, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,020.11 (+0.20%) | vs buy-and-hold +5.02 pp | vs DCA +1.42 pp | fees US$ 1.60 + closing US$ 1.70 | cycles 338, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,367.48 (-6.33%) | vs buy-and-hold -1.51 pp | vs DCA -5.11 pp | fees US$ 13.96 + closing US$ 5.26 | cycles 338, trades 24, closed 8, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 8/30 fechados)"
- buy_and_hold (ruler): net US$ 9,517.81 (-4.82%) | fees US$ 8.00 + closing US$ 9.40 | cycles 338, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,878.24 (-1.22%) | fees US$ 2.40 + closing US$ 2.86 | cycles 338, trades 60, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
