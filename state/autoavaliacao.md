# Agent self-assessment — a report to itself

Updated at: 2027-01-02T05:04:10.212960+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

HYPOTHESIS UNDER TEST (not a verified relationship): coins with positive momentum, relevant volume and controlled volatility may outperform after costs. Past momentum is an entry filter, not a forecast; forward outcomes must be measured independently. The fee assumptions are the Binance-model fees documented in Config.

## Numbers so far

- Cycles, reconciled: 668 cycle(s) with decisions in the history; 667 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 10545 (buys: 17, sells: 17, shorts: 5, idle: 10506)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 11948 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,774.22
- Return: -2.26% | Gain/loss: US$ -225.78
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
- Negative return so far: -2.26%. The thesis is not paying for itself in this recorded sample. Consult a current, version-matched backtest; this report does not repeat a stale historical result.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 136,396.03 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 136,334.25 | fees paid US$ 139.25 + estimated closing US$ 61.78
- Born 2026-12-18T17:57:23.057361+00:00 | age 14.46 day(s) | last cycle 2027-01-02T05:03:59.386761+00:00 | recorded refusals 1
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,768.35 (-2.32%) | vs buy-and-hold +2.17 pp | vs DCA -1.20 pp | fees US$ 10.23 + closing US$ 1.74 | cycles 337, trades 26, closed 11, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 11/30 fechados)"
- reversao: net US$ 10,037.90 (+0.38%) | vs buy-and-hold +4.87 pp | vs DCA +1.50 pp | fees US$ 1.24 + closing US$ 0.62 | cycles 337, trades 3, closed 1, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/90 dias, 1/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.79 (-2.63%) | vs buy-and-hold +1.86 pp | vs DCA -1.51 pp | fees US$ 23.74 + closing US$ 0.00 | cycles 337, trades 30, closed 15, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 15/30 fechados)"
- rompimento_donchian: net US$ 9,729.71 (-2.70%) | vs buy-and-hold +1.79 pp | vs DCA -1.58 pp | fees US$ 8.67 + closing US$ 4.26 | cycles 337, trades 11, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 3/30 fechados)"
- cruzamento_medias: net US$ 9,587.41 (-4.13%) | vs buy-and-hold +0.36 pp | vs DCA -3.01 pp | fees US$ 12.94 + closing US$ 5.12 | cycles 337, trades 22, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 7/30 fechados)"
- rsi_reversao: net US$ 10,037.74 (+0.38%) | vs buy-and-hold +4.87 pp | vs DCA +1.50 pp | fees US$ 7.06 + closing US$ 2.90 | cycles 337, trades 14, closed 5, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 5/30 fechados)"
- momentum_top5: net US$ 9,618.51 (-3.81%) | vs buy-and-hold +0.68 pp | vs DCA -2.69 pp | fees US$ 15.28 + closing US$ 6.44 | cycles 337, trades 13, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/60 dias, 4/30 fechados)"
- volatilidade_alvo: net US$ 10,029.49 (+0.29%) | vs buy-and-hold +4.78 pp | vs DCA +1.41 pp | fees US$ 4.18 + closing US$ 4.23 | cycles 337, trades 3, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/60 dias, 3/6 eventos)"
- paridade_risco: net US$ 9,577.16 (-4.23%) | vs buy-and-hold +0.26 pp | vs DCA -3.11 pp | fees US$ 7.70 + closing US$ 8.97 | cycles 337, trades 21, closed 0, refusals 1 — verdict in the cohort report's own words: "cedo demais (14.5/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,354.19 (-6.46%) | vs buy-and-hold -1.97 pp | vs DCA -5.34 pp | fees US$ 22.25 + closing US$ 8.47 | cycles 337, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,023.23 (+0.23%) | vs buy-and-hold +4.72 pp | vs DCA +1.35 pp | fees US$ 1.60 + closing US$ 1.71 | cycles 337, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,394.71 (-6.05%) | vs buy-and-hold -1.56 pp | vs DCA -4.93 pp | fees US$ 13.96 + closing US$ 5.29 | cycles 337, trades 24, closed 8, refusals 0 — verdict in the cohort report's own words: "cedo demais (14.5/30 dias, 8/30 fechados)"
- buy_and_hold (ruler): net US$ 9,550.84 (-4.49%) | fees US$ 8.00 + closing US$ 9.22 | cycles 337, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,888.22 (-1.12%) | fees US$ 2.40 + closing US$ 2.81 | cycles 337, trades 60, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
