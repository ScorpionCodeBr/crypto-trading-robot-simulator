"""Tournament theses added 2026-12-17 — nine new paper-trading sleeves.

Why this module exists: the eleven live models (``agente.VARIANTES``)
are almost all variations of one idea — the hand-built 0-100 score
with different thresholds — plus two rulers. That measures thresholds,
not hypotheses. The owner authorised on 2026-12-17 adding as many
theses/models as technically necessary, so this module adds nine
structurally different, classic, long-only hypotheses, each in its own
fictional US$ 10,000 wallet, and registers the ones that were rejected
and why (see THESES.md / THESES.pt-BR.md, the full tournament record).

Rules every thesis here obeys (frozen at birth, never retuned under
the same version):

- Paper only. No real money, no leverage, no shorts (new shorts are
  suspended while funding is unverified, gate P0.3 in PORTAO.md).
- Signals read CLOSED daily closes only (``SeriePrecos.precos``, gate
  P0.2). The still-open day's price (``preco_execucao``) is used only
  to execute, to check stops and to value the wallet — never to form a
  signal, so there is no lookahead and no intra-day signal churn: a
  signal can only change when a new daily candle closes.
- The live cycle fetches 40 daily closes, so every indicator below
  needs at most 30 closed closes. The fetch window was NOT widened:
  the old score's volatility reads the whole window, so widening it
  would silently change the eleven live models' decisions and break
  their running sample. Classic long windows (SMA 50/200, Donchian
  55, 12-month momentum) are therefore honestly out of reach here;
  the windows used are the classic shapes at the largest size the
  data allows, declared per thesis.
- Same fees as every other model (``config.custo_trade``: spot taker
  plus slippage provision, single source, gate P0.5), same 20%
  stablecoin reserve floor, same risk governor (new buys pause after
  a >10% fall from the 24h peak; sells and stops never pause).
- Anti-churn, by construction: a coin sold this cycle is never bought
  back in the same cycle; a post-stop cooldown blocks re-entry; buys
  are blocked while the live price is more than 7% below the last
  closed close (a crash in progress is not an entry); rebalancing
  theses trade only on their weekly cycle and only outside a
  tolerance band, so repeating a cycle with the same prices trades
  nothing (tested).
- Fail closed on bad data: a coin whose recent closes contain NaN,
  infinity or a non-positive price, or whose live price is missing
  or invalid, is skipped that cycle — held positions are kept, never
  sold at a guessed price.
- A sleeve is born by code, not by hand: the first cycle that runs it
  (cycle 1, no state file yet) starts from the fictional US$ 10,000
  the caller initialises and records a birth row in its history with
  the date, version and capital. Existing wallets are never touched.

Parameters below are classic textbook values fixed BEFORE any live
cycle of these sleeves. A trade-count diagnostic on the recorded
snapshots was run afterwards, only to prove the code trades at a
measurable frequency, and no parameter was changed in response to
it (see THESES.md). No parameter grid was run. If a thesis fails its
pre-registered criteria it is discarded, not retuned.

This is NOT financial advice and does NOT promise profit. Most of
these theses will probably lose to the rulers; that is the point of
measuring them.
"""
from __future__ import annotations

import statistics

from .config import Config
from .data import SeriePrecos
from .portfolio import Carteira, numero_finito, preco_valido

# Common frozen guards (all tournament theses).
QUEDA_INTRADIARIA_MAXIMA_COMPRA = 0.07  # no buy >7% below last close
CICLOS_POR_SEMANA = 168                 # 1 cycle = 1 hour
TRADE_MINIMO_USD = 25.0                 # no dust trades

