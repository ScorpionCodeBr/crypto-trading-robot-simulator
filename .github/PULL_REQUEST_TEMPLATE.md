## What changed

<!-- A short summary. One PR = one change; keep it focused. -->

## Why

<!-- The problem, or the issue number this closes (e.g. Closes #12). -->

## Tests

<!-- How you verified it. Paste the command and the result. -->

- [ ] `python3 -m pytest tests/ -q` — all tests pass
- [ ] New behavior has a new test (or explain why not)

## Backtest before / after (only if the strategy changed)

<!-- If scoring, portfolio rules, limits, or fees changed, show the
backtest numbers before and after: return, max drawdown, Sharpe,
number of trades. Use: PYTHONPATH=src python3 -m simulador.main
backtest --demo --walk-forward (or real prices with --days 90). -->

| Metric | Before | After |
|---|---|---|
| Return | | |
| Max drawdown | | |
| Sharpe | | |
| Trades | | |

## Checklist

- [ ] No secrets, keys, seeds, or wallet addresses added
- [ ] No promise of profit in code, docs, or comments
- [ ] American English in code, comments, and docs
      (Portuguese lives only in `README.pt-BR.md`)
- [ ] `STRATEGY.md` updated if a score rule or limit changed
