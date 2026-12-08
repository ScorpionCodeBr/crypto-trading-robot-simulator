# Security

## What this project NEVER does

- It does not execute a real buy or sell, on an exchange or a DEX.
- It does not connect a wallet, sign a transaction, or ask for a
  private key, seed, mnemonic, password, or API key.
- It does not send anything to any server beyond the public
  read-only APIs (CoinGecko and DexScreener), which require no
  authentication.

## Rules for contributors

1. **Never commit secrets.** No `.env`, no `.key`, no `.pem`,
   no `wallet*.json`, no seed. The `.gitignore` already blocks the
   most common patterns — if a secret leaks, report it and revoke it.
2. **Do not add real-buying integration** without a dedicated
   security review and without making it clear, in the README,
   that it involves real money.
3. **Do not promise profit.** Text promising returns will be refused.
4. **Treat external data as untrusted.** Price, liquidity, and
   volume come from public APIs and may be wrong or manipulated.
   The HTML report escapes all text with `html.escape`.

## If you find a vulnerability

Open an Issue titled `[SECURITY]` describing the problem,
without exposing sensitive data. Do not exploit the vulnerability
in production.
