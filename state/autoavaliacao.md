# Agent self-assessment — a report to itself

Updated at: 2026-12-21T08:20:35.719849+00:00
Fictitious money. Not investment advice.

## The thesis I am testing

Coins in an uptrend, with positive momentum, relevant volume and controlled volatility tend to keep rising in the short term, enough to pay the Binance-model fees (long: 0.1% taker + 0.05% slippage; short: 0.05% taker + 0.05% slippage).

## Numbers so far

- Cycles, reconciled: 392 cycle(s) with decisions in the history; 391 evolution row(s); 1 cycle(s) ran with no evolution row recorded (2026-12-06T05:55:52.890823+00:00)
- Decisions: 5025 (buys: 12, sells: 5, shorts: 5, idle: 5003)
- Ledger rows, not decisions: 1364 (funding: 1245, funding_correcao: 119) -- funding and corrections the cycle wrote; decisions + ledger = 6389 history rows
- Initial capital: US$ 10,000.00 | Total value: US$ 9,938.39
- Return: -0.62% | Gain/loss: US$ -61.61
- ⚠️ Short P&L in this result is provisional — funding term only partly measured (gate P0.3, PORTAO.md): funding before 2026-12-16 was charged as zero live (the Binance futures endpoint is region-blocked from the cloud runner) and is re-measured from settled OKX proxy rates where the position is reconstructable, in auditable correction rows; since then an OKX proxy rate is measured and applied every cycle, but it is not yet verified (needs >= 7 consecutive covered live days; settled-data backfill never advances that clock), and new shorts are suspended until verification.
- Accumulated fees (fictitious): US$ 45.15
- Cash in USDC: US$ 6,834.37 gross, of which US$ 793.53 is owed to buy back 1 open short(s) at the last recorded cycle prices (sale proceeds at entry: US$ 791.60); free cash US$ 6,040.84, before buyback fees

## Wins

- 12 buy(s) opened under the thesis rules in force at the time; the score and reason of each are in the history.
- 5 short(s) opened only on a weak score with negative 7-day momentum, no leverage.
- 3 sell(s) by take-profit — the target gain was reached. See the reasons in the history.
- USDC reserve preserved: US$ 6,040.84 of free cash (minimum 20% of capital; short sale proceeds owed back are not counted).

## Mistakes

- 2 sell(s) — each is a thesis that broke (score fell or stop). See the reasons in the history.
- Negative return so far: -0.62%. The thesis is not paying for itself yet; the real 90-day backtest also lost 48.35%.

## Lesson from this cycle

- If the return is negative and the sales are by stop, hypothesis H2 (momentum predicts gains) may be failing in this market.
- If I have been idle for many cycles, the buy score cutoff may be too high — or the market is weak and staying in USDC is the right call.
- The full thesis, with hypotheses and historical mistakes, is in RELATORIO_TESE.md. This file is just a snapshot of the moment.

## Simulated robot cohort (separate sample, read-only)

A new, dated sample beside the live one (ROBOT_COHORT.md): it is not P1 or P2, it does not close R02, it proves no thesis and it does not speed up the calendar. No model has proven anything yet. Fictitious money only.

