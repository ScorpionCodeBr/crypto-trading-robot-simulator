# Simulator That Becomes a Crypto Trading Robot

[![CI](https://github.com/ScorpionCodeBr/crypto-trading-robot-simulator/actions/workflows/ci.yml/badge.svg)](https://github.com/ScorpionCodeBr/crypto-trading-robot-simulator/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/ScorpionCodeBr/crypto-trading-robot-simulator?style=social)](https://github.com/ScorpionCodeBr/crypto-trading-robot-simulator/stargazers)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)

🇧🇷 Versão em português: [README.pt-BR.md](README.pt-BR.md)

> **Train for free, spending nothing. When it's ready, it becomes a robot
> that buys and sells crypto on its own.**

An open-source **paper-trading simulator** for testing crypto
portfolio strategies with fictitious money — no real trades, no wallet,
no keys. A 24/7 agent runs it in the cloud every hour, scoring coins
from real market prices and trading only on paper. Twenty regular
models ("sleeves") run side by side — score theses, two rulers
(buy-and-hold and DCA) and nine structurally different tournament
theses (`THESES.md`). A separate dual-momentum experiment has its own
three-wallet sidecar, birth clock and report (`DUAL_MOMENTUM_EXPERIMENT.md`);
it is not added to the regular sleeves or the frozen 12-thesis cohort.

> ⚠️ **This is NOT a real trading robot, NOT financial advice, and does
> NOT promise profit.** It is a laboratory: you test an idea with
> fictitious money, measure the result, and only then decide whether
> the idea is worth anything. No private key, seed, password, or API
> key should ever be placed in this repository. Never.

## What it is — and what it is not

| It is | It is not |
|---|---|
| A paper-trading lab with fictitious US$ 10,000 | A robot that buys or sells real crypto |
| A score (0–100) for each coin, with documented weights | A predictor of future prices — it ranks the past |
| A backtest + walk-forward that exposes overfitting | Proof that a strategy works — see the honest numbers below |
| Twenty live models compared in parallel, in the open | Financial advice, or a promise of returns |

## Separate dual-momentum experiment

A new v1 research hypothesis is registered in `DUAL_MOMENTUM_EXPERIMENT.md`. It uses a Bitcoin 30-day risk-on filter, asset-level 30-day trend, and top-five 30-day return divided by 20-day daily volatility. Its thesis, buy-and-hold ruler and DCA ruler have independent wallets in `state/coorte_dual_momentum/`; the existing P1 wallet and original cohort are not changed. The sidecar is born only on its first eligible Binance-price + recorded-book cycle. It is paper-only and has not demonstrated an edge by being registered.

The five existing 121-day development snapshots can be re-run (read-only, delayed execution, 1x/2x/5x costs) with `python scripts/run_dual_momentum_research.py`, or by manually dispatching [Dual momentum historical research](.github/workflows/dual-momentum-research.yml). The output is deliberately labelled exploratory: these windows were already inspected during development, so they are not untouched holdouts.

## The honest numbers so far

**As of 2026-12-18, no model has proved anything yet:** the live P1
sample is still running, no thesis has met its pre-registered floor,
and nothing below is a promise of profit. Since 2026-12-18 a separate,
dated simulated robot cohort (`ROBOT_COHORT.md`) also runs 12 theses
plus the rulers through the intent-first robot path with faithful
simulated costs, beside P1 and never instead of it; it is not P1 or
P2 evidence, and its report says "too early" until a pre-registered
floor is reached.

Re-run 2026-12-15 on recorded data with the unified engine (the exact
live cycle function, gate P0.1 in `PORTAO.md`): **controle-v2 +5.82%
over 90 days** (118 trades, max drawdown 7.88%, fees US$ 71.70), vs
buy-and-hold **−28.77%** and weekly DCA **−32.29%** over the same
period — a crash window, so beating the rulers mostly means holding
cash while the market fell, not proof of skill. Walk-forward:
train +6.74%, test **−0.75%**. The controle-v2 variant never shorts
(`permitir_short=False`), so the +5.82% contains **no short P&L**.
Live returns of wallets that hold (or held) legacy shorts are
different: Short P&L in this result is provisional — funding term only
partly measured (gate P0.3, `PORTAO.md`): funding before
2026-12-16 was charged as zero live (the Binance futures endpoint
is region-blocked from the cloud runner) and is re-measured from
settled OKX proxy rates where reconstructable, in auditable
correction rows; since then an OKX proxy rate is measured and
applied every cycle, but it is not yet verified (needs >= 7
consecutive covered live days; settled-data backfill never
advances that clock), and new shorts are suspended until
verification. Reproduce it exactly, offline, from a
clean checkout:

```bash
PYTHONPATH=src python3 -m simulador.main backtest \
  --snapshot data/recorded/binance-20coins-121d-2026-12-15.json --walk-forward
```

(121 recorded Binance daily closes × 20 coins: 31 days of scoring
warm-up + the 90-day period.) A second disjoint window
(2026-04-17..2026-08-15, also falling) lost **−3.66%** vs
buy-and-hold −16.57% / DCA −7.81%, and a pre-registered diagnostic
sweep for the first non-falling regime (2025-04-19..2025-08-17,
chosen by the buy-and-hold ruler alone before the thesis ran)
made **+5.34%** vs buy-and-hold **+19.59%** / DCA **+22.80%** —
positive in a rally, but badly behind simply holding. Gate P1.2
(two disjoint regimes beating both rulers) is **not met**; see
`PORTAO.md`. The older **+3.92% / 14 trades** number
in `RELATORIO_TESE.md` predates this engine and stays **unverified** —
superseded, not validation either way. The 24/7 agent and the parallel sleeves exist precisely
to test the thesis live, on paper, before anyone trusts it. Real
money is gated by the pre-registered P0 → P1 → P2 gate in
`PORTAO.md` (reliable measurement, ≥ 30 live days and ≥ 30 closed
trades of evidence, mandatory ≥ 14-day testnet) — day 10 decides
nothing, and passing the gates still needs the owner's express
decision. See `ROADMAP.md`.

## Quickstart — under 5 minutes

You need, before the first command: **git**, **Python 3.10 or newer**,
and a terminal. This is a command-line project -- there is no
installer and no window to open; everything below is typed. If you
have never used a terminal, the honest expectation is that this
quickstart is not for you yet, and the live record on GitHub (see
"How to follow it") is the readable part.

```bash
git clone https://github.com/ScorpionCodeBr/crypto-trading-robot-simulator.git
cd crypto-trading-robot-simulator
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Demo with synthetic data (no internet needed) — measured ~1 second
# on a warm machine (2026-12-18); a cold first run can take longer
python3 -m simulador.main --demo

# Score coins, backtest, and report (all demo mode)
python3 -m simulador.main score --demo
python3 -m simulador.main backtest --demo --walk-forward
# Forward outcomes after historical signals (descriptive, not a forecast)
python3 -m simulador.main sinais-futuros --demo --days 365
python3 -m simulador.main relatorio --demo --walk-forward

# Read the live record (read-only, no network): one panel with every
# model, fees, gate clocks and the cohort section; the tournament
# judgement with
# same-window rulers; history-vs-state reconciliation
python3 -m simulador.painel
python3 -m simulador.julgamento_torneio
python3 -m simulador.reconciliacao_estado
# (exit 1 while any named divergence stands -- today a known legacy
# residue in take_profit, explained in its own output; nothing is
# changed by reading it)
# The simulated robot cohort (separate dated sample, 12 theses plus
# the buy-and-hold/DCA rulers; report in Portuguese; it says so
# plainly before it is born, and "too early" until a pre-registered
# floor -- no model has proved anything)
python3 -m simulador.relatorio_coorte
```

`python3 -m simulador.main --help` lists all 12 subcommands;
`score --json` gives machine-readable scores (the default is a
table). Every demo output, HTML included, carries a synthetic-data
banner, and `ciclo --demo` is refused before any write: synthetic
prices must never touch the live state (fixed 2026-12-18, tested
byte for byte).

With real prices (no key, no login):

```bash
python3 -m simulador.main backtest --coins bitcoin,ethereum,solana --days 90
# Measure realised outcomes after signals, net of round-trip spot costs
python3 -m simulador.main sinais-futuros --coins bitcoin,ethereum,solana --days 365
```

`--days` counts the daily closes fetched, and the first 31 are the
scoring warm-up, so `--days 90` runs a 59-day period (the output
says `period: 59 days`); ask for `--days 121` for 90 days of
trading, as the recorded snapshot above does.

Run every command from the repository root, because `state/` and
`results/` are relative to it. No `PYTHONPATH=src` prefix is needed
after the editable install above -- it puts the package on Python's
path (verified in a clean virtual environment on 2026-12-18; older
versions of this manual carried the prefix everywhere, which was
redundant). The prefix still works, and it is the way to run from a
clean checkout without installing anything, as in the recorded-data
backtest above. The full test suite (offline, mocked data):

```bash
python3 -m pytest tests/ -q
```

### Windows (PowerShell)

The bash block above does not run as written on Windows: there is no
`source` and `python3` may not exist. The same quickstart,
translated (added 2026-12-18
after a hidden-client review found Windows missing from the manual;
not yet retested on a real Windows machine -- if a command differs on
yours, that report is the proof this section still owes):

```powershell
git clone https://github.com/ScorpionCodeBr/crypto-trading-robot-simulator.git
cd crypto-trading-robot-simulator
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m simulador.main --demo
python -m simulador.painel
python -m simulador.reconciliacao_estado
```

If PowerShell refuses the activation script, either run
`Set-ExecutionPolicy -Scope Process RemoteSigned` first, or skip
activation and call `.\.venv\Scripts\python` directly. Everything
above is read-only or synthetic; nothing trades, and the demo needs
no internet.

### Example output

From `examples/demo_output.txt` (demo mode, synthetic data):

```text
Scores (last day, score v2):
- bitcoin: 81.7
- ethereum: 67.4
- solana: 78.1

Backtest (fictitious money, re-run 2026-12-17 on the unified engine):
- Initial capital: US$ 10,000.00
- Final value: US$ 10,696.24
- Return: 6.96% (buy-and-hold 12.12%, weekly DCA 4.33%, same period)
- Max drawdown: 2.04%
- Sharpe: 5.51 | Sortino: 9.84
- Trades: 134

Walk-forward (70% train / 30% test, synthetic data):
- Train: 3.81% | Test: 2.08% | Overfitting warning: not detected

Warning: synthetic data. The return above does NOT prove the strategy
profits in the real market. It only shows that the code runs.
```

## How it works

1. **Fetches prices** — from the Binance public API (no key or login).
   CoinGecko is a whole-cycle fallback only: if Binance returns
   nothing at all, the cycle runs on CoinGecko; a coin Binance
   missed is skipped that cycle rather than filled from another
   source, so one cycle is always one source (gate P0.2,
   `PORTAO.md`), and the source is recorded per coin per cycle
   (`fonte_preco` in `historico.csv`). The 24/7 agent uses ONLY
   real prices: if both sources fail, the cycle trades nothing —
   it never uses synthetic data. Synthetic data exists only for
   `--demo` mode and for the tests, and does not reflect the real
   market.
2. **DEX pairs** — looks up pairs via DexScreener (public API, no key):
   price, liquidity, 24h volume, market cap, pair age.
3. **Anti-scam** — rejects pairs with very low liquidity or volume,
   a very new pair, or an absurd price move. Passing the filters
   does **not** mean the token is safe.
4. **Scores each coin** — score v2 from 0 to 100, with weights
   documented in `STRATEGY.md` (trend, momentum, volume, volatility,
   stability, and liquidity adjustment). It is not magic forecasting.
5. **Builds a paper portfolio** — fictitious initial capital of
   US$ 10,000 per model, 20 monitored coins, with stops and
   rebalancing. There is **no single global per-coin cap**: sizing is
   frozen per thesis, in code (`agente.VARIANTES`,
   `teses_torneio.VARIANTES_TORNEIO`, derived and checked in
   `limites_pre_trade.py`). The score theses buy 4% of initial
   capital per coin by default (`config.max_por_moeda_pct`); the
   regime-exit candidate registers 8%; the tournament theses register
   their own shapes (3.75%–12% slices, a 10%-of-current-value cap for
   risk parity, up to 4 × 4% dip tranches, and the bitcoin-only
   volatility-target thesis may reach 80% of current value in that
   one coin); the DCA ruler registers no per-coin cap at all. What is
   common is the reserve floor on new buys: at least 20% stays in
   USDC (`config.reserva_minima_stablecoin_pct`, of current value for
   the theses, of initial capital for the rulers) — a floor checked
   when buying, not a guarantee against later price moves. Paper
   sizing replicates each thesis so it can be measured; it is not a
   claim that every envelope above would be prudent with real money
   (see `PRE_TRADE_LIMITS.md`).
6. **Shorts, no leverage — new shorts SUSPENDED (gate P0.3)** —
   BTC, ETH, BNB, and SOL only, and only in the shorting sleeves
   under a restricted rule (score ≤ 35 and 7-day momentum below
   −10%, +10% stop) when they reopen. They are suspended because
   the Binance futures funding endpoint is region-blocked from the
   cloud runner; funding before 2026-12-16 was charged as zero
   live and is re-measured from settled OKX proxy rates where
   reconstructable; since then it is measured/applied every cycle
   via an OKX proxy that is not yet verified,
   so no new short may open until verification (already-open legacy
   shorts are still managed and closed). Short P&L in this result is
   provisional — funding term only partly measured (gate P0.3,
   `PORTAO.md`).
   Fees match the future real robot exactly: long/spot
   taker 0.1% + slippage 0.05%; short/futures taker 0.05% +
   slippage 0.05%; no gas.
7. **Twenty models in parallel** — the score theses, the
   buy-and-hold/DCA rulers and nine tournament theses (breakout,
   crossover, RSI reversion, relative momentum, volatility sizing,
   risk parity, smart cash, dip tranches, trailing exit), each with
   its own virtual US$ 10,000 wallet in `state/sleeves/<name>/` and
   pre-registered judgement floors (`THESES.md`). A collector re-runs
   both rulers from each sleeve's own birth before any verdict, and
   there is no verdict before the floor.
8. **Backtest + walk-forward** — runs the strategy on the past and
   splits it into train (70%) and test (30%) to expose overfitting.
   Shows return, drawdown, Sharpe, Sortino, win rate, and CAGR.
9. **HTML report** — generates `results/relatorio.html`, with no
   external dependencies.

## How to follow it (cloud, 24/7, free)

The agent runs on its own in the cloud, every 1 hour, via GitHub Actions
(workflow `Scheduled simulator`, in `.github/workflows/agendado.yml`).
It is free, within the GitHub Actions free tier.

In each cycle it fetches real prices from the Binance public API
(CoinGecko only if Binance returns nothing — sources never mix
inside a cycle), scores the coins, and only trades (paper)
when a thesis's frozen thresholds say so (`VARIANTES` in
`src/simulador/agente.py` is the single source: the control thesis
buys at score >= 60 with expected gain above the fees; each sleeve
has its own frozen, versioned thresholds). If it
doesn't pay off, it stays idle, and that is recorded too.

State lives in `state/estado.json` (paper cash and positions) and each
decision lives in `state/historico.csv` (date, coin, action, score,
price, fees, reason, and the price source). The economic history lives in
`state/evolucao.csv`: one snapshot per cycle with cash, total value,
return, positions, and accumulated fees — that is what you use later
to analyze gains and losses. The financial report
(`results/relatorio_financeiro.html`, command `relatorio-financeiro`)
summarizes everything: initial/final capital, gain/loss, total fees,
buys, sells, and evolution per cycle. The workflow commits the
`state/` files back to the repository each cycle.

To watch it: open the repository on GitHub, click the **Actions** tab,
open the most recent run of **Scheduled simulator**. If a run turns red,
the log shows the error — that is how errors are observed and fixed.
The HTML report is also kept as an artifact for 30 days.


### Forward signal study — does momentum predict anything after costs?

The read-only command `sinais-futuros` measures realised returns after
historical signals for 1/3/7/14-day horizons. It calculates the signal
using closed closes through day *t*, uses the next daily close as a
deliberately delayed entry proxy, and charges spot fees plus slippage
on entry and exit:

```bash
python3 -m simulador.main sinais-futuros --days 365
python3 -m simulador.main sinais-futuros --snapshot data/recorded/your-snapshot.json --json
```

This is descriptive research, not a portfolio backtest, forecast or P1
evidence. Daily snapshots do not contain next-open prices or hourly OHLC,
so this command does not claim to model intraday stops, book depth, market
impact or actual fills. Cross-asset observations remain correlated, and
multiple horizons/buckets create multiple comparisons; a best-looking
bucket is not evidence by itself. Equal-length histories do not prove
identical candle timestamps. Do not retune a thesis from these results
alone; use them to choose what deserves a separate, pre-registered test.

For a stricter daily-data execution assumption, add `--execucao-atrasada`:

```bash
python3 -m simulador.main backtest --coins bitcoin,ethereum,solana --days 365 --execucao-atrasada --walk-forward
```

This computes the signal from closes available through the previous day and uses the next daily close as the execution-price proxy. The thesis, buy-and-hold and DCA comparators share the same delayed-fill assumption. It is a sensitivity check, not an intraday order-book simulation; the legacy same-close mode remains the default for historical reproducibility.



## Structure

59 modules in `src/simulador/`, grouped by the job they do. A test
(`tests/test_readme_estrutura.py`) fails when a module is added or
removed without this list following, so it cannot quietly go stale
again -- it listed 11 modules on 2026-12-18 while the package held 51.

- **The live paper cycle** -- `agente.py` (the hourly cycle and the
  frozen thesis variants), `config.py` (wallet rules and fees, single
  source), `data.py` (real prices, one source per cycle, source
  recorded), `rede.py` (rate-limit and ban policy for public data),
  `scoring.py` (score v2, 0-100, documented weights), `portfolio.py`
  (fictitious wallet: buy, sell, stop, short), `teses_torneio.py`
  (the nine tournament theses), `governador.py` (risk governor),
  `ciclo_idempotente.py` (a duplicated cycle is refused; a crash
  mid-save finishes exactly once), `estado_atomico.py` (atomic state,
  backups, verifiable journal), `funding_liquidado.py` (settled
  funding ledger and auditable corrections), `sombra_ciclo.py`,
  `qualidade_dados.py`, `risco_sombra.py`, `livro_sombra.py` and
  `intencoes_sombra.py` (shadow breakers, shadow risk, the real
  top-of-book and shadow order intents recorded every cycle; they
  block nothing live), `texto_recusa.py` (bounded, inert refusal text shared by every border), `alerta_ciclo.py` (silence itself alerts), `alerta_cadeia.py`
  (the checker chain that re-dispatches itself, observed live keeping
  cadence and collapsing a duplicate on 2026-12-18, plus an issue
  alert whose delivery to a human is still unobserved; its cadence is
  not guaranteed by the runner), `alerta_carteiras.py` (wallet
  silence behind a fresh control, judged in missed control cycles,
  one aggregated issue), `ensaio_alerta.py` (the manual, separate rehearsal of
  that issue channel: healthy live record or refusal, labeled
  synthetic silence, one bannered issue created and closed in the
  same run; dispatched 2026-12-18 on the owner's dated go-ahead (run
  50398823181, issue #1 opened and closed; human receipt still
  unconfirmed) --
  `OPERACAO.md`), `fitas_idempotentes.py` (the pre-thesis shadow tapes read
  the wallets' cycle identity, so a retried cycle observes nothing
  twice),
  `monitoramento.py` (structured events and cycle health),
  `rotacao_registro.py` (record rotation dry-run: read-only
  inventory, plan, copy rehearsal with equivalence proof; no
  in-place mode -- `RECORD_ROTATION.md`).
