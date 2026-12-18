# Robot security plan

> Applies to today's simulator and, above all, to tomorrow's real
> robot (Binance). The rule is simple: **no secrets in the code,
> no automatic withdrawals, no trade without a limit.**

## 1. What we are protecting

| What | Why it matters |
|---|---|
| Exchange API key | Whoever has it trades with your money |
| Wallet private key / seed | Whoever has it steals everything |
| The server the robot runs on | If breached, the intruder trades for you |
| The robot's code | A bug or a malicious dependency can sell everything |
| Price data | Wrong price = wrong decision = loss |

## 2. Secrets — rule number 1

1. **Never** store a private key, seed, mnemonic, password, or API
   key in the code, the repository, the chat, a screenshot, or a
   committed `.env` file. The `.gitignore` already blocks the most
   common patterns.
2. Secrets live only in a secrets vault (e.g. GitHub Secrets, the
   server's manager), with audited access — who read it, when.
3. If a secret leaks, **revoke it immediately** and generate another.
   Deleting it from the repository is not enough: Git history keeps
   everything.
4. Binance API key: **trade only, NEVER withdraw**. Withdrawals only
   manual, with 2FA, to an address on the whitelist.
5. No key stays on the owner's PC or on a USB stick. Only on the
   server and in the vault.

## 3. The exchange account (Binance)

- 2FA enabled, strong unique password, and the email with 2FA too.
- IP whitelist: the API only accepts calls from the server's IP.
- Withdrawal address whitelist: only known addresses.
- Low daily withdrawal limit, even manual.
- Sub-account / sub-wallet only for trading, holding the amount the
  owner decided to risk. The main wallet is never touched by the robot.
- Review the API key's permissions every month.

## 4. Hard limits — the robot cannot exceed them

These limits live in the code and on the server, not on goodwill:

- **Maximum per trade (corrected 2026-12-18):** the old "16% long"
  line here was stale -- the default slice became 4% on 2026-12-11
  and theses register their own sizing (3.75-80% in paper; see
  PRE_TRADE_LIMITS.md, derived from each thesis's frozen numbers).
  The robot's hard per-trade number is a P2 pre-registration, not
  this paragraph; no number is invented here. Short slice in paper:
  8%, and new shorts stay suspended by the funding gate.
- **Maximum per day:** the day's trades combined do not exceed a cap
  set by the owner. That daily-turnover cap has never been defined
  (named 2026-12-18); it belongs to the same P2 pre-registration.
- **Maximum loss per day:** if hit, the robot stops trading until
  the next day.
- **Minimum reserve:** 20% always in USDC — the robot never invests
  everything.
- **Stop:** long closes at −15%, short closes at +10%.
- **Kill switch:** one command that stops new orders immediately.
  It never liquidates positions on its own — closing is a separate,
  human, reduce-only decision (RUNBOOK_TESTNET.md, which prevails
  over this older summary; corrected 2026-12-17). Any anomaly
  triggers it.

## 5. The server

- Cloud server, not a personal PC. SSH with a key only, no password.
- Firewall: only the necessary ports, only the necessary IPs.
- System and dependency updates kept current.
- Encrypted backup of the state (`state/`) and logs, in a separate
  place.
- No other service running on the same server.

## 6. The code

- Dependencies pinned by version (`requirements` / lock). Never
  install a package without checking its author and reputation.
- Review before any change that touches orders, stops, or limits.
- Automated tests (pytest) running on every change — a broken test
  blocks the deploy.
- External data (price, liquidity, volume) is treated as
  untrusted: validate, cap, and never trust a single value.
- Log of every decision: what was bought/sold, why, at what price,
  with what fee (`state/historico.csv`). Without a log, there is no
  way to investigate a loss.

## 7. Monitoring and alerts

- Check every 6 hours (already exists): did the robot run? Did the
  state update? Any error in the log?
- Immediate alert if: drawdown > 10% in 1 day, cash at zero, a trade
  above the limit, a repeated error, or the robot stops running.
- In an emergency (cash at zero): final thesis report right away,
  buys stopped, owner notified.

## 8. If something goes wrong — incident response

1. **Stop new orders:** kill switch on. Cancelling orders and
   closing positions are separate human decisions (RUNBOOK_TESTNET.md).
2. **Revoke:** API keys and sessions, generate new ones.
3. **Preserve:** copy logs and state before touching anything.
4. **Diagnose:** what happened, how much was lost, which hypothesis
   or rule failed — record it in `RELATORIO_TESE.md`.
5. **Fix and test:** only resume trading after backtest +
   walk-forward of the fix, and with a small amount.
6. **Never erase the error:** the incident stays recorded, with date
   and reason.

## 9. What the simulator already complies with today

- No real money, no key, no wallet.
- Only reads public APIs (CoinGecko, DexScreener), with no
  authentication.
- 20% reserve in USDC, per-trade limits, stops, kill switch
  planned, logs of all decisions.
- This plan is the checklist for the real version — nothing here
  authorizes trading with real money before its time.
