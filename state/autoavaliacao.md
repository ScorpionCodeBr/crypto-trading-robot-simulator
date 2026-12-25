# Agent self-assessment — a report to itself

Updated at: 2026-12-25T10:01:17.743180+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 487 cycle(s) with decisions in the history; 486 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 6925 (buys: 14, sells: 10, shorts: 5, idle: 6896)
- Ledger rows, not decisions: 1403 (funding: 1284, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 8328 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,931.61
- Return: -0.68% | Gain/loss: US$ -68.39
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 49.39
- Cash in USDC: US$ 6,696.74 (no open short, so none of it is sale proceeds owed back)

## Wins

- 14 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 6,696.74 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 7 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -0.68%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 141,220.04 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 141,148.58 | fees paid US$ 88.54 + estimated closing US$ 71.46
- Born 2026-12-18T17:57:23.057361+00:00 | age 6.67 day(s) | last cycle 2026-12-25T10:01:07.582525+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,932.40 (-0.68%) | vs buy-and-hold -3.73 pp | vs DCA -0.99 pp | fees US$ 6.29 + closing US$ 3.70 | cycles 156, trades 16, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/30 dias, 4/30 fechados)"
- reversao: net US$ 9,991.11 (-0.09%) | vs buy-and-hold -3.14 pp | vs DCA -0.40 pp | fees US$ 0.40 + closing US$ 0.48 | cycles 156, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,896.41 (-1.04%) | vs buy-and-hold -4.09 pp | vs DCA -1.35 pp | fees US$ 12.59 + closing US$ 7.40 | cycles 156, trades 16, closed 4, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/30 dias, 4/30 fechados)"
- rompimento_donchian: net US$ 10,018.54 (+0.19%) | vs buy-and-hold -2.86 pp | vs DCA -0.12 pp | fees US$ 2.40 + closing US$ 2.70 | cycles 156, trades 3, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,202.38 (+2.02%) | vs buy-and-hold -1.03 pp | vs DCA +1.71 pp | fees US$ 7.80 + closing US$ 9.66 | cycles 156, trades 13, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,031.19 (+0.31%) | vs buy-and-hold -2.74 pp | vs DCA +0.00 pp | fees US$ 3.98 + closing US$ 1.44 | cycles 156, trades 8, closed 3, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/30 dias, 3/30 fechados)"
- momentum_top5: net US$ 10,074.81 (+0.75%) | vs buy-and-hold -2.30 pp | vs DCA +0.44 pp | fees US$ 2.40 + closing US$ 3.14 | cycles 156, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 10,245.08 (+2.45%) | vs buy-and-hold -0.60 pp | vs DCA +2.14 pp | fees US$ 2.43 + closing US$ 2.68 | cycles 156, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 10,278.32 (+2.78%) | vs buy-and-hold -0.27 pp | vs DCA +2.47 pp | fees US$ 7.51 + closing US$ 9.32 | cycles 156, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,046.05 (+0.46%) | vs buy-and-hold -2.59 pp | vs DCA +0.15 pp | fees US$ 22.25 + closing US$ 9.16 | cycles 156, trades 60, closed 20, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/60 dias, 3/3 eventos)"
- dca_queda: net US$ 10,123.92 (+1.24%) | vs buy-and-hold -1.81 pp | vs DCA +0.93 pp | fees US$ 1.60 + closing US$ 1.81 | cycles 156, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,972.93 (-0.27%) | vs buy-and-hold -3.32 pp | vs DCA -0.58 pp | fees US$ 10.09 + closing US$ 8.99 | cycles 156, trades 17, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (6.7/30 dias, 2/30 fechados)"
- buy_and_hold (ruler): net US$ 10,304.92 (+3.05%) | fees US$ 8.00 + closing US$ 9.98 | cycles 156, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 10,030.52 (+0.31%) | fees US$ 0.80 + closing US$ 1.00 | cycles 156, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