# The nine theses. ``versao`` is immutable: a changed rule is a new
# version with its own wallet, never an edit here (gate discipline).
# ``criterio`` is the pre-registered judgement floor, in machine-
# readable form so a future collector does not have to parse prose:
# judge only after ``dias_minimos`` live days AND the sample floor
# (``fechados_minimos`` closed positions, or ``eventos_minimos``
# rebalance/regime events for the low-frequency theses whose "venda"
# rows are partial trims or basket bursts, not closed trades);
# success = beat buy-and-hold AND DCA over the SAME window from this
# sleeve's birth, net of all fees and of the hypothetical closing
# fee on open positions, with maximum drawdown at or below
# ``drawdown_maximo_pct``. Failing any leg after the floor = discarded.
VARIANTES_TORNEIO = {
    # 1. Donchian breakout (turtle shape): buy a 20-day closing high,
    #    sell a 10-day closing low. No score, no average, no target.
    "rompimento_donchian": {
        "versao": "rompimento_donchian-v1", "motor": "torneio",
        "permitir_short": False,
        "canal_entrada_dias": 20, "canal_saida_dias": 10,
        "fatia_por_moeda_pct": 0.08, "stop_loss_pct": 0.12,
        "criterio": {"dias_minimos": 30, "fechados_minimos": 15,
                     "drawdown_maximo_pct": 20.0},
        "frequencia_esperada": "2-8 entries/month across 20 coins",
    },
    # 2. Moving-average crossover with a dead band: SMA7 vs SMA21,
    #    0.5% hysteresis each way so a flat market does not whipsaw.
    "cruzamento_medias": {
        "versao": "cruzamento_medias-v1", "motor": "torneio",
        "permitir_short": False,
        "media_curta_dias": 7, "media_longa_dias": 21,
        "histerese_pct": 0.005,
        "fatia_por_moeda_pct": 0.06, "stop_loss_pct": 0.12,
        "criterio": {"dias_minimos": 30, "fechados_minimos": 20,
                     "drawdown_maximo_pct": 20.0},
        "frequencia_esperada": "4-12 entries/month across 20 coins",
    },
    # 3. RSI mean reversion with a knife filter, a tight stop and a
    #    time stop: oversold bounces or it was not oversold, it was
    #    falling. Distinct from `reversao` (score <= 35, no stop
    #    tighter than -15%, no time limit).
    "rsi_reversao": {
        "versao": "rsi_reversao-v1", "motor": "torneio",
        "permitir_short": False,
        "rsi_dias": 14, "rsi_compra_maximo": 30.0,
        "rsi_venda_minimo": 55.0,
        "distancia_maxima_media21_pct": 0.25,
        "stop_tempo_ciclos": 14 * 24,
        "fatia_por_moeda_pct": 0.05, "stop_loss_pct": 0.08,
        "criterio": {"dias_minimos": 30, "fechados_minimos": 30,
                     "drawdown_maximo_pct": 15.0},
        "frequencia_esperada": "6-20 entries/month, regime-dependent",
    },
    # 4. Cross-sectional momentum: weekly, hold only the 5 strongest
    #    14-day returns that are actually positive. Relative strength,
    #    not an absolute score every coin can pass at once.
    "momentum_top5": {
        "versao": "momentum_top5-v1", "motor": "torneio",
        "permitir_short": False,
        "retorno_dias": 14, "top_k": 5,
        "fatia_por_moeda_pct": 0.12, "stop_loss_pct": 0.12,
        "tolerancia_rebalanceio_usd": 300.0,
        "criterio": {"dias_minimos": 60, "fechados_minimos": 20,
                     "drawdown_maximo_pct": 20.0},
        "frequencia_esperada": "weekly rebalance, ~1-3 swaps/week",
    },
    # 5. Volatility targeting, bitcoin only: exposure scales so the
    #    wallet's expected daily volatility stays near 1.2%, capped
    #    at the 80% envelope. No direction signal at all — the thesis
    #    is that sizing alone beats fixed exposure on drawdown.
    "volatilidade_alvo": {
        "versao": "volatilidade_alvo-v1", "motor": "torneio",
        "permitir_short": False,
        "moeda": "bitcoin", "volatilidade_dias": 20,
        "volatilidade_alvo_diaria": 0.012,
        "exposicao_maxima_pct": 0.80,
        "tolerancia_rebalanceio_usd": 250.0,
        "criterio": {"dias_minimos": 60, "eventos_minimos": 6,
                     "drawdown_maximo_pct": 15.0},
        "frequencia_esperada": "weekly check, ~1-3 adjustments/month",
    },
    # 6. Inverse-volatility risk parity: always invested (75%),
    #    weights proportional to 1/volatility, 10% cap per coin, a
    #    crash exclusion. Allocation thesis, not a timing thesis.
    "paridade_risco": {
        "versao": "paridade_risco-v1", "motor": "torneio",
        "permitir_short": False,
        "volatilidade_dias": 20, "investido_pct": 0.75,
        "teto_por_moeda_pct": 0.10,
        "queda_7d_exclusao_pct": 0.30,
        "tolerancia_rebalanceio_usd": 150.0,
        "criterio": {"dias_minimos": 60, "eventos_minimos": 8,
                     "drawdown_maximo_pct": 25.0},
        "frequencia_esperada": "weekly rebalance, most coins inside the band",
    },
    # 7. Smart cash / risk-on-risk-off: one regime switch (bitcoin vs
    #    its 21-day average, with hysteresis) moves the whole basket
    #    between 75% invested and 100% stablecoin. Distinct from the
    #    regime-exit candidate, which still picks coins by score.
    "caixa_inteligente": {
        "versao": "caixa_inteligente-v1", "motor": "torneio",
        "permitir_short": False,
        "moeda_regime": "bitcoin", "media_dias": 21,
        "histerese_pct": 0.01, "retorno_dias": 14,
        "queda_14d_saida_pct": 0.05,
        "queda_intradiaria_emergencia_pct": 0.10,
        "fatia_por_moeda_pct": 0.0375,
        "criterio": {"dias_minimos": 60, "eventos_minimos": 3,
                     "drawdown_maximo_pct": 15.0},
        "frequencia_esperada": "1-3 regime flips/month, in basket bursts",
    },
    # 8. Dip tranches (smart DCA, NOT martingale): equal fixed
    #    tranches, at most 4, each only 10% below the previous one,
    #    hard cap per coin, thesis stop and a +15% exit. Position
    #    size never doubles and the ladder can lose its capped amount.
    "dca_queda": {
        "versao": "dca_queda-v1", "motor": "torneio",
        "permitir_short": False,
        "moedas": ("bitcoin", "ethereum", "solana", "binancecoin"),
        "topo_dias": 30, "queda_minima_do_topo_pct": 0.10,
        "degrau_pct": 0.10, "tranches_maximas": 4,
        "tranche_pct": 0.04, "take_profit_pct": 0.15,
        "stop_loss_pct": 0.20,
        "criterio": {"dias_minimos": 90, "fechados_minimos": 6,
                     "drawdown_maximo_pct": 20.0},
        "frequencia_esperada": "0-6 tranches/month; exits are rare",
    },
    # 9. Trend with a trailing stop: enter strength, then let the
    #    winner run — exit only 12% below the highest close since
    #    entry (or a broken 21-day average). The opposite exit
    #    hypothesis to the score theses' fixed +10% take-profit.
    "tendencia_trailing": {
        "versao": "tendencia_trailing-v1", "motor": "torneio",
        "permitir_short": False,
        "media_dias": 21, "margem_entrada_pct": 0.02,
        "margem_saida_media_pct": 0.03, "trailing_pct": 0.12,
        "fatia_por_moeda_pct": 0.06,
        "criterio": {"dias_minimos": 30, "fechados_minimos": 20,
                     "drawdown_maximo_pct": 20.0},
        "frequencia_esperada": "3-10 entries/month across 20 coins",
    },
    # Experimental sidecar only: NOT in the legacy SLEEVES_TORNEIO list.
    # A new, isolated intent-first cohort has its own birth, wallets and
    # two same-window rulers. Frozen 2026-12-31 in DUAL_MOMENTUM_EXPERIMENT.md.
    "dual_momentum_risco": {
        "versao": "dual_momentum_risco-v1", "motor": "torneio",
        "permitir_short": False, "experimento_externo": True,
        "moeda_regime": "bitcoin", "media_regime_dias": 30,
        "media_ativo_dias": 30, "retorno_dias": 30,
        "volatilidade_dias": 20, "top_k": 5,
        "fatia_por_moeda_pct": 0.16,
        "tolerancia_rebalanceio_usd": 250.0,
        "stop_loss_pct": 0.12,
        "criterio": {"dias_minimos": 90, "fechados_minimos": 30,
                     "drawdown_maximo_pct": 20.0,
                     "exigir_retorno_positivo": True},
        "frequencia_esperada": "weekly top-5 rebalance; daily trend exits",
    },
}
SLEEVES_TORNEIO = [
    nome for nome, params in VARIANTES_TORNEIO.items()
    if not params.get("experimento_externo")
]


