"""Regras da carteira fictícia. Tudo aqui é configurável e visível.

Nada aqui executa compra real. São limites de simulação.
"""
from dataclasses import dataclass


@dataclass
class Config:
    # Capital fictício, em dólares
    capital_inicial: float = 10_000.0
    # Máximo por moeda, para não concentrar tudo numa aposta só
    max_por_moeda_pct: float = 0.10  # 10%
    # Só compra moedas com score >= este valor
    score_minimo: float = 60.0
    # Vende se cair este % desde a compra (stop de simulação)
    stop_loss_pct: float = 0.15  # 15%
    # Taxa fictícia de negociação, para o backtest não ser otimista demais
    taxa_trade_pct: float = 0.001  # 0,1%
    # Quantas moedas, no máximo, na carteira
    max_moedas: int = 5
    # 6ª moeda: a stablecoin em dólar (USDC), que é o caixa.
    # O caixa NÃO é pontuado nem comprado/vendido como as outras:
    # ele é a reserva. Vendas voltam para ela.
    stablecoin: str = "usdc"
    # Reserva mínima em stablecoin: nunca investir mais que o resto.
    # Com 50%, no máximo metade do capital fica em moedas voláteis.
    reserva_minima_stablecoin_pct: float = 0.50  # 50%
    # Filtros anti-golpe (ver antigolpe.py — passar neles não é garantia)
    liquidez_minima_usd: float = 10_000.0
    volume_minimo_24h_usd: float = 1_000.0
    idade_minima_par_dias: float = 1.0


DEFAULT_CONFIG = Config()
