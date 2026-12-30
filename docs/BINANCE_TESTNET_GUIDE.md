# Zero-Capital Real-Exchange Testing via Binance Spot Testnet

You can validate live HMAC-SHA256 signing, order serialization, and exchange round-trip latency **without risking a single cent of real capital** using Binance's official **Spot Testnet** (`https://testnet.binance.vision`).

## Safety Guarantee
`src/simulador/binance_testnet.py` is **fail-closed**:
- It **hard-refuses** any host other than `https://testnet.binance.vision` (passing `https://api.binance.com` raises `MainnetRefusedError`).
- `submit_test_order()` defaults to `/api/v3/order/test` (Binance's server-side validation endpoint).
- Real-money mainnet trading remains strictly out of scope unless explicitly opted in by the owner in a separate deployment.

## How to Run Locally (Free, \$0 Risk)
1. Sign in with GitHub at https://testnet.binance.vision/ and generate a free Spot Testnet API key/secret.
2. Export locally (never commit to git):
   ```bash
   export BINANCE_TESTNET_API_KEY="..."
   export BINANCE_TESTNET_API_SECRET="..."
   python3 -c "import os; from simulador.binance_testnet import BinanceSpotTestnetClient; c = BinanceSpotTestnetClient(os.environ['BINANCE_TESTNET_API_KEY'], os.environ['BINANCE_TESTNET_API_SECRET']); print(c.submit_test_order('BTCUSDT', 'BUY', '0.001'))"
   ```
3. Run offline unit tests anytime:
   ```bash
   PYTHONPATH=src python3 -m pytest tests/test_binance_testnet.py -v
   ```
