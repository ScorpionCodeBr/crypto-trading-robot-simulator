"""Rules for the fictitious wallet. Everything here is configurable and visible.

Nothing here executes a real purchase. These are simulation limits.
"""
from dataclasses import dataclass


@dataclass
class Config:
    # Fictitious capital, in dollars
    capital_inicial: float = 10_000.0
    # Maximum per coin, so as not to concentrate everything in a single bet
    max_por_moeda_pct: float = 0.04  # 4% — 20 coins x 4% = up to 80% invested (was 16% x 5, then 8% x 10; lowered as the list grew to 20 on 2026-12-11, per PLANO_FUTURO.md)
    # Buy/sell score thresholds are NOT here: the single source of
    # truth is agente.VARIANTES (frozen, versioned per thesis, gate
    # P0.5). This field only gates the generic Carteira.comprar
    # helper, which the live agent does not call.
    score_minimo: float = 60.0
    # Minimum OBSERVED 7-day momentum for a long entry: a filter, not
    # an estimate of future return. Predictive value is measured separately.
    ganho_minimo_pct: float = 0.02
    # Sells if it falls this % from the purchase (simulation stop)
    stop_loss_pct: float = 0.15  # 15%
    # Binance fee model (the real robot will trade on Binance, not
    # on a DEX — PLANO_FUTURO.md section 4). The simulator uses EXACTLY
    # the same fees as the robot, so its performance predicts the robot's:
    # - Long (spot): taker 0.1% (standard Binance spot fee, no BNB discount)
    # - Short (USDT futures): taker 0.05% (standard Binance futures fee)
    # - Slippage: 0.05% conservative provision (Binance's deep liquidity
    #   in the tracked coins; not a fee, it is price impact)
    # - Gas: US$ 0 — on Binance there is no gas per trade (it only existed on the DEX)
    taxa_spot_pct: float = 0.001     # 0.1% — long (spot)
    taxa_futures_pct: float = 0.0005  # 0.05% — short (futures)
    slippage_pct: float = 0.0005     # 0.05% — slippage provision
    gas_usd: float = 0.0             # no gas on Binance
    # Maximum number of coins in the wallet (20 monitored since 2026-12-11)
    max_moedas: int = 20
    # 6th coin: the dollar stablecoin (USDC), which is the cash.
    # The cash is NOT scored or bought/sold like the others:
    # it is the reserve. Sales return to it.
    stablecoin: str = "usdc"
    # Minimum reserve in stablecoin: the cash (USDC) never falls below
    # this. With 20%, up to 80% can work; US$ 2,000 always stay
    # set aside to buy the dip or ride out a drop. The cash
    # does NOT sit idle forever: when a coin is sold, the
    # money returns to USDC and can be used for the next purchase.
    reserva_minima_stablecoin_pct: float = 0.20  # 20%
    # Short (bet on a drop), only for bitcoin, ethereum, binancecoin
    # and solana, no leverage.
    # It is like selling borrowed coins: it gains if the price falls, loses if it rises.
    # That is why the size is smaller and the stop is tighter than the long's.
    short_moedas: tuple = ("bitcoin", "ethereum", "binancecoin", "solana")
    short_pct: float = 0.08  # 8% of capital per short
    score_maximo_short: float = 50.0  # only opens a short with score <= 50 AND negative momentum
    stop_short_pct: float = 0.10  # 10% — if it rises 10% from entry, it closes
    # Gate P0.3 (portao.py, approved 2026-12-15): funding resolved or
    # no new shorts. The Binance futures funding endpoint is
    # unreachable from the cloud region; funding before 2026-12-16
    # was charged as zero live and is re-measured from settled OKX
    # proxy rates where reconstructable (funding_liquidado.py,
    # 2026-12-17); since then an OKX proxy is measured/applied every
    # cycle and every shortable coin is observed every cycle, so the
    # clock can complete even with no short open. Historical short
    # P&L stays provisional (proxy, unverified). This stays False — new
    # shorts suspended — until a funding source is verified applied
    # every cycle for at least 7 consecutive days and that record is
    # written down; only then may it flip, in a dated commit. Already
    # open shorts are still managed and closed normally.
    funding_verificado: bool = False
    # Cooldown after a stop: a coin whose stop fired rests this many
    # cycles (hours) before it can be traded again — no immediate
    # re-entry at a worse price right after the stop. Take-profit
    # closes do NOT trigger a cooldown, only stops do.
    cooldown_pos_stop_ciclos: int = 3
    # Risk governor (gate P0.5, governador.py): pause NEW buys when the
    # wallet's total value falls more than this from its 24h peak;
    # alert past the 72h fall, and when the value stays below the
    # capital floor for the given number of days. Sells, stops and
    # take-profit are never paused; the ruler sleeves are exempt.
    governador_drawdown_dia_pct: float = 0.10    # >10% in 24h: pause buys
    governador_drawdown_3dias_pct: float = 0.15  # >15% in 72h: alert
    governador_capital_minimo_pct: float = 0.85  # below 85% of capital...
    governador_dias_capital_baixo: int = 5       # ...for 5+ days: alert
    # Anti-scam filters (see antigolpe.py — passing them is no guarantee)
    liquidez_minima_usd: float = 10_000.0
    volume_minimo_24h_usd: float = 1_000.0
    idade_minima_par_dias: float = 1.0

    def taxa_pct(self, tipo: str = "long") -> float:
        """All-in fee rate for a trade: taker + slippage (gate P0.5).

        This is the single source for fee rates — agente and
        portfolio both read them from here, never from their own
        constants, so a fee change cannot drift between the amount
        deducted from cash and the amount recorded in the history.
        """
        taker = self.taxa_spot_pct if tipo == "long" else self.taxa_futures_pct
        return taker + self.slippage_pct

    def custo_trade(self, valor_usd: float, tipo: str = "long") -> float:
        """Fee in US$ on `valor_usd`, rounded to cents as recorded."""
        return round(valor_usd * self.taxa_pct(tipo) + self.gas_usd, 2)


DEFAULT_CONFIG = Config()
