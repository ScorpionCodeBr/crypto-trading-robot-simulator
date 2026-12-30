# Agent self-assessment — a report to itself

Updated at: 2026-12-30T16:38:13.804112+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 610 cycle(s) with decisions in the history; 609 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 9385 (buys: 14, sells: 16, shorts: 5, idle: 9350)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 10788 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,851.13
- Return: -1.49% | Gain/loss: US$ -148.87
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 52.91
- Cash in USDC: US$ 9,032.76 (no open short, so none of it is sale proceeds owed back)

## Wins

- 14 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 4 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 9,032.76 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 12 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -1.49%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 138,380.74 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 138,321.18 | fees paid US$ 118.48 + estimated closing US$ 59.56
- Born 2026-12-18T17:57:23.057361+00:00 | age 11.94 day(s) | last cycle 2026-12-30T16:38:06.369347+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,853.19 (-1.47%) | vs buy-and-hold -0.27 pp | vs DCA -1.02 pp | fees US$ 8.21 + closing US$ 1.37 | cycles 279, trades 21, closed 9, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/30 dias, 9/30 fechados)"
- reversao: net US$ 10,014.08 (+0.14%) | vs buy-and-hold +1.34 pp | vs DCA +0.59 pp | fees US$ 0.40 + closing US$ 0.50 | cycles 279, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,736.79 (-2.63%) | vs buy-and-hold -1.43 pp | vs DCA -2.18 pp | fees US$ 23.74 + closing US$ 0.00 | cycles 279, trades 30, closed 15, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/30 dias, 15/30 fechados)"
- rompimento_donchian: net US$ 9,917.99 (-0.82%) | vs buy-and-hold +0.38 pp | vs DCA -0.37 pp | fees US$ 6.30 + closing US$ 3.54 | cycles 279, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/30 dias, 2/30 fechados)"
- cruzamento_medias: net US$ 9,768.44 (-2.32%) | vs buy-and-hold -1.12 pp | vs DCA -1.87 pp | fees US$ 9.49 + closing US$ 7.93 | cycles 279, trades 16, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/30 dias, 2/30 fechados)"
- rsi_reversao: net US$ 10,033.00 (+0.33%) | vs buy-and-hold +1.53 pp | vs DCA +0.78 pp | fees US$ 3.98 + closing US$ 1.44 | cycles 279, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 9,821.15 (-1.79%) | vs buy-and-hold -0.59 pp | vs DCA -1.34 pp | fees US$ 9.47 + closing US$ 5.12 | cycles 279, trades 8, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/60 dias, 2/30 fechados)"
- volatilidade_alvo: net US$ 10,148.66 (+1.49%) | vs buy-and-hold +2.69 pp | vs DCA +1.94 pp | fees US$ 2.92 + closing US$ 3.08 | cycles 279, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/60 dias, 2/6 eventos)"
- paridade_risco: net US$ 9,883.27 (-1.17%) | vs buy-and-hold +0.03 pp | vs DCA -0.72 pp | fees US$ 7.70 + closing US$ 9.28 | cycles 279, trades 21, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/60 dias, 2/8 eventos)"
- caixa_inteligente: net US$ 9,655.25 (-3.45%) | vs buy-and-hold -2.25 pp | vs DCA -3.00 pp | fees US$ 22.25 + closing US$ 8.77 | cycles 279, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,076.44 (+0.76%) | vs buy-and-hold +1.96 pp | vs DCA +1.21 pp | fees US$ 1.60 + closing US$ 1.76 | cycles 279, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,577.20 (-4.23%) | vs buy-and-hold -3.03 pp | vs DCA -3.78 pp | fees US$ 12.82 + closing US$ 5.33 | cycles 279, trades 22, closed 7, refusals 0 — verdict in the cohort report's own words: "cedo demais (11.9/30 dias, 7/30 fechados)"
- buy_and_hold (ruler): net US$ 9,880.37 (-1.20%) | fees US$ 8.00 + closing US$ 9.55 | cycles 279, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,955.35 (-0.45%) | fees US$ 1.60 + closing US$ 1.89 | cycles 279, trades 40, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