# --- Pure indicators (closed closes only; unit-tested) ----------------

def media(fechamentos: list[float], dias: int) -> float | None:
    if dias <= 0 or len(fechamentos) < dias:
        return None
    janela = fechamentos[-dias:]
    return statistics.mean(janela) if all(map(preco_valido, janela)) else None


def retorno(fechamentos: list[float], dias: int) -> float | None:
    """Return over `dias` closed days: last close vs the close `dias`
    days before it. None when the history is too short."""
    if dias <= 0 or len(fechamentos) <= dias:
        return None
    antigo = fechamentos[-dias - 1]
    if not (preco_valido(antigo) and preco_valido(fechamentos[-1])):
        return None
    r = (fechamentos[-1] - antigo) / antigo
    return r if numero_finito(r) else None


def volatilidade_diaria(fechamentos: list[float], dias: int) -> float | None:
    """Population stdev of the last `dias` daily returns. None when
    too short or exactly zero (a flat series has no usable vol and
    1/vol would explode — fail closed instead)."""
    if dias <= 0 or len(fechamentos) <= dias:
        return None
    if not all(map(preco_valido, fechamentos[-dias - 1:])):
        return None   # a zero close crashed this division
    retornos = [(fechamentos[i] - fechamentos[i - 1]) / fechamentos[i - 1]
                for i in range(len(fechamentos) - dias, len(fechamentos))]
    if not all(map(numero_finito, retornos)):
        return None
    vol = statistics.pstdev(retornos)
    return vol if vol > 0 else None


def rsi(fechamentos: list[float], dias: int = 14) -> float | None:
    """Simple (Cutler) RSI over the last `dias` changes.

    Wilder's smoothing needs a long warm-up the 40-close live window
    does not have; the simple average is the honest, reproducible
    version at this window size, and is declared as such."""
    if dias <= 0 or len(fechamentos) <= dias:
        return None
    if not all(map(preco_valido, fechamentos[-dias - 1:])):
        return None
    mudancas = [fechamentos[i] - fechamentos[i - 1]
                for i in range(len(fechamentos) - dias, len(fechamentos))]
    ganhos = statistics.mean(max(m, 0.0) for m in mudancas)
    perdas = statistics.mean(max(-m, 0.0) for m in mudancas)
    if perdas == 0:
        return 100.0 if ganhos > 0 else 50.0
    return 100.0 - 100.0 / (1.0 + ganhos / perdas)


# One validator for every decision path (portfolio.preco_valido):
# the local copy waved True through as US$ 1.00 and crashed on a
# 400-digit integer (2026-12-18).
_preco_valido = preco_valido


def _fechamentos_validos(serie: SeriePrecos) -> list[float] | None:
    """The last 35 closed closes, or None if any is NaN/inf/<=0.

    Every indicator here needs at most 30 closes (plus one for a
    return), so older garbage cannot poison a signal and recent
    garbage fails the coin closed for the cycle."""
    recentes = list(serie.precos[-35:])
    if not recentes or not all(_preco_valido(p) for p in recentes):
        return None
    return recentes


# --- Decision / trade helpers (same accounting as agente.py) ----------

def _decisao(agora, moeda, acao, preco, motivo, taxas=0.0, valor=0.0):
    return {"quando": agora, "moeda": moeda, "acao": acao,
            "preco": preco, "score": 0.0, "motivo": motivo,
            "taxas_usd": taxas, "valor_usd": valor}


def _parado(agora, moeda, preco, motivo):
    return _decisao(agora, moeda, "parado", preco or 0.0, motivo)


