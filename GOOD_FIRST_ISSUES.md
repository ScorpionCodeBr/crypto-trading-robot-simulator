# Good first issues

New here? These are small, well-scoped starter tasks. Each one lists the
exact files, what "done" means, and how to check it. Pick one, open an
Issue (or comment on the existing one) saying you will take it, then
follow `CONTRIBUTING.md`: fork, branch, test, PR.

No task here touches real money, wallets, or keys — this simulator is
paper trading only.

---

## 1. Fix the stale funding wording in STRATEGY.md

**Why:** `STRATEGY.md` says "The funding rate on futures shorts is
not yet modeled". That is out of date: funding **is** modeled since
2026-12-06 (see `src/simulador/agente.py`, `aplicar_funding`).

**Files:** `STRATEGY.md` (only this file).

**Do:**
- Replace the "not yet modeled" sentence with the current fact:
  funding is modeled from the real Binance rate each cycle —
  a positive rate pays the short, a negative rate charges it,
  `funding = position value × rate × (hours / 8)`.
- In the same file, fix the backtest paragraph that still says
  "at most 10% of capital per coin": the current limit is **16%**
  per coin (see `src/simulador/config.py` and the USDC reserve rule).

**Done when:** `STRATEGY.md` states the current facts and nothing in
it contradicts `config.py` or `agente.py`.

**Check:** `python3 -m pytest tests/ -q` still passes (docs-only change).

---

## 2. Fix the stale short comment in config.py

**Why:** the comment above the short settings in
`src/simulador/config.py` (line 42) still says "only for bitcoin and
ethereum", but `short_moedas` already has 4 coins: bitcoin, ethereum,
binancecoin, solana.

**Files:** `src/simulador/config.py` (comment only — do not change any
value).

**Do:** update the comment to name all four coins and repeat "no
leverage".

**Done when:** the comment matches `short_moedas` exactly.

**Check:** `python3 -m pytest tests/ -q` still passes.

---

## 3. Update the thesis string to the current fees

**Why:** the `TESE` string in `src/simulador/autoavaliacao.py` still
says the strategy must "pay the fees (0.8% + US$ 2 per trade)". Those
were the old DEX fees. The current fees are Binance: long/spot taker
0.1% + slippage 0.05%, short/futures taker 0.05% + slippage 0.05%,
no gas (see `STRATEGY.md` and `src/simulador/config.py`).

**Files:** `src/simulador/autoavaliacao.py`,
`tests/test_autoavaliacao.py` (update the assertion if it checks the
old string).

**Do:** rewrite the `TESE` string with the current Binance fees and
update any test that asserts the old text.

**Done when:** the generated self-assessment (`state/autoavaliacao.md`)
states the real fees, and all tests pass.

**Check:** `python3 -m pytest tests/test_autoavaliacao.py -q`.

---

## 4. Document the five sleeves in ARCHITECTURE.md

**Why:** five theses run live in parallel — `controle`,
`take_profit`, `reversao`, `entrada_antecipada`, `so_long` — each
with its own virtual US$ 10,000 wallet in `state/sleeves/<name>/`,
but no doc explains them. A newcomer reading `ARCHITECTURE.md`
cannot find them.

**Files:** `ARCHITECTURE.md` (docs only). Read the sleeve logic in
`src/simulador/agente.py` and the sleeve state files first.

**Do:** add a short section: what a sleeve is, the five names with
one line each (rule that makes each one different), where its state
lives, and how to compare sleeves from `state/sleeves/*/evolucao.csv`.

**Done when:** a stranger can answer "what are the sleeves and how
do I compare them?" from `ARCHITECTURE.md` alone.

**Check:** `python3 -m pytest tests/ -q` still passes.

---

## 5. Add a `--version` flag to the CLI

**Why:** `python3 -m simulador.main --version` currently fails —
there is no version flag. The version exists in `pyproject.toml`
(`0.2.0`) but the CLI cannot report it.

**Files:** `src/simulador/main.py`, `tests/` (new test file or extend
an existing CLI test).

**Do:**
- Add `--version` (and `-v` if it does not clash) printing the
  version from `pyproject.toml` — read it from the installed package
  metadata, do not hard-code a second copy of the number.
- Add a test that runs the CLI with `--version` and checks the
  output contains the version.

**Done when:** `PYTHONPATH=src python3 -m simulador.main --version`
prints the version and exits 0, and the new test passes.

**Check:** `python3 -m pytest tests/ -q`.

---

## 6. Show a buy-and-hold comparison in the backtest output

**Why:** `ROADMAP.md` (Phase 1) requires comparing the strategy with
buy-and-hold and DCA over the same period, but the backtest report
currently shows only the strategy's own numbers. Without a baseline,
a +3.92% return means nothing — the market may have done better
doing nothing.

**Files:** `src/simulador/backtest.py`, `src/simulador/metricas.py`
(if a helper belongs there), `src/simulador/relatorio.py`,
`tests/test_backtest.py`.

**Do:**
- Compute the buy-and-hold return over the same period and coins
  (same initial capital, same dates, no trades) and print it next to
  the strategy return, plus the difference in percentage points.
- Keep it simple: buy-and-hold only in this issue (DCA is a
  separate follow-up).
- Add a test with mocked data asserting the buy-and-hold number is
  computed and shown.

**Done when:** `backtest --demo --walk-forward` prints a buy-and-hold
line, and the new test passes.

**Check:** `python3 -m pytest tests/test_backtest.py -q`.

---

## 7. Add a stricter anti-scam preset for larger coins

**Why:** `PLANO_FUTURO.md` (section 1) says the current anti-scam
filter (liquidity >= US$ 10,000, 24h volume >= US$ 1,000, pair >=
1 day old) is far too weak for expanding from 6 to 25 coins, and
suggests roughly liquidity >= US$ 1 million and 24h volume >=
US$ 100,000. Today there is only one fixed threshold set.

**Files:** `src/simulador/antigolpe.py`, `tests/test_antigolpe.py`.

**Do:**
- Add an optional stricter preset (for example a `strict=True`
  option on `RegrasAntiGolpe`, or a named preset) with the higher
  thresholds above. Do **not** change the default behavior — the
  current thresholds stay the default.
- Add tests: a pair that passes the default filter but fails the
  strict one, and a pair that passes both.

**Done when:** the strict preset exists, defaults are unchanged, and
the new tests pass.

**Check:** `python3 -m pytest tests/test_antigolpe.py -q`.

---

## How to claim one

1. Comment on the matching GitHub Issue (or open one with the title
   above) saying you will take it.
2. Fork, create a branch (`feat/short-comment-fix`, for example),
   make the change, run `python3 -m pytest tests/ -q`.
3. Open a PR using the PR template. Small PRs get reviewed fastest.
