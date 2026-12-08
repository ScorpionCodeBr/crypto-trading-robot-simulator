# Architecture

Pure-Python simulator, no database and no server. Everything runs
in memory and can be tested offline with synthetic data.

```
src/simulador/
  config.py      # portfolio rules (capital, limits, stop, filters)
  data.py        # real prices: Binance (no key), CoinGecko as fallback
  dex.py         # DEX pairs via DexScreener (no key, read-only)
  antigolpe.py   # risk filters for DEX pairs
  scoring.py     # score 0-100, documented weights (v2)
  portfolio.py   # paper portfolio: buy, sell, stop
  metricas.py    # return, drawdown, Sharpe, Sortino, win rate, CAGR
  backtest.py    # backtest + walk-forward (train/test)
  relatorio.py   # HTML report, no external dependencies
  main.py        # CLI (score, backtest, dex, relatorio + legacy mode)
tests/           # pytest, with mocked data (no internet)
```

## Flow

1. `data.py` or `dex.py` brings the data (price, liquidity, volume).
2. `antigolpe.py` rejects pairs with bad liquidity/volume/age.
3. `scoring.py` scores each coin from 0 to 100.
4. `portfolio.py` buys (high score only) and sells at the stop.
5. `backtest.py` runs day by day and `metricas.py` measures the result.
6. `relatorio.py` generates the HTML in `results/relatorio.html`.

## Decisions

- **No writes outside `results/`**: the simulator never touches a
  wallet, an exchange, or a DEX.
- **No hidden state**: the rules live in `config.py` and `scoring.py`,
  not scattered through the code.
- **Testable offline**: `--demo` uses synthetic data; the tests use
  mocks, never the internet.
