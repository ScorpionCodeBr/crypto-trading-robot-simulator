"""Fictitious wallet (paper trading).

It only moves numbers in memory. It does not connect to any exchange, DEX or wallet.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite

from .config import Config


def numero_finito(valor) -> bool:
    """A real finite number: never a boolean (True == 1.0), text,
    None, NaN/infinity, or an integer too large for a float
    (math.isfinite(10**400) raises OverflowError)."""
    if type(valor) is float:
        return isfinite(valor)
    if type(valor) is not int:      # bool is not int by type()
        return False
    try:
        return isfinite(valor)
    except OverflowError:
        return False


def preco_valido(preco) -> bool:
    """A price that can be a market: finite and positive.

    Adversarial round 2026-12-18: a 0.0 price stopped a long out
    for US$ 0 (position destroyed), a NaN price was bought (every
    NaN comparison is False, so `preco <= 0` let it through), a
    negative price opened a "short" with a positive quantity, and
    0.0 crashed abrir_short with ZeroDivisionError. Data quality
    breakers run in shadow only, so the wallet itself must refuse.
    Later the same day: True still passed here (a US$ 1.00 coin)
    and a 400-digit integer crashed it, and the agent's inline
    buys/sells and the rulers never called this at all -- it is
    public now so every decision path asks the same question.
    """
    return numero_finito(preco) and preco > 0


_preco_valido = preco_valido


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
        # A NaN score compared False against the floor and bought
        # (2026-12-18); an unmeasured score is not a high score.
        if (not numero_finito(score) or score < self.config.score_minimo
                or not _preco_valido(preco)):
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
        # Cents-exact (gate P0.5, 2026-12-18): the fee deducted is
        # config.custo_trade -- the same rounded number recorded.
        # The unrounded fee differed from the recorded one by up to
        # half a cent, enough to flip the saved cash by a cent
        # against the history (gross US$ 130.00: fee 0.195 deducted,
        # 0.20 recorded).
        valor = round(valor, 2)
        taxa = self.config.custo_trade(valor)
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
        if isinstance(inicio, bool) or not isinstance(inicio, int):
            # Cooldowns come straight from estado.json: text crashed
            # the cycle and NaN silently cancelled the cooldown
            # (2026-12-18). A corrupt start fails closed for that
            # coin until the state is fixed, never re-enters blind.
            return True
        return 0 <= ciclo - inicio < self.config.cooldown_pos_stop_ciclos

    def cooldown_restante(self, moeda: str, ciclo: int) -> int:
        """Cycles of cooldown still left for this coin (0 if none)."""
        inicio = self.cooldowns.get(moeda)
        if inicio is not None and (isinstance(inicio, bool)
                                   or not isinstance(inicio, int)):
            return self.config.cooldown_pos_stop_ciclos  # corrupt: see above
        if inicio is None or ciclo < inicio:
            return 0   # a future start is not an 8-cycle cooldown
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
            if (not _preco_valido(preco)
                    or not _preco_valido(pos.get("preco_medio"))
                    or not numero_finito(pos.get("qtd"))):
                continue   # no market price, no stop: never sell for 0
            variacao = (preco - pos["preco_medio"]) / pos["preco_medio"]
            if pos["qtd"] < 0:
                # Short: loses if the price RISES. Stop at +10%.
                if variacao >= self.config.stop_short_pct:
                    taxa = self.config.custo_trade(-pos["qtd"] * preco, "short")
                    custo_recompra = round(-pos["qtd"] * preco + taxa, 2)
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
                taxa = self.config.custo_trade(pos["qtd"] * preco)
                valor = round(pos["qtd"] * preco - taxa, 2)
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
        if (moeda not in self.config.short_moedas
                or not numero_finito(score)
                or score > self.config.score_maximo_short):
            return False   # a NaN score opened a short (2026-12-18)
        if not _preco_valido(preco):
            return False
        if moeda in self.posicoes:
            return False
        valor = round(self.config.capital_inicial * self.config.short_pct, 2)
        # Binance fees (futures): taker 0.05% + slippage 0.05% = 0.10%,
        # cents-exact from config (the number the history records).
        custo = self.config.custo_trade(valor, "short")
        if valor <= custo:
            return False
        qtd = -(valor - custo) / preco
        self.caixa_usd += valor - custo
        # Quantity NOT rounded to 6 decimals (2026-12-18): on a
        # US$ 99,991 coin that rounding invented/destroyed up to
        # ~US$ 0.05 of liability against the cash received. New
        # shorts are suspended, so no live position changes.
        self.posicoes[moeda] = {"qtd": qtd, "preco_medio": preco, "tipo": "short"}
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
        if (not pos or not numero_finito(pos.get("qtd"))
                or pos["qtd"] >= 0 or not _preco_valido(preco)
                or not _preco_valido(pos.get("preco_medio"))):
            return 0.0
        taxa = self.config.custo_trade(-pos["qtd"] * preco, "short")
        custo_recompra = round(-pos["qtd"] * preco + taxa, 2)
        lucro_liquido = round(-pos["qtd"] * (pos["preco_medio"] - preco) - taxa, 2)
        self.caixa_usd -= custo_recompra
        self.trades.append(Trade(moeda, "venda", preco, round(custo_recompra, 2), "short closed", round(taxa, 2)))
        del self.posicoes[moeda]
        return lucro_liquido
