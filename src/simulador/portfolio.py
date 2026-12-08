"""Fictitious wallet (paper trading).

It only moves numbers in memory. It does not connect to any exchange, DEX or wallet.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .config import Config


@dataclass
class Trade:
    moeda: str
    tipo: str  # "compra" or "venda"
    preco: float
    valor_usd: float
    motivo: str


@dataclass
class Carteira:
    config: Config
    caixa_usd: float = 0.0
    posicoes: dict[str, dict] = field(default_factory=dict)  # coin -> {qtd, preco_medio}
    trades: list[Trade] = field(default_factory=list)
    # Accumulated funding from shorts (can be negative = received).
    # Funding is the periodic futures fee: every 8h, whoever is
    # long pays whoever is short (positive rate) or the reverse.
    # A short open indefinitely pays/receives funding
    # forever — that is why it enters the cash every cycle.
    funding_acumulado_usd: float = 0.0

    def __post_init__(self):
        if self.caixa_usd == 0:
            self.caixa_usd = self.config.capital_inicial

    def valor_total(self, precos_atuais: dict[str, float]) -> float:
        total = self.caixa_usd
        for moeda, pos in self.posicoes.items():
            total += pos["qtd"] * precos_atuais.get(moeda, pos["preco_medio"])
        return round(total, 2)

    def comprar(self, moeda: str, preco: float, score: float) -> bool:
        if score < self.config.score_minimo:
            return False
        if len(self.posicoes) >= self.config.max_moedas and moeda not in self.posicoes:
            return False
        valor = self.config.capital_inicial * self.config.max_por_moeda_pct
        valor = min(valor, self.caixa_usd)
        if valor <= 0:
            return False
        taxa = valor * (self.config.taxa_spot_pct + self.config.slippage_pct)
        qtd = (valor - taxa) / preco
        self.caixa_usd -= valor
        pos = self.posicoes.get(moeda, {"qtd": 0.0, "preco_medio": preco})
        pos["qtd"] += qtd
        self.posicoes[moeda] = pos
        self.trades.append(Trade(moeda, "compra", preco, round(valor, 2), f"score {score}"))
        return True

    def verificar_stop(self, precos_atuais: dict[str, float]) -> None:
        for moeda in list(self.posicoes):
            pos = self.posicoes[moeda]
            preco = precos_atuais.get(moeda)
            if preco is None:
                continue
            variacao = (preco - pos["preco_medio"]) / pos["preco_medio"]
            if pos["qtd"] < 0:
                # Short: loses if the price RISES. Stop at +10%.
                if variacao >= self.config.stop_short_pct:
                    taxa_fut = self.config.taxa_futures_pct + self.config.slippage_pct
                    custo_recompra = -pos["qtd"] * preco * (1 + taxa_fut)
                    self.caixa_usd -= custo_recompra
                    self.trades.append(
                        Trade(moeda, "venda", preco, round(custo_recompra, 2),
                              f"short stop {variacao:.1%}")
                    )
                    del self.posicoes[moeda]
                continue
            if variacao <= -self.config.stop_loss_pct:
                taxa_spot = self.config.taxa_spot_pct + self.config.slippage_pct
                valor = pos["qtd"] * preco * (1 - taxa_spot)
                self.caixa_usd += valor
                self.trades.append(
                    Trade(moeda, "venda", preco, round(valor, 2), f"stop {variacao:.1%}")
                )
                del self.posicoes[moeda]

    def abrir_short(self, moeda: str, preco: float, score: float) -> bool:
        """Opens a short with no leverage: sells borrowed coins, gains if it falls.

        The position keeps a negative qtd. The cash receives the sale value
        minus the fees; to close, it must buy back (the agent does
        this when the score rises again or the stop triggers).
        """
        if moeda not in self.config.short_moedas or score > self.config.score_maximo_short:
            return False
        if moeda in self.posicoes:
            return False
        valor = self.config.capital_inicial * self.config.short_pct
        # Binance fees (futures): taker 0.05% + slippage 0.05% = 0.10%.
        custo = valor * (self.config.taxa_futures_pct + self.config.slippage_pct)
        if valor <= custo:
            return False
        qtd = -(valor - custo) / preco
        self.caixa_usd += valor - custo
        self.posicoes[moeda] = {"qtd": round(qtd, 6), "preco_medio": preco, "tipo": "short"}
        self.trades.append(Trade(moeda, "short", preco, round(valor, 2), f"score {score}"))
        return True

    def fechar_short(self, moeda: str, preco: float) -> float:
        """Closes a short by buying back. Returns the profit/loss in US$."""
        pos = self.posicoes.get(moeda)
        if not pos or pos["qtd"] >= 0:
            return 0.0
        taxa_fut = self.config.taxa_futures_pct + self.config.slippage_pct
        custo_recompra = -pos["qtd"] * preco * (1 + taxa_fut)
        self.caixa_usd -= custo_recompra
        self.trades.append(Trade(moeda, "venda", preco, round(custo_recompra, 2), "short closed"))
        del self.posicoes[moeda]
        return round(-pos["qtd"] * (pos["preco_medio"] - preco), 2)