- **Market lookup** -- `dex.py` (DEX pairs, public API, no key,
  read-only), `antigolpe.py` (risk filters for those pairs; passing
  them does not mean a token is safe).
- **The simulated robot cohort** (separate dated sample,
  `ROBOT_COHORT.md`) -- `coorte_robo.py` (12 theses plus the rulers
  through the robot path), `coorte_livro.py` (its ledger and
  persistence), `intencao.py` (the single order-intent contract),
  `intencao_primeiro.py` (intent-first engine; the live P1 path does
  not switch to it mid-sample), `limites_pre_trade.py` (pre-trade
  limits derived from each thesis, never invented),
  `execucao_simulada.py` (faithful simulated execution: real spread,
  fees, slippage).
- **Evidence and gates** -- `portao.py` (the pre-registered P0/P1/P2
  gate), `evidencia_p1.py`, `regime_p1.py`, `evidencia_funding.py`
  and `evidencia_p2.py` (mechanical collectors; calendar evidence is
  never faked), `julgamento_torneio.py` (same-window rulers from each
  birth, no verdict before the floor), `reconciliacao_estado.py`
  (history replayed against state, divergences named),
  `custos_diagnostico.py` (gross vs every cost), `validacao.py`
  (honest validation diagnostics, never gate evidence),
  `short_reabertura.py` (offline short-reopening design: recomputed
  funding evidence plus a dated decision, fail-closed; shorts stay
  suspended -- `SHORT_REOPENING.md`), `reguas.py`
  (the closed denominators behind every percentage; generates
  `REGUAS.md`).
