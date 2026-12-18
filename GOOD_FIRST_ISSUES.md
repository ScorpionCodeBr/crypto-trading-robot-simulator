# Good first issues

New here? Small, well-scoped starter tasks, each verified against
the code on 2026-12-18. Pick one, open an Issue (or comment on the
existing one) saying you will take it, then follow `CONTRIBUTING.md`:
fork, branch, test, PR.

No task here touches real money, wallets, keys, the live sample in
`state/`, or the pre-registered gates — this simulator is paper
trading only.

> The previous list was retired on 2026-12-18 after a hidden-client
> review checked every item against the code: items 1, 3 and 6 were
> already done (funding wording, current fees in the thesis string,
> buy-and-hold/DCA in every backtest), item 4 described five sleeves
> where twenty models now run (now documented in
> `ARCHITECTURE.md`), item 2's stale comment and item 5's missing
> `--version` were fixed in that same round, and item 7's premise
> (expanding from 6 to 25 coins) no longer matched a 20-coin live
> sample. Sending a newcomer to fix what is already fixed is worse
> than a short list.

---

## 1. Add a stricter anti-scam preset (DEX lookup only)

**Why:** the anti-scam filter (`src/simulador/antigolpe.py`) has one
fixed threshold set — liquidity >= US$ 10,000, 24h volume >=
US$ 1,000, pair >= 1 day old — which is weak for judging larger
pairs. The DEX lookup is a manual CLI command (`dex --busca ...`),
never part of the live cycle, so a preset cannot touch the sample.

**Files:** `src/simulador/antigolpe.py`, `tests/test_antigolpe.py`.

**Do:** add an optional named stricter preset (for example liquidity
>= US$ 1 million, 24h volume >= US$ 100,000). Do **not** change the
defaults, and keep the finite-number gate: NaN/infinity must reject
under every preset.

**Done when:** the preset exists, defaults are unchanged, and tests
cover a pair that passes the default but fails the strict preset, a
pair that passes both, and a NaN pair rejected by both.

**Check:** `python3 -m pytest tests/test_antigolpe.py -q`.

## 2. Refresh PLANO_FUTURO.md section 1 to the current facts

**Why:** it still says "Today there are 5 coins + USDC", plans a
5-to-25-coin expansion and prices fees at "0.8% + US$ 2". Twenty
coins already run live and fees are Binance-model (see
`src/simulador/config.py`, `STRATEGY.md`).

**Files:** `PLANO_FUTURO.md` (docs only).

**Do:** rewrite section 1 as history plus what would still have to
be true before expanding beyond the current 20, with no number that
contradicts `config.py`. Keep the honesty: nothing there is a
promise, and no model has proved anything yet.

**Done when:** no sentence in the section describes the old 5-coin
world as the present.

**Check:** `python3 -m pytest tests/ -q` still passes (docs only).

## 3. Retest the Windows quickstart on a real Windows machine

**Why:** the README's PowerShell quickstart was translated on Linux
and says plainly that it has not been retested on real Windows.

**Files:** none, unless a command differs — then `README.md` and
`README.pt-BR.md` together.

**Do:** run the PowerShell block exactly as written on Windows 10/11
and report, command by command, what worked and what did not
(including the execution-policy step). A failure report with the
exact error is as useful as a success.

**Done when:** the README can say, with a date and Windows version,
that the block was run on a real machine — or carries the corrected
commands.

---

## How to claim one

1. Comment on the matching GitHub Issue (or open one with the title
   above) saying you will take it.
2. Fork, create a branch, make the change, run
   `python3 -m pytest tests/ -q`.
3. Open a PR using the PR template. Small PRs get reviewed fastest.
