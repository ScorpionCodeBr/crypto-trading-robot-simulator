# Agent self-assessment — a report to itself

Updated at: 2027-01-01T17:03:48.707250+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

HYPOTHESIS UNDER TEST (not a verified relationship): coins with positive momentum, relevant volume and controlled volatility may outperform after costs. Past momentum is an entry filter, not a forecast; forward outcomes must be measured independently. The fee assumptions are the Binance-model fees documented in Config.

## Numbers so far

- Cycles, reconciled: 657 cycle(s) with decisions in the history; 656 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 10325 (buys: 17, sells: 16, shorts: 5, idle: 10287)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 11728 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,876.18
- Return: -1.24% | Gain/loss: US$ -123.82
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
- Negative return so far: -1.24%. The thesis is not paying for itself in this recorded sample. Consult a current, version-matched backtest; this report does not repeat a stale historical result.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 139,245.13 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 139,185.05 | fees paid US$ 123.90 + estimated closing US$ 60.08
- Born 2026-12-18T17:57:23.057361+00:00 | age 13.96 day(s) | last cycle 2027-01-01T17:03:38.039661+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,868.41 (-1.32%) | vs buy-and-hold -1.38 pp | vs DCA -1.12 pp | fees US$ 9.86 + closing US$ 2.21 | cycles 326, trades 25, closed 10, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/30 dias, 10/30 fechados)"
- reversao: net US$ 10,059.48 (+0.59%) | vs buy-and-hold +0.53 pp | vs DCA +0.79 pp | fees US$ 0.40 + closing US$ 0.55 | cycles 326, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.79 (-2.63%) | vs buy-and-hold -2.69 pp | vs DCA -2.43 pp | fees US$ 23.74 + closing US$ 0.00 | cycles 326, trades 30, closed 15, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/30 dias, 15/30 fechados)"
- rompimento_donchian: net US$ 9,933.89 (-0.66%) | vs buy-and-hold -0.72 pp | vs DCA -0.46 pp | fees US$ 7.10 + closing US$ 4.36 | cycles 326, trades 9, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/30 dias, 2/30 fechados)"
- cruzamento_medias: net US$ 9,878.01 (-1.22%) | vs buy-and-hold -1.28 pp | vs DCA -1.02 pp | fees US$ 11.25 + closing US$ 6.07 | cycles 326, trades 19, closed 5, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/30 dias, 5/30 fechados)"
- rsi_reversao: net US$ 10,090.51 (+0.91%) | vs buy-and-hold +0.85 pp | vs DCA +1.11 pp | fees US$ 4.59 + closing US$ 0.77 | cycles 326, trades 9, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/30 dias, 4/30 fechados)"
- momentum_top5: net US$ 9,911.66 (-0.88%) | vs buy-and-hold -0.94 pp | vs DCA -0.68 pp | fees US$ 9.47 + closing US$ 5.21 | cycles 326, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/60 dias, 2/30 fechados)"
- volatilidade_alvo: net US$ 10,168.91 (+1.69%) | vs buy-and-hold +1.63 pp | vs DCA +1.89 pp | fees US$ 2.92 + closing US$ 3.10 | cycles 326, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 9,998.38 (-0.02%) | vs buy-and-hold -0.08 pp | vs DCA +0.18 pp | fees US$ 7.70 + closing US$ 9.40 | cycles 326, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,772.43 (-2.28%) | vs buy-and-hold -2.34 pp | vs DCA -2.08 pp | fees US$ 22.25 + closing US$ 8.89 | cycles 326, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,101.79 (+1.02%) | vs buy-and-hold +0.96 pp | vs DCA +1.22 pp | fees US$ 1.60 + closing US$ 1.78 | cycles 326, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,678.14 (-3.22%) | vs buy-and-hold -3.28 pp | vs DCA -3.02 pp | fees US$ 13.42 + closing US$ 6.15 | cycles 326, trades 23, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.0/30 dias, 7/30 fechados)"
- buy_and_hold (ruler): net US$ 10,006.24 (+0.06%) | fees US$ 8.00 + closing US$ 9.68 | cycles 326, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,980.41 (-0.20%) | fees US$ 1.60 + closing US$ 1.91 | cycles 326, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