class _Contexto:
    """One cycle of one tournament thesis: valid data, guards, trades."""

    def __init__(self, series, carteira, config, agora, ciclo, governador):
        self.carteira = carteira
        self.config = config
        self.agora = agora
        self.ciclo = ciclo
        self.pausar_compras = bool(governador and governador.get("pausar_compras"))
        self.vendidos: set[str] = set()   # sold this cycle: never re-bought
        self.decisoes: list[dict] = []
        # moeda -> (closed closes, execution price); invalid coins absent
        self.dados: dict[str, tuple[list[float], float]] = {}
        self.invalidas: list[str] = []
        _vistas: set[str] = set()
        for serie in series:
            if serie.moeda in _vistas:
                # Duplicate = ambiguous (the second copy used to
                # overwrite the first); the coin rests this cycle.
                self.dados.pop(serie.moeda, None)
                if serie.moeda not in self.invalidas:
                    self.invalidas.append(serie.moeda)
                continue
            _vistas.add(serie.moeda)
            fechamentos = _fechamentos_validos(serie)
            preco = serie.preco_execucao
            if fechamentos is None or not _preco_valido(preco):
                self.invalidas.append(serie.moeda)
                continue
            self.dados[serie.moeda] = (fechamentos, float(preco))
        self.precos = {m: p for m, (_, p) in self.dados.items()}

    # -- guards ------------------------------------------------------
    def pode_comprar(self, moeda: str) -> str | None:
        """None when a buy is allowed, else the recorded reason not to."""
        if moeda in self.vendidos:
            return "sold this cycle; no same-cycle re-entry (anti-churn)"
        if self.pausar_compras:
            return "buy paused by the risk governor"
        if self.carteira.em_cooldown(moeda, self.ciclo):
            return "cooldown after stop"
        fechamentos, preco = self.dados[moeda]
        if preco < fechamentos[-1] * (1 - QUEDA_INTRADIARIA_MAXIMA_COMPRA):
            return (f"live price more than "
                    f"{QUEDA_INTRADIARIA_MAXIMA_COMPRA:.0%} below the last "
                    f"closed close; a crash in progress is not an entry")
        if (moeda not in self.carteira.posicoes
                and len(self.carteira.posicoes) >= self.config.max_moedas):
            return "wallet already holds the maximum number of coins"
        return None

    def _caixa_minimo(self) -> float:
        return (self.carteira.valor_total(self.precos)
                * self.config.reserva_minima_stablecoin_pct)

    # -- trades ------------------------------------------------------
    def comprar(self, moeda, valor, motivo, meta=None,
                integral=True) -> bool:
        """Buys `valor` gross US$ (fee inside, as the live agent does).

        `integral` theses (fixed slices) buy the whole slice or
        nothing, exactly like agente.rodar_ciclo; rebalancing theses
        may buy what the reserve floor allows."""
        fechamentos, preco = self.dados[moeda]
        disponivel = self.carteira.caixa_usd - self._caixa_minimo()
        if integral and valor > disponivel + 0.01:
            self.decisoes.append(_parado(
                self.agora, moeda, preco,
                "buy paused to preserve the stablecoin reserve"))
            return False
        valor = min(valor, disponivel, self.carteira.caixa_usd)
        if valor < TRADE_MINIMO_USD:
            return False
        pos = self.carteira.posicoes.get(moeda)
        if pos is not None and (not numero_finito(pos.get("qtd"))
                                or not _preco_valido(pos.get("preco_medio"))):
            return False   # never overwrite a corrupt position
        custo = self.config.custo_trade(valor)
        qtd_nova = (valor - custo) / preco
        if round(qtd_nova, 6) <= 0:
            return False   # never spend cash for 0.0 coins
        self.carteira.caixa_usd -= valor
        if pos and pos["qtd"] > 0:
            qtd_total = pos["qtd"] + qtd_nova
            pos["preco_medio"] = round(
                (pos["qtd"] * pos["preco_medio"] + (valor - custo)) / qtd_total, 6)
            pos["qtd"] = round(qtd_total, 6)
        else:
            pos = {"qtd": round(qtd_nova, 6), "preco_medio": preco,
                   "ciclo_entrada": self.ciclo}
            self.carteira.posicoes[moeda] = pos
        if meta:
            pos.update(meta)
        self.decisoes.append(_decisao(
            self.agora, moeda, "compra", preco, motivo,
            taxas=custo, valor=round(valor, 2)))
        return True

    def vender(self, moeda, motivo, valor_bruto=None) -> bool:
        """Sells the whole position, or `valor_bruto` US$ of it (a
        rebalance trim). Fee on the actual amount sold, cash credited
        net — the same accounting as agente.py (gate P0.5)."""
        pos = self.carteira.posicoes.get(moeda)
        if (not pos or not numero_finito(pos.get("qtd"))
                or pos["qtd"] <= 0 or moeda not in self.dados
                or (valor_bruto is not None
                    and not numero_finito(valor_bruto))):
            return False
        preco = self.dados[moeda][1]
        total = pos["qtd"] * preco
        bruto = total if valor_bruto is None else min(valor_bruto, total)
        if bruto < TRADE_MINIMO_USD and valor_bruto is not None:
            return False
        taxa = self.config.custo_trade(bruto)
        liquido = round(bruto - taxa, 2)
        self.carteira.caixa_usd += max(liquido, 0.0)
        restante = pos["qtd"] - bruto / preco
        if valor_bruto is None or restante * preco < TRADE_MINIMO_USD:
            del self.carteira.posicoes[moeda]
            self.vendidos.add(moeda)
        else:
            pos["qtd"] = round(restante, 6)
        self.decisoes.append(_decisao(
            self.agora, moeda, "venda", preco, motivo,
            taxas=taxa, valor=liquido))
        return True

    def ajustar_para_alvo(self, moeda, alvo_usd, tolerancia, motivo) -> None:
        """Rebalance one coin toward `alvo_usd`, trading only outside
        the tolerance band — inside it, fees would eat the difference."""
        preco = self.dados[moeda][1]
        pos = self.carteira.posicoes.get(moeda)
        atual = pos["qtd"] * preco if pos and pos["qtd"] > 0 else 0.0
        diferenca = alvo_usd - atual
        if abs(diferenca) <= tolerancia:
            return
        if diferenca > 0:
            if self.pode_comprar(moeda) is None:
                self.comprar(moeda, diferenca, motivo, integral=False)
        elif alvo_usd <= 0:
            self.vender(moeda, motivo)
        else:
            self.vender(moeda, motivo, valor_bruto=-diferenca)

    def aplicar_stop(self, stop_pct: float) -> None:
        """Fixed stop from the average entry, checked every cycle at
        the live price, before any signal. Starts the cooldown."""
        for moeda in list(self.carteira.posicoes):
            pos = self.carteira.posicoes[moeda]
            if (not numero_finito(pos.get("qtd")) or pos["qtd"] <= 0
                    or not _preco_valido(pos.get("preco_medio"))
                    or moeda not in self.dados):
                continue   # a zero average price crashed this stop
            preco = self.dados[moeda][1]
            variacao = (preco - pos["preco_medio"]) / pos["preco_medio"]
            if variacao <= -stop_pct:
                if self.vender(moeda, f"stop {variacao:.1%}: price fell "
                                      f"below the -{stop_pct:.0%} thesis stop"):
                    self.carteira.cooldowns[moeda] = self.ciclo

    def fatia(self, params) -> float:
        return self.config.capital_inicial * params["fatia_por_moeda_pct"]

    def comprar_candidatos(self, candidatos, params) -> None:
        """candidatos: [(sort key, moeda, motivo, meta)] best first."""
        for _, moeda, motivo, meta in sorted(candidatos, key=lambda c: c[0]):
            bloqueio = self.pode_comprar(moeda)
            if bloqueio:
                self.decisoes.append(_parado(
                    self.agora, moeda, self.dados[moeda][1], bloqueio))
                continue
            self.comprar(moeda, self.fatia(params), motivo, meta=meta)


