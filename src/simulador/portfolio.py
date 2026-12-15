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
    # Fee actually deducted from cash for this trade (gate P0.5:
    # recorded fees must equal deducted fees).
    taxa_usd: float = 0.0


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
    # Cooldowns after stops: coin -> cycle number when its stop fired.
    # While the cooldown lasts, the agent does not open a new position
    # in that coin (long or short). Persisted in estado.json.
    cooldowns: dict[str, int] = field(default_factory=dict)

    def __post_init__(self):
        if self.caixa_usd == 0:
            self.caixa_usd = self.config.capital_inicial

    def valor_total(self, precos_atuais: dict[str, float]) -> float:
        total = self.caixa_usd
        for moeda, pos in self.posicoes.items():
            total += pos["qtd"] * precos_atuais.get(moeda, pos["preco_medio"])
        return round(total, 2)

    def comprar(self, moeda: str, preco: float, score: float) -> bool:
        """Buys up to the per-coin cap, respecting the reserve floor.

        The cap is on money committed to the coin (gross, fees included),
        not per call: re-buying a coin already at the cap is refused
        instead of stacking another full slice on top of it. A partial
        top-up below the cap averages into the position, updating
        `preco_medio` (same formula as the rulers' `_comprar_regua` in
        agente.py), so the stop is measured against the real average
        entry, not the first buy. The cash never falls below the
        stablecoin reserve floor (a % of the initial capital here;
        the live agent checks the same floor against the current total
        value, which this method cannot see without every price).

        Before this fix, the weekly backtest re-bought open positions
        at full size with a stale average price and drove the cash to
        US$ 0.00, breaking both the per-coin cap and the reserve it
        claimed to respect (adversarial review 2026-12-09, item C2).
        The live agent does not call this method — it sizes buys
        inline in rodar_ciclo — so no live thesis changes behaviour.
        """
        if score < self.config.score_minimo or preco <= 0:
            return False
        pos = self.posicoes.get(moeda)
        if pos is not None and pos["qtd"] < 0:
            return False  # short open in this coin: never stack a long on it
        if len(self.posicoes) >= self.config.max_moedas and moeda not in self.posicoes:
            return False
        taxa_pct = self.config.taxa_spot_pct + self.config.slippage_pct
        teto = self.config.capital_inicial * self.config.max_por_moeda_pct
        # Money already committed to this coin, gross of fees: the cost
        # basis (qtd x preco_medio) is net of the entry fee.
        investido = pos["qtd"] * pos["preco_medio"] / (1 - taxa_pct) if pos else 0.0
        reserva = self.config.capital_inicial * self.config.reserva_minima_stablecoin_pct
        valor = min(teto - investido, self.caixa_usd - reserva)
        if valor < 1.0:
            # At the cap, at the reserve floor, or only dust left:
            # no trade. (US$ 1 minimum keeps weekly re-evaluation from
            # recording cent-sized top-ups as trades.)
            return False
        taxa = valor * taxa_pct
        qtd_nova = (valor - taxa) / preco
        self.caixa_usd -= valor
        if pos:
            qtd_total = pos["qtd"] + qtd_nova
            preco_medio = (pos["qtd"] * pos["preco_medio"] + (valor - taxa)) / qtd_total
            self.posicoes[moeda] = {"qtd": qtd_total, "preco_medio": preco_medio}
        else:
            self.posicoes[moeda] = {"qtd": qtd_nova, "preco_medio": preco}
        self.trades.append(Trade(moeda, "compra", preco, round(valor, 2), f"score {score}", round(taxa, 2)))
        return True

    def em_cooldown(self, moeda: str, ciclo: int) -> bool:
        """True while the post-stop cooldown for this coin is active.

        Active for `cooldown_pos_stop_ciclos` cycles counting from the
        cycle the stop fired (that cycle included): with 3 cycles, a
        stop at cycle N blocks re-entry in cycles N, N+1 and N+2.
        """
        inicio = self.cooldowns.get(moeda)
        if inicio is None:
            return False
        return 0 <= ciclo - inicio < self.config.cooldown_pos_stop_ciclos

    def cooldown_restante(self, moeda: str, ciclo: int) -> int:
        """Cycles of cooldown still left for this coin (0 if none)."""
        inicio = self.cooldowns.get(moeda)
        if inicio is None:
            return 0
        return max(0, self.config.cooldown_pos_stop_ciclos - (ciclo - inicio))

    def verificar_stop(self, precos_atuais: dict[str, float],
                       ciclo: int = 0) -> list[dict]:
        """Closes positions past their stop and returns one event per stop.

        The returned events are the audit trail: the caller (rodar_ciclo)
        records them as "venda" decisions in historico.csv, so a stop
        close is visible in the history, counts as a trade and its fee
        enters taxas_acumuladas — instead of silently vanishing from
        the books while only the cash moved.

        A stop also starts the cooldown for that coin (see em_cooldown):
        no new position in it until the cooldown expires.
        """
        stops: list[dict] = []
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
                    taxa = -pos["qtd"] * preco * taxa_fut
                    # Net of the buy-back fee; the entry fee is
                    # already embedded in qtd (gate P0.5).
                    lucro = round(-pos["qtd"] * (pos["preco_medio"] - preco) - taxa, 2)
                    self.caixa_usd -= custo_recompra
                    self.trades.append(
                        Trade(moeda, "venda", preco, round(custo_recompra, 2),
                              f"short stop {variacao:.1%}", round(taxa, 2))
                    )
                    del self.posicoes[moeda]
                    self.cooldowns[moeda] = ciclo
                    stops.append({
                        "moeda": moeda, "preco": preco, "variacao": variacao,
                        "tipo": "short",
                        "taxa_usd": round(taxa, 2),
                        "valor_usd": round(custo_recompra, 2),
                        "motivo": (f"short stop {variacao:.1%}: price rose above the "
                                   f"+{self.config.stop_short_pct:.0%} stop, "
                                   f"profit/loss net of fees US$ {lucro}"),
                    })
                continue
            if variacao <= -self.config.stop_loss_pct:
                taxa_spot = self.config.taxa_spot_pct + self.config.slippage_pct
                valor = pos["qtd"] * preco * (1 - taxa_spot)
                taxa = pos["qtd"] * preco * taxa_spot
                lucro = round(pos["qtd"] * (preco - pos["preco_medio"]) - taxa, 2)
                self.caixa_usd += valor
                self.trades.append(
                    Trade(moeda, "venda", preco, round(valor, 2), f"stop {variacao:.1%}", round(taxa, 2))
                )
                del self.posicoes[moeda]
                self.cooldowns[moeda] = ciclo
                stops.append({
                    "moeda": moeda, "preco": preco, "variacao": variacao,
                    "tipo": "long",
                    "taxa_usd": round(taxa, 2),
                    "valor_usd": round(valor, 2),
                    "motivo": (f"stop {variacao:.1%}: price fell below the "
                               f"-{self.config.stop_loss_pct:.0%} stop, "
                               f"profit/loss net of exit fee US$ {lucro}"),
                })
        return stops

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
        self.trades.append(Trade(moeda, "short", preco, round(valor, 2), f"score {score}", round(custo, 2)))
        return True

    def fechar_short(self, moeda: str, preco: float) -> float:
        """Closes a short by buying back. Returns P&L net of fees.

        The entry fee is embedded in qtd (the cash received at open
        was valor - entry fee), so net P&L = gross price P&L minus
        the buy-back fee — and equals the round-trip cash change
        (gate P0.5).
        """
        pos = self.posicoes.get(moeda)
        if not pos or pos["qtd"] >= 0:
            return 0.0
        taxa_fut = self.config.taxa_futures_pct + self.config.slippage_pct
        taxa = -pos["qtd"] * preco * taxa_fut
        custo_recompra = -pos["qtd"] * preco * (1 + taxa_fut)
        lucro_liquido = round(-pos["qtd"] * (pos["preco_medio"] - preco) - taxa, 2)
        self.caixa_usd -= custo_recompra
        self.trades.append(Trade(moeda, "venda", preco, round(custo_recompra, 2), "short closed", round(taxa, 2)))
        del self.posicoes[moeda]
        return lucro_liquido
