"""Faithful simulated execution, in SHADOW mode only (2026-12-17).

The live simulator executes instantly and in full at the last price,
charging taker fee + a fixed 0.05% slippage provision (config.py).
That is the largest fidelity gap versus any real venue: there is no
spread, no size/volatility impact, no rejection, no partial fill, no
latency and no unknown state after a timeout.

This module models those, deterministically and pessimistically, so
an intent can be priced two ways — the live "ideal" way and the
"faithful" way — and the difference measured (`comparar_sombra`).

GOLDEN RULE / why shadow: the P1 live sample and the pre-registered
thesis criteria were registered under the ideal execution. Switching
the live engine now would change decisions and scores inside the
sample and make before/after incomparable. So faithful execution
enters as a comparative shadow (`ATIVO_NO_VIVO = False`, nothing in
the live cycle imports this module) and is ready to become the
default only in a NEW sample, by a dated decision. The shadow number
answers "how much would fidelity have cost?" without contaminating
the measurement already running.

No double counting: the live all-in rate (`Config.taxa_pct`) already
contains a fixed slippage provision. The faithful side therefore
charges the TAKER fee only (`taxa_spot_pct` / `taxa_futures_pct`) and
models spread + impact explicitly in the price. Adding modelled
slippage on top of the all-in rate would charge slippage twice.

Maker fees: config.py has none (the live engine is taker-only), and
none is invented here. A limit/maker intent is accepted only when the
caller supplies an explicit `taxa_maker_pct`; otherwise it is refused
with that reason. Queue position is NOT modelled — with hourly/daily
data a simulated maker fill would be fiction inside the fiction, so a
limit order here only fills if the faithful price crosses it, and the
result is labelled with that limit.

Assumptions are parameters, not facts (`ParametrosExecucao`): the
impact coefficient, the adverse latency drift and the depth cap are
declared, stress-testable choices, not measurements of any venue.
Fictitious money only; no key, no network, no real order, no provider
name or endpoint.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from simulador.config import DEFAULT_CONFIG, Config
# The intent contract lives in intencao.py (ruler R02, 2026-12-17):
# one strategy-facing contract for paper and for the guard/adapter
# projection, in a neutral module so the live cycle can carry it in
# shadow without importing this faithful-execution model, which
# stays off inside the running sample. Re-exported here unchanged.
from simulador.intencao import VALIDADE_PADRAO_S, IntencaoOrdem  # noqa: F401

# The live cycle must not import this module while this is False.
# Flipping it is a dated decision for a new sample, never a patch
# inside the running P1 sample (see EXECUCAO_FIEL.md).
ATIVO_NO_VIVO = False

PREENCHIDA = "preenchida"
PARCIAL = "parcial"
REJEITADA = "rejeitada"
NAO_EXECUTADA = "nao_executada"      # limit not crossed; not an error
DESCONHECIDO = "desconhecido"        # timeout: never assume it failed


@dataclass(frozen=True)
class ParametrosExecucao:
    """Declared assumptions. Stress them (2x, 5x) instead of trusting."""
    # Impact = coeficiente * volatilidade_diaria * sqrt(notional /
    # volume_24h). Square-root impact is the standard shape; 0.5 is a
    # round, declared coefficient, not a calibrated one.
    coeficiente_impacto: float = 0.5
    impacto_maximo_pct: float = 0.05     # cap: beyond this the model lies
    # Latency drift is charged ADVERSELY (pessimistic shadow): the
    # price moves against the intent by volatilidade * sqrt(latencia /
    # dia) * este fator, unless the caller supplies the actual later
    # price. 1.0 = one sigma of the latency window, always adverse.
    fator_deriva_adversa: float = 1.0
    # An intent older than this is stale and refused, not executed at
    # a price its signal never saw. Hourly cycle: 10 minutes.
    validade_sinal_s: float = VALIDADE_PADRAO_S
    # Fat-finger / price-band filter: a reference or limit price this
    # far from the mid is rejected before anything else.
    desvio_maximo_pct: float = 0.10
    # A spread this wide is not a market, it is an absence of one.
    spread_maximo_pct: float = 0.10


@dataclass(frozen=True)
class FiltrosSimbolo:
    """Venue-style symbol filters, supplied by the caller.

    Defaults are permissive except the minimum notional, which real
    venues enforce and the live engine ignores (a US$ 3 residual sale
    "fills" live; it would be rejected anywhere real).
    """
    tick_size: float = 0.0          # 0 = no price grid
    step_size: float = 0.0          # 0 = no quantity grid
    quantidade_minima: float = 0.0
    notional_minimo_usd: float = 10.0


@dataclass(frozen=True)
class CondicoesMercado:
    preco_medio: float                       # mid, USD
    spread_pct: float = 0.0004               # full bid-ask spread / mid
    volatilidade_diaria_pct: float = 0.03
    volume_24h_usd: float = 100_000_000.0
    # USD actually available near the touch this cycle; None = deep
    # enough for the intent. This is what makes fills partial.
    profundidade_usd: float | None = None
    latencia_s: float = 2.0
    preco_apos_latencia: float | None = None  # measured later mid, if known
    mercado_aberto: bool = True              # downtime/halt when False


@dataclass
class ResultadoExecucao:
    id_cliente: str
    moeda: str
    lado: str
    status: str
    motivo: str = ""
    preco_ideal: float = 0.0         # reference price (live engine)
    preco_executado: float = 0.0     # faithful price, 0 if no fill
    valor_solicitado_usd: float = 0.0
    valor_executado_usd: float = 0.0  # at executed price
    quantidade: float = 0.0
    taxa_usd: float = 0.0             # taker (or supplied maker) only
    custo_spread_usd: float = 0.0
    custo_impacto_usd: float = 0.0
    custo_latencia_usd: float = 0.0
    # Signed extra cost versus executing the FILLED quantity at the
    # reference price with the live all-in fee. Positive = fidelity
    # costs more than the live provision; negative = provision was
    # generous (common for small orders in liquid coins — an honest
    # possible answer, not a bug).
    delta_vs_ideal_usd: float = 0.0
    detalhes: dict = field(default_factory=dict)

    @property
    def fracao_preenchida(self) -> float:
        if not self.valor_solicitado_usd:
            return 0.0
        # The intent is a USD notional, so the fraction is notional
        # filled / notional asked. A worse price is a COST, not a
        # partial fill.
        return self.valor_executado_usd / self.valor_solicitado_usd


def _finito_positivo(x) -> bool:
    # bool is an int in Python: preco=True was a US$ 1 price that
    # filled (2026-12-18 hunt). A 400-digit int overflows isfinite.
    try:
        return not isinstance(x, bool) and isinstance(x, (int, float)) \
            and math.isfinite(x) and x > 0
    except OverflowError:
        return False


def _finito_nao_negativo(x) -> bool:
    try:
        return not isinstance(x, bool) and isinstance(x, (int, float)) \
            and math.isfinite(x) and x >= 0
    except OverflowError:
        return False


def _arredondar_quantidade(qtd: float, step: float) -> float:
    """Down to the quantity grid: rounding up would spend more than
    the intent authorised."""
    if step <= 0:
        return qtd
    return math.floor(qtd / step + 1e-9) * step


def _arredondar_preco(preco: float, tick: float, lado: str) -> float:
    """To the price grid, adversely: a buy pays the tick above, a sell
    receives the tick below. Rounding in our favour would invent money."""
    if tick <= 0:
        return preco
    n = preco / tick
    return (math.ceil(n - 1e-9) if lado == "comprar"
            else math.floor(n + 1e-9)) * tick


def executar(intencao: IntencaoOrdem, mercado: CondicoesMercado,
             filtros: FiltrosSimbolo = FiltrosSimbolo(),
             parametros: ParametrosExecucao = ParametrosExecucao(),
             config: Config = DEFAULT_CONFIG) -> ResultadoExecucao:
    """Price one intent faithfully. Pure and deterministic: the same
    inputs always give the same fill (no RNG), so a shadow series can
    be re-run exactly."""
    r = ResultadoExecucao(
        id_cliente=intencao.id_cliente, moeda=intencao.moeda,
        lado=intencao.lado, status=REJEITADA,
        preco_ideal=intencao.preco_referencia,
        valor_solicitado_usd=intencao.valor_usd)

    def rejeitar(motivo: str) -> ResultadoExecucao:
        r.motivo = motivo
        return r

    # --- refusals, in the order a venue/risk layer would make them ---
    if not mercado.mercado_aberto:
        return rejeitar("mercado indisponivel (downtime/halt): nada executado")
    for nome, valor in (("preco_medio", mercado.preco_medio),
                        ("preco_referencia", intencao.preco_referencia),
                        ("valor_usd", intencao.valor_usd),
                        ("volume_24h_usd", mercado.volume_24h_usd)):
        if not _finito_positivo(valor):
            return rejeitar(f"{nome} invalido ({valor!r}): NaN/zero/negativo "
                            "nunca vira ordem")
    if not (_finito_nao_negativo(mercado.spread_pct)
            and _finito_nao_negativo(mercado.volatilidade_diaria_pct)
            and _finito_nao_negativo(mercado.latencia_s)
            and _finito_nao_negativo(intencao.idade_sinal_s)):
        # NaN age compared False against the validity window, so a
        # signal of unknown age filled; negative latency was silently
        # clamped to a free instant fill (2026-12-18 hunt).
        return rejeitar("spread/volatilidade/latencia/idade do sinal "
                        "invalidos: NaN/negativo/bool nunca vira ordem")
    # The declared assumptions and symbol filters are inputs too, and
    # every comparison with NaN is False: a NaN price band let a
    # reference 100x from the mid fill, a NaN spread cap let a 90%
    # spread fill, a negative impact coefficient or latency drift
    # PAID the intent (buy at 70 / 50 against a 100 mid), an infinite
    # quantity step filled with a NaN quantity and NaN fee, a NaN
    # tick/step crashed instead of refusing, and a NaN minimum
    # notional let US$ 1 of dust fill (all measured 2026-12-18).
    # Valid parameters, stressed ones included, are finite and
    # non-negative, so no valid execution changes.
    for nome, valor in (
            ("coeficiente_impacto", parametros.coeficiente_impacto),
            ("impacto_maximo_pct", parametros.impacto_maximo_pct),
            ("fator_deriva_adversa", parametros.fator_deriva_adversa),
            ("validade_sinal_s", parametros.validade_sinal_s),
            ("desvio_maximo_pct", parametros.desvio_maximo_pct),
            ("spread_maximo_pct", parametros.spread_maximo_pct),
            ("tick_size", filtros.tick_size),
            ("step_size", filtros.step_size),
            ("quantidade_minima", filtros.quantidade_minima),
            ("notional_minimo_usd", filtros.notional_minimo_usd)):
        if not _finito_nao_negativo(valor):
            return rejeitar(f"{nome} invalido ({valor!r}): parametro/"
                            "filtro nao finito ou negativo nao precifica "
                            "ordem nenhuma")
    if mercado.spread_pct > parametros.spread_maximo_pct:
        return rejeitar(
            f"spread de {mercado.spread_pct:.1%} acima do maximo de "
            f"{parametros.spread_maximo_pct:.0%}: nao ha mercado, ha ausencia dele")
    if intencao.idade_sinal_s > parametros.validade_sinal_s:
        return rejeitar(
            f"sinal vencido: {intencao.idade_sinal_s:.0f}s > validade de "
            f"{parametros.validade_sinal_s:.0f}s (decaimento de sinal)")
    desvio = abs(intencao.preco_referencia / mercado.preco_medio - 1.0)
    if desvio > parametros.desvio_maximo_pct:
        return rejeitar(
            f"preco de referencia {desvio:.2%} fora do mid (banda de "
            f"{parametros.desvio_maximo_pct:.0%}): filtro de preco/fat-finger")
    if intencao.preco_limite is not None:
        if not _finito_positivo(intencao.preco_limite):
            return rejeitar("preco_limite invalido")
        if intencao.taxa_maker_pct is None:
            return rejeitar(
                "ordem limite sem taxa_maker_pct: config.py nao tem taxa "
                "maker e nenhuma e inventada aqui")
        if not (_finito_nao_negativo(intencao.taxa_maker_pct)
                and intencao.taxa_maker_pct < 1.0):
            # Measured 2026-12-18: -50% "fee" credited US$ 200 on a
            # US$ 400 fill, NaN filled with a NaN fee, 500% charged
            # five times the order. A maker REBATE is a real venue
            # shape, but none is registered here; it needs a dated
            # decision, not a negative number slipping through.
            return rejeitar("taxa_maker_pct invalida: finita, >= 0 e "
                            "< 100% do nocional, ou nao ha fill")
        desvio_limite = abs(intencao.preco_limite / mercado.preco_medio - 1.0)
        if desvio_limite > parametros.desvio_maximo_pct:
            return rejeitar(f"preco limite {desvio_limite:.2%} fora do mid "
                            "(banda de preco)")
    if intencao.valor_usd < filtros.notional_minimo_usd:
        return rejeitar(
            f"notional US$ {intencao.valor_usd:.2f} abaixo do minimo de "
            f"US$ {filtros.notional_minimo_usd:.2f}")

    sinal = 1.0 if intencao.lado == "comprar" else -1.0

    # --- latency: the mid when the order actually arrives ---
    if mercado.preco_apos_latencia is not None:
        if not _finito_positivo(mercado.preco_apos_latencia):
            return rejeitar("preco_apos_latencia invalido")
        mid = mercado.preco_apos_latencia
        origem_latencia = "preco medido apos a latencia"
    else:
        deriva = (mercado.volatilidade_diaria_pct
                  * math.sqrt(max(0.0, mercado.latencia_s) / 86_400.0)
                  * parametros.fator_deriva_adversa)
        mid = mercado.preco_medio * (1.0 + sinal * deriva)
        origem_latencia = "deriva adversa modelada (sombra pessimista)"

    # --- size actually available (partial fills) ---
    valor = intencao.valor_usd
    parcial = False
    if mercado.profundidade_usd is not None:
        if not _finito_nao_negativo(mercado.profundidade_usd):
            return rejeitar("profundidade_usd invalida")
        if mercado.profundidade_usd < valor:
            valor = mercado.profundidade_usd
            parcial = True
    if valor < filtros.notional_minimo_usd:
        return rejeitar(
            f"profundidade disponivel US$ {valor:.2f} abaixo do notional "
            "minimo: sem fill parcial viavel")

    # --- faithful price: mid -> spread -> impact -> tick grid ---
    impacto_pct = min(
        parametros.impacto_maximo_pct,
        parametros.coeficiente_impacto * mercado.volatilidade_diaria_pct
        * math.sqrt(valor / mercado.volume_24h_usd))
    preco_spread = mid * (1.0 + sinal * mercado.spread_pct / 2.0)
    preco = _arredondar_preco(preco_spread * (1.0 + sinal * impacto_pct),
                              filtros.tick_size, intencao.lado)
    if not _finito_positivo(preco):
        return rejeitar("preco fiel nao positivo apos os filtros")

    if intencao.preco_limite is not None:
        cruzou = (preco <= intencao.preco_limite if intencao.lado == "comprar"
                  else preco >= intencao.preco_limite)
        if not cruzou:
            r.status = NAO_EXECUTADA
            r.motivo = ("limite nao cruzado pelo preco fiel; posicao na "
                        "fila nao e modelada (limite declarado do modelo)")
            r.detalhes = {"preco_fiel": preco}
            return r
        # A crossed limit fills at the faithful price (the limit is a
        # worst acceptable price, not the price paid).

    quantidade = _arredondar_quantidade(valor / preco, filtros.step_size)
    if not _finito_positivo(quantidade) \
            or quantidade < filtros.quantidade_minima:
        return rejeitar(
            f"quantidade {quantidade:g} abaixo da minima/grid do simbolo")
    if quantidade * preco < filtros.notional_minimo_usd:
        return rejeitar("notional apos o grid de quantidade abaixo do minimo")
    if quantidade * preco < valor * 0.999:
        parcial = True          # the quantity grid ate part of the order

    executado = quantidade * preco
    if intencao.preco_limite is not None:
        taxa_pct = intencao.taxa_maker_pct
    else:   # taker ONLY: slippage is modelled in the price above
        taxa_pct = (config.taxa_spot_pct if intencao.tipo == "long"
                    else config.taxa_futures_pct)
    taxa = round(executado * taxa_pct + config.gas_usd, 2)

    r.status = PARCIAL if parcial else PREENCHIDA
    r.preco_executado = preco
    r.quantidade = quantidade
    r.valor_executado_usd = round(executado, 2)
    r.taxa_usd = taxa
    r.custo_latencia_usd = round(sinal * quantidade
                                 * (mid - mercado.preco_medio), 4)
    r.custo_spread_usd = round(sinal * quantidade * (preco_spread - mid), 4)
    r.custo_impacto_usd = round(abs(quantidade * preco_spread * impacto_pct), 4)
    # Live engine on the same filled quantity: reference price + the
    # all-in fee (taker + fixed slippage provision).
    ideal = quantidade * intencao.preco_referencia
    taxa_ideal = config.custo_trade(ideal, intencao.tipo)
    r.delta_vs_ideal_usd = round(
        sinal * (executado - ideal) + taxa - taxa_ideal, 4)
    r.motivo = ("fill parcial: profundidade/grid limitou o tamanho"
                if parcial else "fill total ao preco fiel")
    r.detalhes = {"mid_chegada": mid, "impacto_pct": impacto_pct,
                  "origem_latencia": origem_latencia,
                  "taxa_ideal_usd": taxa_ideal,
                  "valor_ideal_usd": round(ideal, 2)}
    return r


class ExecutorSombra:
    """Idempotent shadow venue: a timeout is UNKNOWN, never a failure.

    The best practical line of the studied material: when a submission
    times out, the order may or may not exist — resending blindly is
    how a position gets doubled. Here every intent carries a
    deterministic `id_cliente`; the venue records the first outcome
    under that id, a simulated timeout hides it behind DESCONHECIDO,
    `consultar(id)` resolves it, and resubmitting the same id returns
    the recorded outcome instead of executing twice. The same id with
    a DIFFERENT payload is a conflict and is refused loudly.
    """

    def __init__(self, filtros: FiltrosSimbolo = FiltrosSimbolo(),
                 parametros: ParametrosExecucao = ParametrosExecucao(),
                 config: Config = DEFAULT_CONFIG):
        self.filtros, self.parametros, self.config = filtros, parametros, config
        self._registro: dict[str, tuple[IntencaoOrdem, ResultadoExecucao]] = {}
        self.execucoes_reais = 0     # fills actually computed (proof counter)

    def enviar(self, intencao: IntencaoOrdem, mercado: CondicoesMercado,
               simular_timeout: bool = False) -> ResultadoExecucao:
        anterior = self._registro.get(intencao.id_cliente)
        if anterior is not None:
            intencao_antiga, resultado = anterior
            if intencao_antiga != intencao:
                return ResultadoExecucao(
                    id_cliente=intencao.id_cliente, moeda=intencao.moeda,
                    lado=intencao.lado, status=REJEITADA,
                    preco_ideal=intencao.preco_referencia,
                    valor_solicitado_usd=intencao.valor_usd,
                    motivo="id_cliente reusado com payload diferente: "
                           "conflito de idempotencia, nada executado")
            return resultado          # idempotent: never a second fill
        resultado = executar(intencao, mercado, self.filtros,
                             self.parametros, self.config)
        self.execucoes_reais += 1
        self._registro[intencao.id_cliente] = (intencao, resultado)
        if simular_timeout:
            # The venue DID process it; the caller just does not know.
            return ResultadoExecucao(
                id_cliente=intencao.id_cliente, moeda=intencao.moeda,
                lado=intencao.lado, status=DESCONHECIDO,
                preco_ideal=intencao.preco_referencia,
                valor_solicitado_usd=intencao.valor_usd,
                motivo="timeout: estado desconhecido — nunca assumir que "
                       "falhou; consultar pelo id_cliente antes de "
                       "qualquer reenvio")
        return resultado

    def consultar(self, id_cliente: str) -> ResultadoExecucao | None:
        """The recorded outcome, or None if the venue never saw the id
        (only then is a fresh submission safe)."""
        registro = self._registro.get(id_cliente)
        return registro[1] if registro else None


def comparar_sombra(intencao: IntencaoOrdem, mercado: CondicoesMercado,
                    **kw) -> dict:
    """Ideal (live) vs faithful, for one intent, as a flat log row."""
    r = executar(intencao, mercado, **kw)
    return {
        "id_cliente": r.id_cliente, "moeda": r.moeda, "lado": r.lado,
        "status_fiel": r.status, "motivo": r.motivo,
        "preco_ideal": r.preco_ideal, "preco_fiel": r.preco_executado,
        "valor_solicitado_usd": r.valor_solicitado_usd,
        "valor_executado_usd": r.valor_executado_usd,
        "fracao_preenchida": round(r.fracao_preenchida, 6),
        "taxa_usd": r.taxa_usd, "custo_spread_usd": r.custo_spread_usd,
        "custo_impacto_usd": r.custo_impacto_usd,
        "custo_latencia_usd": r.custo_latencia_usd,
        "delta_vs_ideal_usd": r.delta_vs_ideal_usd,
        "delta_vs_ideal_pct": (round(r.delta_vs_ideal_usd
                                     / r.valor_solicitado_usd * 100, 4)
                               if r.valor_solicitado_usd else 0.0),
        "ativo_no_vivo": ATIVO_NO_VIVO,
    }


def agregar_sombra(linhas: list[dict]) -> dict:
    """Shadow summary: what fidelity would have cost, and how often
    the live engine assumed a fill a venue would not have given."""
    if not linhas:
        return {"intencoes": 0}
    por_status: dict[str, int] = {}
    for linha in linhas:
        por_status[linha["status_fiel"]] = por_status.get(linha["status_fiel"], 0) + 1
    solicitado = sum(l["valor_solicitado_usd"] for l in linhas)
    delta = sum(l["delta_vs_ideal_usd"] for l in linhas)
    return {
        "intencoes": len(linhas), "por_status": por_status,
        "valor_solicitado_usd": round(solicitado, 2),
        "delta_total_vs_ideal_usd": round(delta, 2),
        "delta_total_vs_ideal_pct": round(delta / solicitado * 100, 4) if solicitado else 0.0,
        "custo_spread_usd": round(sum(l["custo_spread_usd"] for l in linhas), 2),
        "custo_impacto_usd": round(sum(l["custo_impacto_usd"] for l in linhas), 2),
        "custo_latencia_usd": round(sum(l["custo_latencia_usd"] for l in linhas), 2),
        "leitura": ("delta positivo = a execucao fiel custa mais que a "
                    "provisao fixa do motor vivo; negativo = a provisao "
                    "era generosa para estes tamanhos. Rejeitadas/parciais "
                    "sao fills que o motor vivo assumiu e um venue nao "
                    "daria — nao entram no delta como custo."),
    }