- COHORT TOTAL VALUE (fictitious): US$ 139,641.61 of US$ 140,000.00 in 14 wallets (14 with cycles) | net if everything closed now US$ 139,588.98 | fees paid US$ 45.97 + estimated closing US$ 52.63
- Born 2026-12-18T17:57:23.057361+00:00 | age 2.6 day(s) | last cycle 2026-12-21T08:20:24.714086+00:00 | recorded refusals 0
- All together, in pre-registration order (not a ranking, no promotion suggested, first place never appears alone). The cohort report's own multiple-comparison account: "12 teses na mesma janela: se cada uma tivesse 5% de chance de passar por acaso, a chance de pelo menos uma passar por acaso é 1 - 0,95^12 = 46,0% (Bonferroni honesto por tese: 0,05/12 = 0,004). Elas não são independentes -- famílias de tendência e de reversão andam juntas -- então vencedoras em bloco são um fato de regime, não confirmações. O 1º lugar nunca aparece sozinho."
- controle: net US$ 9,911.52 (-0.88%) | vs buy-and-hold -0.74 pp | vs DCA -0.87 pp | fees US$ 4.00 + closing US$ 4.86 | cycles 61, trades 10, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/30 dias, 0/30 fechados)"
- reversao: net US$ 9,991.80 (-0.08%) | vs buy-and-hold +0.06 pp | vs DCA -0.07 pp | fees US$ 0.40 + closing US$ 0.48 | cycles 61, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/90 dias, 0/30 fechados)"
- controle_saida_regime_candidato: net US$ 9,855.60 (-1.44%) | vs buy-and-hold -1.30 pp | vs DCA -1.43 pp | fees US$ 8.00 + closing US$ 9.76 | cycles 61, trades 10, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/30 dias, 0/30 fechados)"
- rompimento_donchian: net US$ 10,000.00 (0.00%) | vs buy-and-hold +0.14 pp | vs DCA +0.01 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 61, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/30 dias, 0/30 fechados)"
- cruzamento_medias: net US$ 10,005.29 (+0.05%) | vs buy-and-hold +0.19 pp | vs DCA +0.06 pp | fees US$ 1.20 + closing US$ 1.39 | cycles 61, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/30 dias, 0/30 fechados)"
- rsi_reversao: net US$ 10,011.35 (+0.11%) | vs buy-and-hold +0.25 pp | vs DCA +0.12 pp | fees US$ 3.03 + closing US$ 1.36 | cycles 61, trades 6, closed 2, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/30 dias, 2/30 fechados)"
- momentum_top5: net US$ 9,984.56 (-0.15%) | vs buy-and-hold -0.01 pp | vs DCA -0.14 pp | fees US$ 2.40 + closing US$ 3.05 | cycles 61, trades 2, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/60 dias, 0/30 fechados)"
- volatilidade_alvo: net US$ 9,989.11 (-0.11%) | vs buy-and-hold +0.03 pp | vs DCA -0.10 pp | fees US$ 2.43 + closing US$ 2.43 | cycles 61, trades 1, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/60 dias, 1/6 eventos)"
- paridade_risco: net US$ 9,984.06 (-0.16%) | vs buy-and-hold -0.02 pp | vs DCA -0.15 pp | fees US$ 7.51 + closing US$ 9.03 | cycles 61, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/60 dias, 1/8 eventos)"
- caixa_inteligente: net US$ 10,000.00 (0.00%) | vs buy-and-hold +0.14 pp | vs DCA +0.01 pp | fees US$ 0.00 + closing US$ 0.00 | cycles 61, trades 0, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/60 dias, 0/3 eventos)"
- dca_queda: net US$ 10,006.99 (+0.07%) | vs buy-and-hold +0.21 pp | vs DCA +0.08 pp | fees US$ 1.60 + closing US$ 1.69 | cycles 61, trades 4, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/90 dias, 0/6 fechados)"
- tendencia_trailing: net US$ 9,863.98 (-1.36%) | vs buy-and-hold -1.22 pp | vs DCA -1.35 pp | fees US$ 6.60 + closing US$ 7.95 | cycles 61, trades 11, closed 0, refusals 0 — verdict in the cohort report's own words: "cedo demais (2.6/30 dias, 0/30 fechados)"
- buy_and_hold (ruler): net US$ 9,986.09 (-0.14%) | fees US$ 8.00 + closing US$ 9.66 | cycles 61, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- dca (ruler): net US$ 9,998.63 (-0.01%) | fees US$ 0.80 + closing US$ 0.97 | cycles 61, trades 20, closed 0, refusals 0 — verdict in the cohort report's own words: "régua de comparação, sem veredito"
- Cohort health: every wallet on the same cycle and replay checking out.

Full cohort report (execution fidelity, drawdown, refusals by stage and the warned comparison with the live wallets, which is not a clean counterfactual): PYTHONPATH=src python -m simulador.relatorio_coorte
