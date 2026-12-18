# Testnet runbook — emergency stop, keys, and the day P2 may start

> [Português](RUNBOOK_TESTNET.pt-BR.md)
>
> **Status (2026-12-17): testnet has NOT started.** Gate P1 (thesis
> evidence, [PORTAO.md](PORTAO.md)) has not passed, there is no account,
> no key and **no network transport in this repository** — only an
> in-memory mock. This runbook is preparation, not P2 progress: P2 is
> at least 14 days of real testnet behaviour in market time, and no
> code shortens it. Fictitious money only; real money would need
> P1 + P2 + a new express decision.

## What exists, and where

| Piece | File | What it guarantees |
|---|---|---|
| Offline guard | `src/simulador/testnet.py` | Testnet endpoint allowlist, caps/reserve/daily loss, idempotency ids, symbol filters, clock/recvWindow, execution-response reconciliation |
| Gated adapter | `src/simulador/exchange_adapter.py` | Refuses to exist without P1 passed **and** an express dated decision; injected transport only; 429 backoff, 418 hard stop, ambiguity named |
| Order machine | `src/simulador/order_machine.py` | Intent → mandatory pre-trade risk → idempotent send → query on timeout → legal states → reconciliation |
| Kill switch | `src/simulador/kill_switch.py` | Recorded engage/release, flag file survives restarts, corrupt flag = stopped |
| Credential guard | `src/simulador/credential_guard.py` | No secret in repo/log, least privilege checked, vault/env or 0600 file |
| Mock + demo | `src/simulador/mock_exchange.py`, `examples/testnet_offline_demo.py` | Behaviour rehearsal only — never evidence |

## Emergency stop (in this order)

1. **Engage the kill switch** with a written reason (or touch its flag
   file from any shell). Opening orders stop immediately; queries,
   cancels and reduce-only closes keep working.
2. **Cancel open orders** if the incident calls for it. Remember:
   **cancelling an order is not closing a position.** Whatever already
   executed stays executed and at risk.
3. **Decide about positions separately.** Closing is a reduce-only
   order per position, sized by the exact executed quantity (the
   context must report the position quantity; sub-step dust is
   named, never hidden), a human decision — the switch never
   liquidates on its own.
4. **Reconcile** local records against the exchange (open orders +
   positions). Divergences are investigated, never auto-fixed. An open
   order unknown locally is treated as a possible intrusion until
   understood.
5. **Release only deliberately**, with a written reason stating what
   was understood and fixed. There is no timer and no automatic re-arm.

## The failures that will happen

- **Timeout / 5xx on a write = unknown, never failed.** The machine
  queries the client order id and adopts what the exchange has. If the
  order is absent, nothing resends automatically — only an operator
  who confirmed absence may re-send, with the same id.
- **HTTP 429 (rate limit):** back off respecting `Retry-After`,
  bounded retries, same idempotency id. Registered bound
  (2026-12-18): an asked wait up to 300 s is slept; beyond it, or an
  impossible header, the adapter stops and alerts instead of
  sleeping it out or retrying early (PORTAO.md). Repeated 429s mean
  pause non-critical work and alert a human.
- **HTTP 418 (ban): hard stop.** The kill switch engages and the
  adapter halts. Wait out the ban, fix the cause, clear the halt with a
  written note, reconcile, then decide about releasing. **Never route
  around a ban** (second IP, new identity): it breaches exchange terms
  and deepens the punishment.
- **Clock drift:** fix NTP. Never widen `recvWindow` to mask it — the
  guard refuses windows above 5000 ms on purpose.
- **Filter rejections:** symbol filters change; the adapter re-reads
  exchangeInfo on a TTL. A refusal before send is the system working.

## Keys (designed without one; rules for the day one exists)

- Testnet key only, in a sub-account, never shared with any real-money
  environment. **Withdrawals disabled, IP allowlist on, trading only**
  — and the code verifies the reported permissions at every start-up,
  fail closed (`validate_key_permissions`).
- **Ed25519 where the exchange supports it** (the exchange never holds
  a signing secret); HMAC-SHA256 only as fallback. Ed25519 is wired at
  P2 with a reviewed dependency and the exchange's current signing
  documentation — not improvised before.
- Secrets live in a **vault / secret manager** injected as environment,
  or a 0600 file **outside the repository** (the loader refuses repo
  paths, symlinks included). Never in code, chat, screenshots, logs or
  error messages; log redaction is defence in depth, not permission.
- **Rotation:** on schedule (policy: 90 days) and immediately on any
  suspicion. **Revocation first, investigation second** — deleting a
  leaked secret is not revoking it; history and logs remember.
- The owner creates the account and key personally. Nobody and nothing
  else generates, requests or holds the credential.

## Checklist for the day P2 may start (all, in order)

1. P1 passed cleanly and recorded; express, dated decision scoped to
   testnet written in PORTAO.md. Pre-register the numbers the code
   deliberately does not invent: pre-trade limits (order size, total
   exposure, mid deviation) and adverse-slippage tolerance.
2. Confirm the exchange's **current** documentation: paths, field
   names, filters, rate limits, timing, key permissions, signing.
   Generic defaults in the adapter are placeholders until then.
3. Write the network transport (the first one in this project) behind
   the same interface, with the mock tests still passing; wire signing;
   verify key permissions at start-up.
4. Kill-switch drill against the testnet before the first strategy
   order: engage, cancel, reconcile, release — recorded.
5. Run at least 14 days; every execution reconciled; no unexplained
   failure filed as success. Evidence counts only inside the latest
   unbroken run and every 24h period needs its own daily-loss row
   (PORTAO.md, 2026-12-18) — record a cycle after the kill-switch
   drill, or the drill sits outside the run. Testnet liquidity is
   artificial: it validates engineering, **never returns**.

## Honest limits of this preparation

No transport, no signing wiring, no account, no WebSocket/user stream
(REST query + periodic reconciliation is the designed path at this
cadence), no live latency/liquidity knowledge, mock fills are scripted.
Everything measured here is behaviour of our own code, nothing about a
market.