- **Commands and reports** -- `main.py` (CLI: score, backtest, dex,
  relatorio, ciclo, autoavaliacao, relatorio-financeiro, portao-p1,
  portao-p2, funding-evidencia, funding-coletar), `painel.py`
  (read-only panel with every model, fees, gate clocks and the
  simulated robot cohort in pre-registration order, never a ranking),
  `painel_html.py` (static offline HTML health panel, read-only),
  `relatorio_coorte.py` (cohort report, read-only, in Portuguese),
  `relatorio.py` and `relatorio_financeiro.py` (HTML reports, no
  external dependencies), `autoavaliacao.py` (the agent's report to
  itself, closing with the simulated robot cohort read-only through
  the panel's collector -- total first, every wallet together, never
  a ranking, not P1 or P2), `backtest.py` (the same engine as the live agent, plus
  walk-forward), `metricas.py` (return, drawdown, Sharpe, Sortino,
  win rate, CAGR).
- **Future robot, prepared and off** -- nothing here can trade:
  `order_machine.py` (intent to pre-trade risk to idempotent send),
  `mock_exchange.py` (the only transport that ships),
  `ensaio_mock.py` (end-to-end mock rehearsal), `exchange_adapter.py`
  (adapter off behind the gate), `testnet.py` (offline guard for a
  future testnet layer), `credential_guard.py` (credential handling
  designed without any credential), `kill_switch.py` (emergency
  stop, offline preparation).