def _semanal(ciclo: int) -> bool:
    """Weekly cycle: 1, 169, 337... (the DCA ruler's cadence, so a
    sleeve rebalances on its birth cycle and every 168 cycles after;
    in the daily backtest the cycle advances 24/day, so this is the
    same weekday)."""
    return (ciclo - 1) % CICLOS_POR_SEMANA == 0


# --- The nine theses ----------------------------------------------------

def _donchian(ctx: _Contexto, p: dict) -> None:
    candidatos = []
    for moeda, (f, preco) in ctx.dados.items():
        if len(f) <= p["canal_entrada_dias"]:
            continue
        teto = max(f[-p["canal_entrada_dias"] - 1:-1])
        piso = min(f[-p["canal_saida_dias"] - 1:-1])
        if moeda in ctx.carteira.posicoes:
            if f[-1] < piso:
                ctx.vender(moeda, f"Donchian exit: close {f[-1]} below the "
                                  f"{p['canal_saida_dias']}-day closing low {piso}")
        elif f[-1] > teto:
            candidatos.append((-(retorno(f, 14) or 0.0), moeda,
                               f"Donchian breakout: close {f[-1]} above the "
                               f"{p['canal_entrada_dias']}-day closing high {teto}",
                               None))
    ctx.comprar_candidatos(candidatos, p)


def _medias(ctx: _Contexto, p: dict) -> None:
    candidatos = []
    for moeda, (f, preco) in ctx.dados.items():
        curta, longa = media(f, p["media_curta_dias"]), media(f, p["media_longa_dias"])
        if curta is None or longa is None:
            continue
        if moeda in ctx.carteira.posicoes:
            if curta < longa * (1 - p["histerese_pct"]):
                ctx.vender(moeda, f"crossover exit: SMA{p['media_curta_dias']} "
                                  f"{curta:.4g} below SMA{p['media_longa_dias']} "
                                  f"{longa:.4g} beyond the dead band")
        elif curta > longa * (1 + p["histerese_pct"]) and f[-1] > longa:
            candidatos.append((-(retorno(f, 14) or 0.0), moeda,
                               f"crossover entry: SMA{p['media_curta_dias']} "
                               f"{curta:.4g} above SMA{p['media_longa_dias']} "
                               f"{longa:.4g}, close above the long average",
                               None))
    ctx.comprar_candidatos(candidatos, p)


def _rsi(ctx: _Contexto, p: dict) -> None:
    candidatos = []
    for moeda, (f, preco) in ctx.dados.items():
        valor_rsi, m21 = rsi(f, p["rsi_dias"]), media(f, 21)
        if valor_rsi is None or m21 is None:
            continue
        pos = ctx.carteira.posicoes.get(moeda)
        if pos:
            # Corrupt entry meta rests the TIME stop only (2026-12-18
            # seams, the guard the ladder and trailing already had):
            # text crashed the cycle, True was cycle 1 and a negative
            # start sold at once. The price-based RSI exit still runs.
            _entrada = pos.get("ciclo_entrada", ctx.ciclo)
            idade = (ctx.ciclo - _entrada
                     if not isinstance(_entrada, bool)
                     and isinstance(_entrada, int) and _entrada >= 0
                     else None)
            if valor_rsi >= p["rsi_venda_minimo"]:
                ctx.vender(moeda, f"RSI exit: RSI {valor_rsi:.1f} back at/above "
                                  f"{p['rsi_venda_minimo']:.0f}")
            elif idade is not None and idade >= p["stop_tempo_ciclos"]:
                ctx.vender(moeda, f"time stop: {idade} cycles without the "
                                  f"bounce the thesis predicted")
        elif (valor_rsi <= p["rsi_compra_maximo"]
              and f[-1] >= m21 * (1 - p["distancia_maxima_media21_pct"])):
            candidatos.append((valor_rsi, moeda,
                               f"RSI entry: RSI {valor_rsi:.1f} at/below "
                               f"{p['rsi_compra_maximo']:.0f}, close not in "
                               f"free fall vs the 21-day average",
                               None))
    ctx.comprar_candidatos(candidatos, p)


