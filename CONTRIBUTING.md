# How to contribute

Thank you for wanting to help. This project is an **educational
simulator** — paper trading only, no real money, no promises of profit.

## Principles

1. **No real money.** No PR should execute a real buy/sell,
   connect a wallet, or ask for a private key.
2. **Transparency before performance.** Every score rule must be
   explainable in one sentence and have a test.
3. **No promise of profit.** Do not claim a strategy "will profit".
   Show the backtest, with drawdown and the period tested.
4. **Numbers before opinions.** If a change affects the strategy,
   show the backtest before and after (return, drawdown, Sharpe,
   trades). A rule that only works in one period is overfitting
   until proven otherwise — use `--walk-forward`.

## How to contribute — in 3 steps

1. **Pick an issue.** New here? Start with
   [`GOOD_FIRST_ISSUES.md`](GOOD_FIRST_ISSUES.md) or any open issue
   labeled `good first issue`. For a bigger idea, open an Issue
   first and explain it before writing code.
2. **Fork, branch, test.** Fork the repo, create a branch
   (`feat/my-idea`), make the change, then run the tests:
   `python3 -m pytest tests/ -q`. All tests must pass, and new
   behavior needs a new test (see `tests/`, mocked data, no
   internet required).
3. **Open a PR.** Fill in the PR template: what changed, why, the
   test result, and — if the strategy changed — the backtest
   before/after. Keep the PR small and focused on one thing.

## What helps a lot

- Anti-scam filter for new DEX tokens (liquidity, holders, contract)
- Overfitting tests: test the same rule in another period/coin
- Buy-and-hold and DCA comparison in the backtest (see `ROADMAP.md`)
- Documentation in simple American English

## What will be refused

- Keys, seeds, wallets, or any secret in code, docs, or comments
- Text promising returns ("guaranteed profit", "will make you rich")
- Real-money buying integration without a dedicated security review
  (see `SECURITY.md` and `PLANO_SEGURANCA.md`)

## Code style

- Python 3.10+, standard library plus `requests` only.
- Keep functions small and explainable; the score rules in
  `STRATEGY.md` must stay in sync with `src/simulador/scoring.py`.
- American English in code, comments, and docs (Portuguese lives
  only in `README.pt-BR.md`).

## Questions?

Open an Issue with the `question` label — no question is too basic.
