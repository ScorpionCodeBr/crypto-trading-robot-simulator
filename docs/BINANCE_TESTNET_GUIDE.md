# Zero-Capital Exchange Validation Path (Gate P2 — Binance Spot Testnet)

Before any real capital is ever involved, this project enforces **Gate P2** (`PORTAO.md`): at least 14 days on an exchange **testnet** behind the fail-closed offline safety guard already built in `src/simulador/testnet.py`.

## Built-in Safety Architecture (`src/simulador/testnet.py`)
- **Offline allowlist by construction:** `src/simulador/testnet.py` makes zero network calls, handles zero API keys/secrets, and rejects every non-testnet endpoint by allowlist (mainnet hosts are impossible to accept).
- **Hard execution guardrails:** enforces per-coin caps, stablecoin reserve floors, daily loss limits, and a kill switch that blocks opening orders while always permitting reduce-only closing orders.

## How to Run Gate P2 With \$0 Real Risk (When Ready)
1. Complete Gate P1 real-time cohort observation (running automatically via GitHub Actions).
2. Generate free fake-money Spot Testnet credentials at https://testnet.binance.vision/ (never commit keys to git).
3. Keep all order intents routed through `simulador.testnet` validation before calling any external testnet transport in an isolated deployment outside `src/simulador/`.
