"""Carteira fictícia (paper trading).

Só mexe com números em memória. Não conecta em corretora, DEX ou carteira.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .config import Config


@dataclass
class Trade:
    moeda: str
    tipo: str  # "compra" ou "venda"
    preco: float
    valor_usd: float
    motivo: str


@dataclass
class Carteira:
    config: Config
    caixa_usd: float = 0.0
    posicoes: dict[str, dict] = field(default_factory=dict)  # moeda -> {qtd, preco_medio}
    trades: list[Trade] = field(default_factory=list)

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
        taxa = valor * self.config.taxa_trade_pct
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
            queda = (preco - pos["preco_medio"]) / pos["preco_medio"]
            if queda <= -self.config.stop_loss_pct:
                valor = pos["qtd"] * preco * (1 - self.config.taxa_trade_pct)
                self.caixa_usd += valor
                self.trades.append(
                    Trade(moeda, "venda", preco, round(valor, 2), f"stop {queda:.1%}")
                )
                del self.posicoes[moeda]