def _top5(ctx: _Contexto, p: dict) -> None:
    if not _semanal(ctx.ciclo):
        ctx.decisoes.append(_parado(ctx.agora, "", 0.0,
                                    "weekly thesis: waiting for the rebalance cycle"))
        return
    ranking = []
    for moeda, (f, _) in ctx.dados.items():
        r = retorno(f, p["retorno_dias"])
        if r is not None and r > 0:
            ranking.append((-r, moeda))
    escolhidas = [m for _, m in sorted(ranking)[:p["top_k"]]]
    for moeda in list(ctx.carteira.posicoes):
        if moeda not in escolhidas and moeda in ctx.dados:
            ctx.vender(moeda, f"left the top {p['top_k']} of "
                              f"{p['retorno_dias']}-day momentum (or turned negative)")
    for moeda in escolhidas:
        ctx.ajustar_para_alvo(
            moeda, ctx.fatia(p), p["tolerancia_rebalanceio_usd"],
            f"top {p['top_k']} {p['retorno_dias']}-day momentum, positive return")


def _volatilidade_alvo(ctx: _Contexto, p: dict) -> None:
    moeda = p["moeda"]
    if moeda not in ctx.dados:
        ctx.decisoes.append(_parado(ctx.agora, moeda, 0.0,
                                    "no valid price this cycle; holding"))
        return
    if not _semanal(ctx.ciclo):
        ctx.decisoes.append(_parado(ctx.agora, moeda, ctx.dados[moeda][1],
                                    "weekly thesis: waiting for the rebalance cycle"))
        return
    f, _ = ctx.dados[moeda]
    vol = volatilidade_diaria(f, p["volatilidade_dias"])
    if vol is None:
        ctx.decisoes.append(_parado(ctx.agora, moeda, ctx.dados[moeda][1],
                                    "volatility unmeasurable; holding"))
        return
    exposicao = min(p["exposicao_maxima_pct"],
                    p["volatilidade_alvo_diaria"] / vol)
    alvo = ctx.carteira.valor_total(ctx.precos) * exposicao
    ctx.ajustar_para_alvo(
        moeda, alvo, p["tolerancia_rebalanceio_usd"],
        f"volatility target: {p['volatilidade_dias']}-day daily vol "
        f"{vol:.2%}, target {p['volatilidade_alvo_diaria']:.2%}, "
        f"exposure {exposicao:.0%} of the wallet")


def _pesos_com_teto(brutos: dict[str, float], teto: float) -> dict[str, float]:
    """Normalises weights with no weight above `teto` (water-filling:
    capped coins keep the cap, the rest re-split). The sum is 1 only
    when the caps allow it: with fewer coins than 1/teto the sum is
    deliberately below 1 -- the per-coin cap wins over being fully
    invested (3 coins at a 13.3% cap invest 40% of the target)."""
    if not numero_finito(teto) or teto <= 0:
        return {}
    pesos, restantes, livre = {}, {m: w for m, w in brutos.items()
                                    if numero_finito(w) and w > 0}, 1.0
    while restantes:
        soma = sum(restantes.values())
        estouraram = [m for m, w in restantes.items()
                      if livre * w / soma > teto]
        if not estouraram:
            pesos.update({m: livre * w / soma for m, w in restantes.items()})
            break
        for m in estouraram:
            pesos[m] = teto
            livre -= teto
            del restantes[m]
        if livre <= 0:
            break
    return pesos


def _paridade(ctx: _Contexto, p: dict) -> None:
    # Crash brake, every cycle: a coin 30% below its close of 7 days
    # ago leaves the portfolio now, not at the weekly rebalance.
    for moeda in list(ctx.carteira.posicoes):
        if moeda not in ctx.dados:
            continue
        f, preco = ctx.dados[moeda]
        if len(f) > 7 and preco <= f[-8] * (1 - p["queda_7d_exclusao_pct"]):
            if ctx.vender(moeda, "crash brake: 30% or more below the close "
                                 "of 7 days ago"):
                ctx.carteira.cooldowns[moeda] = ctx.ciclo
    if not _semanal(ctx.ciclo):
        ctx.decisoes.append(_parado(ctx.agora, "", 0.0,
                                    "weekly thesis: waiting for the rebalance cycle"))
        return
    brutos = {}
    for moeda, (f, _) in ctx.dados.items():
        vol, r7 = volatilidade_diaria(f, p["volatilidade_dias"]), retorno(f, 7)
        if vol is None or (r7 is not None and r7 <= -p["queda_7d_exclusao_pct"]):
            continue
        brutos[moeda] = 1.0 / vol
    if not brutos:
        return
    total = ctx.carteira.valor_total(ctx.precos)
    investido = total * p["investido_pct"]
    teto = p["teto_por_moeda_pct"] / p["investido_pct"]  # cap as share of invested
    pesos = _pesos_com_teto(brutos, teto)
    for moeda in list(ctx.carteira.posicoes):
        if moeda not in pesos and moeda in ctx.dados:
            ctx.vender(moeda, "excluded from risk parity this week "
                              "(crash or unmeasurable volatility)")
    for moeda, peso in sorted(pesos.items()):
        ctx.ajustar_para_alvo(
            moeda, investido * peso, p["tolerancia_rebalanceio_usd"],
            f"risk parity: inverse-volatility weight {peso:.1%} of the "
            f"invested {p['investido_pct']:.0%}")


