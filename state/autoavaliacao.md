# Agent self-assessment — a report to itself

Updated at: 2027-01-02T15:22:05.424345+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

HYPOTHESIS UNDER TEST (not a verified relationship): coins with positive momentum, relevant volume and controlled volatility may outperform after costs. Past momentum is an entry filter, not a forecast; forward outcomes must be measured independently. The fee assumptions are the Binance-model fees documented in Config.

## Numbers so far

- Cycles, reconciled: 678 cycle(s) with decisions in the history; 677 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 10745 (buys: 17, sells: 17, shorts: 5, idle: 10706)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 12148 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,744.26
- Return: -2.56% | Gain/loss: US$ -255.74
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
- Negative return so far: -2.56%. The thesis is not paying for itself in this recorded sample. Consult a current, version-matched backtest; this report does not repeat a stale historical result.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 135,661.09 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 135,599.79 | fees paid US$ 139.25 + estimated closing US$ 61.30
- Born 2026-12-18T17:57:23.057361+00:00 | age 14.89 day(s) | last cycle 2027-01-02T15:22:02.249738+00:00 | recorded refusals 1
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,738.92 (-2.61%) | vs buy-and-hold +2.81 pp | vs DCA -1.21 pp | fees US$ 10.23 + closing US$ 1.71 | cycles 347, trades 26, closed 11, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.9/30 dias, 11/30 fechados)"
- reversao: net US$ 10,034.28 (+0.34%) | vs buy-and-hold +5.76 pp | vs DCA +1.74 pp | fees US$ 1.24 + closing US$ 0.62 | cycles 347, trades 3, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.9/90 dias, 1/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.79 (-2.63%) | vs buy-and-hold +2.79 pp | vs DCA -1.23 pp | fees US$ 23.74 + closing US$ 0.00 | cycles 347, trades 30, closed 15, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.9/30 dias, 15/30 fechados)"
- rompimento_donchian: net US$ 9,663.68 (-3.36%) | vs buy-and-hold +2.06 pp | vs DCA -1.96 pp | fees US$ 8.67 + closing US$ 4.19 | cycles 347, trades 11, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.9/30 dias, 3/30 fechados)"
- cruzamento_medias: net US$ 9,512.30 (-4.88%) | vs buy-and-hold +0.54 pp | vs DCA -3.48 pp | fees US$ 12.94 + closing US$ 5.04 | cycles 347, trades 22, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.9/30 dias, 7/30 fechados)"
- rsi_reversao: net US$ 10,012.83 (+0.13%) | vs buy-and-hold +5.55 pp | vs DCA +1.53 pp | fees US$ 7.06 + closing US$ 2.96 | cycles 347, trades 14, closed 5, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.9/30 dias, 5/30 fechados)"
- momentum_top5: net US$ 9,496.35 (-5.04%) | vs buy-and-hold +0.38 pp | vs DCA -3.64 pp | fees US$ 15.28 + closing US$ 6.32 | cycles 347, trades 13, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.9/60 dias, 4/30 fechados)"
- volatilidade_alvo: net US$ 9,998.64 (-0.01%) | vs buy-and-hold +5.41 pp | vs DCA +1.39 pp | fees US$ 4.18 + closing US$ 4.20 | cycles 347, trades 3, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.9/60 dias, 3/6 eventos)"
- paridade_risco: net US$ 9,495.06 (-5.05%) | vs buy-and-hold +0.37 pp | vs DCA -3.65 pp | fees US$ 7.70 + closing US$ 8.93 | cycles 347, trades 21, closed 0, refusals 1 — verdict in the cohort report's own words: "cedo demais (14.9/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,268.92 (-7.31%) | vs buy-and-hold -1.89 pp | vs DCA -5.91 pp | fees US$ 22.25 + closing US$ 8.44 | cycles 347, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.9/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,003.14 (+0.03%) | vs buy-and-hold +5.45 pp | vs DCA +1.43 pp | fees US$ 1.60 + closing US$ 1.69 | cycles 347, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.9/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,321.23 (-6.79%) | vs buy-and-hold -1.37 pp | vs DCA -5.39 pp | fees US$ 13.96 + closing US$ 5.22 | cycles 347, trades 24, closed 8, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.9/30 dias, 8/30 fechados)"
- buy_and_hold (ruler): net US$ 9,457.54 (-5.42%) | fees US$ 8.00 + closing US$ 9.18 | cycles 347, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,860.11 (-1.40%) | fees US$ 2.40 + closing US$ 2.80 | cycles 347, trades 60, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
