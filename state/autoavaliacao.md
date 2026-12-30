# Agent self-assessment — a report to itself

Updated at: 2026-12-30T06:19:49.901716+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 600 cycle(s) with decisions in the history; 599 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 9185 (buys: 14, sells: 15, shorts: 5, idle: 9151)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 10588 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,836.74
- Return: -1.63% | Gain/loss: US$ -163.26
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
- Negative return so far: -1.63%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 138,266.72 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 138,207.26 | fees paid US$ 118.48 + estimated closing US$ 59.46
- Born 2026-12-18T17:57:23.057361+00:00 | age 11.52 day(s) | last cycle 2026-12-30T06:19:42.793347+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,838.18 (-1.62%) | vs buy-and-hold -0.42 pp | vs DCA -1.17 pp | fees US$ 8.21 + closing US$ 1.35 | cycles 269, trades 21, closed 9, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/30 dias, 9/30 fechados)"
- reversao: net US$ 10,003.11 (+0.03%) | vs buy-and-hold +1.23 pp | vs DCA +0.48 pp | fees US$ 0.40 + closing US$ 0.49 | cycles 269, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.79 (-2.63%) | vs buy-and-hold -1.43 pp | vs DCA -2.18 pp | fees US$ 23.74 + closing US$ 0.00 | cycles 269, trades 30, closed 15, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/30 dias, 15/30 fechados)"
- rompimento_donchian: net US$ 9,890.86 (-1.09%) | vs buy-and-hold +0.11 pp | vs DCA -0.64 pp | fees US$ 6.30 + closing US$ 3.52 | cycles 269, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/30 dias, 2/30 fechados)"
- cruzamento_medias: net US$ 9,767.12 (-2.33%) | vs buy-and-hold -1.13 pp | vs DCA -1.88 pp | fees US$ 9.49 + closing US$ 7.93 | cycles 269, trades 16, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/30 dias, 2/30 fechados)"
- rsi_reversao: net US$ 10,015.84 (+0.16%) | vs buy-and-hold +1.36 pp | vs DCA +0.61 pp | fees US$ 3.98 + closing US$ 1.42 | cycles 269, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 9,785.69 (-2.14%) | vs buy-and-hold -0.94 pp | vs DCA -1.69 pp | fees US$ 9.47 + closing US$ 5.09 | cycles 269, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/60 dias, 2/30 fechados)"
- volatilidade_alvo: net US$ 10,146.54 (+1.47%) | vs buy-and-hold +2.67 pp | vs DCA +1.92 pp | fees US$ 2.92 + closing US$ 3.08 | cycles 269, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 9,884.96 (-1.15%) | vs buy-and-hold +0.05 pp | vs DCA -0.70 pp | fees US$ 7.70 + closing US$ 9.28 | cycles 269, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,655.10 (-3.45%) | vs buy-and-hold -2.25 pp | vs DCA -3.00 pp | fees US$ 22.25 + closing US$ 8.77 | cycles 269, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,082.19 (+0.82%) | vs buy-and-hold +2.02 pp | vs DCA +1.27 pp | fees US$ 1.60 + closing US$ 1.77 | cycles 269, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,565.30 (-4.35%) | vs buy-and-hold -3.15 pp | vs DCA -3.90 pp | fees US$ 12.82 + closing US$ 5.32 | cycles 269, trades 22, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.5/30 dias, 7/30 fechados)"
- buy_and_hold (ruler): net US$ 9,880.26 (-1.20%) | fees US$ 8.00 + closing US$ 9.55 | cycles 269, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,955.32 (-0.45%) | fees US$ 1.60 + closing US$ 1.89 | cycles 269, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