def _caixa(ctx: _Contexto, p: dict) -> None:
    regime = p["moeda_regime"]
    if regime not in ctx.dados:
        ctx.decisoes.append(_parado(ctx.agora, regime, 0.0,
                                    "regime coin has no valid price; holding"))
        return
    f, preco = ctx.dados[regime]
    m, r = media(f, p["media_dias"]), retorno(f, p["retorno_dias"])
    if m is None or r is None:
        return
    emergencia = preco < f[-1] * (1 - p["queda_intradiaria_emergencia_pct"])
    ligado = f[-1] > m * (1 + p["histerese_pct"]) and r > 0
    desligado = (f[-1] < m * (1 - p["histerese_pct"])
                 or r < -p["queda_14d_saida_pct"])
    if emergencia or desligado:
        motivo = ("emergency risk-off: regime coin more than "
                  f"{p['queda_intradiaria_emergencia_pct']:.0%} below its last close"
                  if emergencia else
                  f"risk-off: regime close {f[-1]} vs {p['media_dias']}-day "
                  f"average {m:.4g}, {p['retorno_dias']}-day return {r:.1%}")
        for moeda in list(ctx.carteira.posicoes):
            ctx.vender(moeda, motivo)
        if not ctx.carteira.posicoes:
            ctx.decisoes.append(_parado(ctx.agora, regime, preco,
                                        motivo + "; in cash"))
    elif ligado:
        candidatos = [(moeda, moeda,
                       f"risk-on: regime close {f[-1]} above its "
                       f"{p['media_dias']}-day average {m:.4g} with positive "
                       f"{p['retorno_dias']}-day return; equal basket slice",
                       None)
                      for moeda in ctx.dados
                      if moeda not in ctx.carteira.posicoes]
        ctx.comprar_candidatos(candidatos, p)
    else:
        # Inside the hysteresis band the current state IS the decision:
        # invested stays invested, cash stays cash. No flip, no fees.
        ctx.decisoes.append(_parado(
            ctx.agora, regime, preco,
            "regime inside the hysteresis band; keeping the current state"))


def _dca_queda(ctx: _Contexto, p: dict) -> None:
    tranche = ctx.config.capital_inicial * p["tranche_pct"]
    for moeda in p["moedas"]:
        if moeda not in ctx.dados:
            continue
        f, preco = ctx.dados[moeda]
        pos = ctx.carteira.posicoes.get(moeda)
        if pos and preco >= pos["preco_medio"] * (1 + p["take_profit_pct"]):
            ctx.vender(moeda, f"dip ladder exit: +{p['take_profit_pct']:.0%} "
                              f"on the average entry")
            continue
        if len(f) < p["topo_dias"]:
            continue
        topo = max(f[-p["topo_dias"]:])
        if pos is None:
            if f[-1] <= topo * (1 - p["queda_minima_do_topo_pct"]):
                if ctx.pode_comprar(moeda) is None:
                    ctx.comprar(moeda, tranche,
                                f"dip tranche 1/{p['tranches_maximas']}: close "
                                f"{f[-1]} at least {p['queda_minima_do_topo_pct']:.0%} "
                                f"below the {p['topo_dias']}-day closing high {topo}",
                                meta={"tranches": 1,
                                      "preco_ultima_tranche": preco})
        else:
            _feitas = pos.get("tranches", 1)
            _ultima = pos.get("preco_ultima_tranche", pos.get("preco_medio"))
            if (isinstance(_feitas, bool) or not isinstance(_feitas, int)
                    or _feitas < 0 or not _preco_valido(_ultima)):
                continue   # corrupt ladder state rests, never guesses
            feitas, ultima = _feitas, float(_ultima)
            if (feitas < p["tranches_maximas"]
                    and preco <= ultima * (1 - p["degrau_pct"])
                    and ctx.pode_comprar(moeda) is None):
                ctx.comprar(moeda, tranche,
                            f"dip tranche {feitas + 1}/{p['tranches_maximas']}: "
                            f"another {p['degrau_pct']:.0%} below the previous "
                            f"tranche, same fixed size (never doubled)",
                            meta={"tranches": feitas + 1,
                                  "preco_ultima_tranche": preco})


def _trailing(ctx: _Contexto, p: dict) -> None:
    candidatos = []
    for moeda, (f, preco) in ctx.dados.items():
        m = media(f, p["media_dias"])
        if m is None:
            continue
        pos = ctx.carteira.posicoes.get(moeda)
        if pos:
            # Peak of CLOSED closes since entry, persisted inside the
            # position; the live price can trigger the stop but can
            # never raise the peak intra-day.
            _pico_bruto = pos.get("maior_fechamento", pos.get("preco_medio"))
            if not _preco_valido(_pico_bruto):
                # A NaN peak disabled the trailing stop forever and
                # an infinite one sold at once (2026-12-18); fall
                # back to the average entry, or rest the coin.
                _pico_bruto = pos.get("preco_medio")
                if not _preco_valido(_pico_bruto):
                    continue
            pico = max(float(_pico_bruto), f[-1])
            pos["maior_fechamento"] = pico
            if preco <= pico * (1 - p["trailing_pct"]):
                if ctx.vender(moeda, f"trailing stop: {p['trailing_pct']:.0%} "
                                     f"below the highest close since entry ({pico})"):
                    ctx.carteira.cooldowns[moeda] = ctx.ciclo
            elif f[-1] < m * (1 - p["margem_saida_media_pct"]):
                ctx.vender(moeda, f"trend broken: close {f[-1]} below the "
                                  f"{p['media_dias']}-day average {m:.4g}")
        elif (f[-1] > m * (1 + p["margem_entrada_pct"])
              and (retorno(f, 7) or 0.0) > 0):
            candidatos.append((-(retorno(f, 14) or 0.0), moeda,
                               f"trend entry: close {f[-1]} more than "
                               f"{p['margem_entrada_pct']:.0%} above the "
                               f"{p['media_dias']}-day average, 7-day return positive",
                               {"maior_fechamento": f[-1]}))
    ctx.comprar_candidatos(candidatos, p)


