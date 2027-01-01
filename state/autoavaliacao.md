# Agent self-assessment — a report to itself

Updated at: 2027-01-01T07:47:29.362820+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

HYPOTHESIS UNDER TEST (not a verified relationship): coins with positive momentum, relevant volume and controlled volatility may outperform after costs. Past momentum is an entry filter, not a forecast; forward outcomes must be measured independently. The fee assumptions are the Binance-model fees documented in Config.

## Numbers so far

- Cycles, reconciled: 648 cycle(s) with decisions in the history; 647 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 10145 (buys: 17, sells: 16, shorts: 5, idle: 10107)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 11548 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,846.05
- Return: -1.54% | Gain/loss: US$ -153.95
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 54.71
- Cash in USDC: US$ 7,832.76 (no open short, so none of it is sale proceeds owed back)

## Wins

- 17 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 4 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 7,832.76 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 12 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.54%. The thesis is not paying for itself in this recorded sample. Consult a current, version-matched backtest; this report does not repeat a stale historical result.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 138,635.33 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 138,575.87 | fees paid US$ 123.90 + estimated closing US$ 59.46
- Born 2026-12-18T17:57:23.057361+00:00 | age 13.58 day(s) | last cycle 2027-01-01T07:47:18.601423+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,838.63 (-1.61%) | vs buy-and-hold -0.61 pp | vs DCA -1.20 pp | fees US$ 9.86 + closing US$ 2.18 | cycles 317, trades 25, closed 10, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/30 dias, 10/30 fechados)"
- reversao: net US$ 10,038.42 (+0.38%) | vs buy-and-hold +1.38 pp | vs DCA +0.79 pp | fees US$ 0.40 + closing US$ 0.52 | cycles 317, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.79 (-2.63%) | vs buy-and-hold -1.63 pp | vs DCA -2.22 pp | fees US$ 23.74 + closing US$ 0.00 | cycles 317, trades 30, closed 15, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/30 dias, 15/30 fechados)"
- rompimento_donchian: net US$ 9,908.01 (-0.92%) | vs buy-and-hold +0.08 pp | vs DCA -0.51 pp | fees US$ 7.10 + closing US$ 4.33 | cycles 317, trades 9, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/30 dias, 2/30 fechados)"
- cruzamento_medias: net US$ 9,824.28 (-1.76%) | vs buy-and-hold -0.76 pp | vs DCA -1.35 pp | fees US$ 11.25 + closing US$ 6.02 | cycles 317, trades 19, closed 5, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/30 dias, 5/30 fechados)"
- rsi_reversao: net US$ 10,092.64 (+0.93%) | vs buy-and-hold +1.93 pp | vs DCA +1.34 pp | fees US$ 4.59 + closing US$ 0.77 | cycles 317, trades 9, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/30 dias, 4/30 fechados)"
- momentum_top5: net US$ 9,830.30 (-1.70%) | vs buy-and-hold -0.70 pp | vs DCA -1.29 pp | fees US$ 9.47 + closing US$ 5.13 | cycles 317, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/60 dias, 2/30 fechados)"
- volatilidade_alvo: net US$ 10,182.78 (+1.83%) | vs buy-and-hold +2.83 pp | vs DCA +2.24 pp | fees US$ 2.92 + closing US$ 3.11 | cycles 317, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 9,902.09 (-0.98%) | vs buy-and-hold +0.02 pp | vs DCA -0.57 pp | fees US$ 7.70 + closing US$ 9.30 | cycles 317, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,673.89 (-3.26%) | vs buy-and-hold -2.26 pp | vs DCA -2.85 pp | fees US$ 22.25 + closing US$ 8.79 | cycles 317, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,093.08 (+0.93%) | vs buy-and-hold +1.93 pp | vs DCA +1.34 pp | fees US$ 1.60 + closing US$ 1.78 | cycles 317, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,595.46 (-4.05%) | vs buy-and-hold -3.05 pp | vs DCA -3.64 pp | fees US$ 13.42 + closing US$ 6.07 | cycles 317, trades 23, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (13.6/30 dias, 7/30 fechados)"
- buy_and_hold (ruler): net US$ 9,900.20 (-1.00%) | fees US$ 8.00 + closing US$ 9.57 | cycles 317, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,959.30 (-0.41%) | fees US$ 1.60 + closing US$ 1.89 | cycles 317, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
