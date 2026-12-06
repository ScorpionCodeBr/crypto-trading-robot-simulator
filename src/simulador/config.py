"""Regras da carteira fictícia. Tudo aqui é configurável e visível.

Nada aqui executa compra real. São limites de simulação.
"""
from dataclasses import dataclass


@dataclass
class Config:
    # Capital fictício, em dólares
    capital_inicial: float = 10_000.0
    # Máximo por moeda, para não concentrar tudo numa aposta só
    max_por_moeda_pct: float = 0.16  # 16% — 5 moedas x 16% = até 80% investido
    # Só compra moedas com score >= este valor
    score_minimo: float = 60.0
    # Vende se cair este % desde a compra (stop de simulação)
    stop_loss_pct: float = 0.15  # 15%
    # Modelo de taxas da Binance (o robô real vai operar na Binance, não
    # numa DEX — PLANO_FUTURO.md seção 4). O simulador usa EXATAMENTE as
    # mesmas taxas do robô, para o desempenho dele prever o do robô:
    # - Long (spot): taker 0,1% (taxa padrão Binance spot, sem desconto BNB)
    # - Short (futuros USDT): taker 0,05% (taxa padrão Binance futures)
    # - Slippage: 0,05% de provisão conservadora (liquidez profunda da
    #   Binance nas moedas acompanhadas; não é taxa, é impacto de preço)
    # - Gás: US$ 0 — na Binance não existe gás por trade (só existia na DEX)
    taxa_spot_pct: float = 0.001     # 0,1% — long (spot)
    taxa_futures_pct: float = 0.0005  # 0,05% — short (futuros)
    slippage_pct: float = 0.0005     # 0,05% — provisão de slippage
    gas_usd: float = 0.0             # sem gás na Binance
    # Quantas moedas, no máximo, na carteira
    max_moedas: int = 5
    # 6ª moeda: a stablecoin em dólar (USDC), que é o caixa.
    # O caixa NÃO é pontuado nem comprado/vendido como as outras:
    # ele é a reserva. Vendas voltam para ela.
    stablecoin: str = "usdc"
    # Reserva mínima em stablecoin: o caixa (USDC) nunca cai abaixo
    # disso. Com 20%, até 80% pode trabalhar; US$ 2.000 ficam sempre
    # guardados para comprar na baixa ou segurar uma queda. O caixa
    # NÃO fica parado para sempre: quando uma moeda é vendida, o
    # dinheiro volta para USDC e pode ser usado na próxima compra.
    reserva_minima_stablecoin_pct: float = 0.20  # 20%
    # Short (aposta na queda), só para bitcoin e ethereum, sem alavancagem.
    # É como vender emprestado: ganha se o preço cair, perde se subir.
    # Por isso o valor é menor e o stop é mais curto que o do long.
    short_moedas: tuple = ("bitcoin", "ethereum", "binancecoin", "solana")
    short_pct: float = 0.08  # 8% do capital por short
    score_maximo_short: float = 50.0  # só abre short com score <= 50 E momentum negativo
    stop_short_pct: float = 0.10  # 10% — se subir 10% desde a entrada, fecha
    # Filtros anti-golpe (ver antigolpe.py — passar neles não é garantia)
    liquidez_minima_usd: float = 10_000.0
    volume_minimo_24h_usd: float = 1_000.0
    idade_minima_par_dias: float = 1.0


DEFAULT_CONFIG = Config()
