# Agent self-assessment — a report to itself

Updated at: 2027-01-02T04:02:35.903129+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

HYPOTHESIS UNDER TEST (not a verified relationship): coins with positive momentum, relevant volume and controlled volatility may outperform after costs. Past momentum is an entry filter, not a forecast; forward outcomes must be measured independently. The fee assumptions are the Binance-model fees documented in Config.

## Numbers so far

- Cycles, reconciled: 667 cycle(s) with decisions in the history; 666 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 10525 (buys: 17, sells: 17, shorts: 5, idle: 10486)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 11928 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,786.68
- Return: -2.13% | Gain/loss: US$ -213.32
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
- Negative return so far: -2.13%. The thesis is not paying for itself in this recorded sample. Consult a current, version-matched backtest; this report does not repeat a stale historical result.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 136,660.24 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 136,601.24 | fees paid US$ 130.91 + estimated closing US$ 59.00
- Born 2026-12-18T17:57:23.057361+00:00 | age 14.42 day(s) | last cycle 2027-01-02T04:02:27.711752+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,780.68 (-2.19%) | vs buy-and-hold +1.98 pp | vs DCA -1.16 pp | fees US$ 10.23 + closing US$ 1.75 | cycles 336, trades 26, closed 11, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/30 dias, 11/30 fechados)"
- reversao: net US$ 10,040.61 (+0.41%) | vs buy-and-hold +4.58 pp | vs DCA +1.44 pp | fees US$ 1.24 + closing US$ 0.63 | cycles 336, trades 3, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/90 dias, 1/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.79 (-2.63%) | vs buy-and-hold +1.54 pp | vs DCA -1.60 pp | fees US$ 23.74 + closing US$ 0.00 | cycles 336, trades 30, closed 15, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/30 dias, 15/30 fechados)"
- rompimento_donchian: net US$ 9,758.27 (-2.42%) | vs buy-and-hold +1.75 pp | vs DCA -1.39 pp | fees US$ 8.67 + closing US$ 4.29 | cycles 336, trades 11, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/30 dias, 3/30 fechados)"
- cruzamento_medias: net US$ 9,615.76 (-3.84%) | vs buy-and-hold +0.33 pp | vs DCA -2.81 pp | fees US$ 12.94 + closing US$ 5.15 | cycles 336, trades 22, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/30 dias, 7/30 fechados)"
- rsi_reversao: net US$ 10,047.80 (+0.48%) | vs buy-and-hold +4.65 pp | vs DCA +1.51 pp | fees US$ 6.59 + closing US$ 3.64 | cycles 336, trades 13, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/30 dias, 4/30 fechados)"
- momentum_top5: net US$ 9,647.86 (-3.52%) | vs buy-and-hold +0.65 pp | vs DCA -2.49 pp | fees US$ 9.47 + closing US$ 4.95 | cycles 336, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/60 dias, 2/30 fechados)"
- volatilidade_alvo: net US$ 10,047.06 (+0.47%) | vs buy-and-hold +4.64 pp | vs DCA +1.50 pp | fees US$ 2.92 + closing US$ 2.98 | cycles 336, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 9,607.00 (-3.93%) | vs buy-and-hold +0.24 pp | vs DCA -2.90 pp | fees US$ 7.70 + closing US$ 9.00 | cycles 336, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,383.99 (-6.16%) | vs buy-and-hold -1.99 pp | vs DCA -5.13 pp | fees US$ 22.25 + closing US$ 8.50 | cycles 336, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,030.75 (+0.31%) | vs buy-and-hold +4.48 pp | vs DCA +1.34 pp | fees US$ 1.60 + closing US$ 1.71 | cycles 336, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,424.85 (-5.75%) | vs buy-and-hold -1.58 pp | vs DCA -4.72 pp | fees US$ 13.96 + closing US$ 5.32 | cycles 336, trades 24, closed 8, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.4/30 dias, 8/30 fechados)"
- buy_and_hold (ruler): net US$ 9,583.08 (-4.17%) | fees US$ 8.00 + closing US$ 9.25 | cycles 336, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,896.74 (-1.03%) | fees US$ 1.60 + closing US$ 1.83 | cycles 336, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