`tests/` holds the pytest suite (mocked or recorded data, no
internet); `state/` is the committed live record the cloud cycle
writes back each hour.
## Documentation

- `ARCHITECTURE.md` — how the project is organized
- `STRATEGY.md` — strategy, score weights, and limits
- `RELATORIO_TESE.md` — the thesis, backtest results, and what failed
- `PORTAO.md` — the pre-registered P0/P1/P2 gate that replaced the day-10 checkpoint
- `ROADMAP.md` — phases, the gate, and rules
- `PLANO_FUTURO.md` — expansion plan (more coins, real robot)
- `PLANO_SEGURANCA.md` — security plan for a future real robot
- `SECURITY.md` — what the project never does, and security rules
- `CONTRIBUTING.md` — how to contribute
- `GOOD_FIRST_ISSUES.md` — small starter tasks for new contributors
- `THESES.md` — every live thesis, ruler and pre-registered criterion
- `REGUAS.md` — closed denominators behind every percentage (generated)
- `SPEED.md` — response speed measured on real and hostile inputs, declared ceilings
- `EXECUCAO_FIEL.md`, `VALIDATION_AND_SHADOW_RISK.md` — faithful shadow
  execution, data breakers, honest validation, shadow risk
- `ROBOT_COHORT.md` — the original simulated robot cohort: 12 theses
  + rulers, frozen beside P1 (`python -m simulador.relatorio_coorte`)
- `DUAL_MOMENTUM_EXPERIMENT.md` — the isolated dual-momentum v1
  sidecar and its frozen rules
  (`python -m simulador.relatorio_coorte --coorte coorte_dual_momentum`)
- `RUNBOOK_TESTNET.md` — gated testnet preparation (not started; no key,
  no network transport) and the emergency-stop runbook

## How to contribute — in 3 steps

1. **Pick an issue** — start with [`GOOD_FIRST_ISSUES.md`](GOOD_FIRST_ISSUES.md)
   or any open issue labeled `good first issue`.
2. **Fork, branch, test** — fork the repo, create a branch
   (`feat/my-idea`), make the change, then run
   `python3 -m pytest tests/ -q` (all tests must pass).
3. **Open a PR** — describe what changed and the backtest result
   before/after, if the change touches the strategy.

Ideas welcome, especially:

- new score rules — as long as they are explainable and testable
- anti-scam filters: minimum liquidity, token age, verifiable contract
- risk metrics: drawdown, volatility, concentration
- backtest improvements to avoid overfitting

Do not send a PR with: keys, real wallets, promises of return, or
integration with real DEX buying without a security review.
Full rules: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## License

MIT — see `LICENSE`.