def _dual_momentum_risco(ctx: _Contexto, p: dict) -> None:
    """Dual momentum: broad BTC trend gate + asset trend + risk-adjusted ranking.

    Signals use closed daily closes only. The live execution price is
    never part of the ranking or regime test. A broken asset trend exits
    on any cycle; a broken BTC regime liquidates the whole available
    basket; new entries and target changes happen weekly.
    """
    moeda_regime = p["moeda_regime"]
    regime = ctx.dados.get(moeda_regime)
    if regime is None:
        # No benchmark regime, no new risk. Manage existing positions
        # only when their own closed trend has objectively failed.
        for moeda in list(ctx.carteira.posicoes):
            dados = ctx.dados.get(moeda)
            if dados is None:
                continue
            f, _ = dados
            m = media(f, p["media_ativo_dias"])
            r = retorno(f, p["retorno_dias"])
            if m is not None and r is not None and (f[-1] <= m or r <= 0):
                ctx.vender(moeda, "asset trend failed while BTC regime is unmeasurable")
        ctx.decisoes.append(_parado(
            ctx.agora, moeda_regime, 0.0,
            "BTC regime unavailable; no new dual-momentum entries"))
        return

    f_btc, _ = regime
    media_btc = media(f_btc, p["media_regime_dias"])
    retorno_btc = retorno(f_btc, p["retorno_dias"])
    risco_on = (media_btc is not None and retorno_btc is not None
                and f_btc[-1] > media_btc and retorno_btc > 0)
    if not risco_on:
        for moeda in list(ctx.carteira.posicoes):
            if moeda in ctx.dados:
                ctx.vender(
                    moeda,
                    f"broad risk-off: {moeda_regime} close is not above "
                    f"its {p['media_regime_dias']}-day average with positive "
                    f"{p['retorno_dias']}-day return")
        ctx.decisoes.append(_parado(
            ctx.agora, moeda_regime, ctx.dados[moeda_regime][1],
            "broad BTC regime is risk-off; all available long positions exited"))
        return

    ranking = []
    for moeda, (f, _) in ctx.dados.items():
        if moeda == moeda_regime:
            continue
        m = media(f, p["media_ativo_dias"])
        r = retorno(f, p["retorno_dias"])
        vol = volatilidade_diaria(f, p["volatilidade_dias"])
        if m is None or r is None or vol is None:
            continue
        if f[-1] <= m or r <= 0:
            continue
        # Dimensionless 30-day return per unit of 20-day daily volatility.
        # No parameter fitting or look-ahead: the windows were frozen above.
        score = r / vol
        if numero_finito(score):
            ranking.append((-score, moeda, score))

    escolhidas = [m for _, m, _ in sorted(ranking)[:p["top_k"]]]
    elegiveis = set(escolhidas)
    # Asset-level trend failure exits immediately, not only on rebalance day.
    for moeda in list(ctx.carteira.posicoes):
        if moeda in ctx.dados:
            f, _ = ctx.dados[moeda]
            m = media(f, p["media_ativo_dias"])
            r = retorno(f, p["retorno_dias"])
            if m is not None and r is not None and (f[-1] <= m or r <= 0):
                ctx.vender(
                    moeda, f"asset risk-off: close below {p['media_ativo_dias']}-day "
                    f"average or non-positive {p['retorno_dias']}-day return")

    if not _semanal(ctx.ciclo):
        ctx.decisoes.append(_parado(
            ctx.agora, "", 0.0,
            "dual momentum: daily exits active; weekly rebalance not due"))
        return

    for moeda in list(ctx.carteira.posicoes):
        if moeda in ctx.dados and moeda not in elegiveis:
            ctx.vender(moeda, f"left the top {p['top_k']} risk-adjusted "
                              f"{p['retorno_dias']}-day momentum ranking")
    for _, moeda, score in sorted(ranking)[:p["top_k"]]:
        ctx.ajustar_para_alvo(
            moeda, ctx.fatia(p), p["tolerancia_rebalanceio_usd"],
            f"dual momentum: positive {p['retorno_dias']}-day return, "
            f"close above SMA{p['media_ativo_dias']}, risk-adjusted "
            f"momentum {score:.3f}, broad BTC regime risk-on")



_MOTORES = {
    "rompimento_donchian": _donchian,
    "cruzamento_medias": _medias,
    "rsi_reversao": _rsi,
    "momentum_top5": _top5,
    "volatilidade_alvo": _volatilidade_alvo,
    "paridade_risco": _paridade,
    "caixa_inteligente": _caixa,
    "dca_queda": _dca_queda,
    "tendencia_trailing": _trailing,
    "dual_momentum_risco": _dual_momentum_risco,
}


def rodar_ciclo_torneio(series: list[SeriePrecos], carteira: Carteira,
                        config: Config, agora: str, variante: str,
                        ciclo: int = 0,
                        governador: dict | None = None) -> list[dict]:
    """One cycle of one tournament thesis. Same decision rows, same
    accounting and same guards as ``agente.rodar_ciclo``; only the
    hypothesis differs. Long only: no short can open here, whatever
    the data says."""
    params = VARIANTES_TORNEIO[variante]
    ctx = _Contexto(series, carteira, config, agora, ciclo, governador)
    if ciclo == 1:
        ctx.decisoes.append(_parado(
            agora, "", 0.0,
            f"sleeve born: {params['versao']}, fictional "
            f"US$ {config.capital_inicial:,.2f} in stablecoin, long only, "
            f"parameters and pre-registered criteria in THESES.md; "
            f"this timestamp is its birth date"))
    for moeda in ctx.invalidas:
        ctx.decisoes.append(_parado(
            agora, moeda, 0.0,
            "invalid or missing price data this cycle; skipped, "
            "any position kept (fail closed)"))
    if params.get("stop_loss_pct"):
        ctx.aplicar_stop(params["stop_loss_pct"])
    _MOTORES[variante](ctx, params)
    if not ctx.decisoes:
        ctx.decisoes.append(_parado(agora, "", 0.0,
                                    "no signal this cycle"))
    return ctx.decisoes
