"""Paper/engineering pre-trade limits, derived -- never invented.

R03 slice, 2026-12-18. Full inventory and judgement:
``PRE_TRADE_LIMITS.md``. Offline and pure: no wallet, file, network
or live cycle is touched, so the running P1 sample cannot change.

The defect this fixes at the root: ``testnet.validate_order_intent``
judged every model by ``config.max_por_moeda_pct`` (4% of initial
capital) and a reserve floor of 20% of INITIAL capital. The 4% is
only the default thesis slice. Frozen theses register their own
sizing (8% regime-exit candidate, 5-12% tournament slices, a 10%
current-value cap, an 80% current-value single-coin exposure, 4x4%
dip tranches), and every non-ruler live model checks the reserve
against 20% of CURRENT value. The R02 shadow tape at the base of
this slice held 7 buys and the guard refused 3 strategy-legal ones
(US$ 800, US$ 800, US$ 600) with ``per_coin_cap_exceeded`` -- the
guard, not the strategy, was wrong. A guard for P2 must replicate
the chosen thesis (PORTAO.md: "same decisions and sizes"), so the
cap has to come from that thesis's registered numbers.

Every number below is read from its single source at call time:

- per-coin cap and long order size: the model's own frozen params
  (``agente.VARIANTES`` / ``teses_torneio.VARIANTES_TORNEIO``), or
  ``config.max_por_moeda_pct`` where the model registers no slice;
  the DCA ruler's order is ``agente.DCA_PCT_POR_MOEDA``;
- reserve floor: ``config.reserva_minima_stablecoin_pct`` of current
  value (non-rulers, as the live code checks it) or of initial
  capital (rulers, as their code checks it);
- total/long envelope: ``1 - reserva`` of the base, plus -- only
  for short-permitting models -- the registered short proceeds
  ceiling, because the live cash includes short proceeds and no
  tighter long limit is registered anywhere (declared, weak);
- short direction: ``len(config.short_moedas) * config.short_pct``
  of initial capital when the thesis permits shorts, else zero.
  New shorts stay suspended by the funding gate regardless;
- daily loss: ``portao.CRITERIOS.perda_diaria_max_pct`` (portao-v1,
  pre-registered 2026-12-15), on initial capital, exactly as the
  testnet guard already applied it;
- fat-finger deviation: ``execucao_simulada.ParametrosExecucao``
  ``.desvio_maximo_pct`` (the faithful-execution price band). That
  is a declared engineering assumption, not an owner-registered
  P2 number -- see ``NUMEROS_DE_P2``.

What this deliberately does NOT do: invent the real robot's risk
numbers. ``NUMEROS_DE_P2`` lists what still needs a dated
pre-registration before P2, with no fake default. These paper
limits are the strategy's own envelope (they catch a sizing bug,
a fat finger, a runaway loop), not a judgement that the envelope
itself is prudent with real money.

Known honest limits: exposure caps are checked on current US$
exposure, so a position that APPRECIATED past its entry cap can
make a later top-up (DCA ruler, rebalance) refuse where the live
strategy would trade; the entry envelope is what is registered,
an appreciation rule is not. ``valor_atual_usd=None`` uses the
initial capital as the base and says so in ``base``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .config import DEFAULT_CONFIG, Config
from .execucao_simulada import ParametrosExecucao
from .order_machine import PreTradeLimits, PreTradeVerdict, pre_trade_check
from .portao import CRITERIOS
from .testnet import GuardContext

#: Numbers with no registered source. No default is faked for any
#: of them; each needs a dated pre-registration before P2
#: (RUNBOOK_TESTNET.md checklist item 1), and R03 cannot honestly
#: close on the real robot until they exist.
NUMEROS_DE_P2 = (
    "real-robot per-asset/total/direction caps: the paper envelope "
    "derived here replicates the thesis (up to 80% in one coin for "
    "volatilidade_alvo; long envelope inflated by short proceeds "
    "for short-permitting theses) -- whether the robot may run "
    "that envelope, or a tighter one, is an owner decision",
    "adverse-slippage tolerance for fills (order_machine "
    "OrderManager requires it; no source registers a value)",
    "daily turnover cap (PLANO_SEGURANCA.md section 4: 'a cap set "
    "by the owner' -- never set)",
    "daily-loss base and clock: portao-v1 registers 10%, the guard "
    "applies it to initial capital per calendar day supplied by "
    "the caller, the governor pauses buys at >10% from the 24h "
    "peak, and the shadow diagnostic uses 6%/24h (not adopted) -- "
    "P2 must register which definition binds the robot",
    "fat-finger band confirmation: 10% is borrowed from the "
    "faithful-execution assumptions, not owner-registered",
    "appreciation rule: whether a position grown past its entry "
    "cap may be topped up, must be trimmed, or is simply held",
    "PLANO_SEGURANCA.md section 4 still says 16% maximum per long "
    "trade (the 5-coin era); config lowered the default slice to "
    "4% on 2026-12-11 and theses register 3.75-80% -- the plan "
    "needs a dated correction, it is not a source here",
)


@dataclass(frozen=True)
class LimitesPaper:
    """One model's derived limits, with the source of each number."""

    modelo: str
    versao: str
    base: str                     # what current-value numbers used
    teto_por_moeda_usd: float     # long, existing + new
    ordem_long_maxima_usd: float
    ordem_maxima_usd: float       # long or (suspended) short
    exposicao_long_maxima_usd: float
    exposicao_short_maxima_usd: float
    exposicao_total_maxima_usd: float
    reserva_minima_usd: float
    perda_diaria_maxima_usd: float
    desvio_maximo_fracao: float
    permite_short: bool
    fontes: tuple
    config: Config = field(default_factory=lambda: DEFAULT_CONFIG)

    def pre_trade_limits(self) -> PreTradeLimits:
        """The order-machine numbers, now with a source each."""
        return PreTradeLimits(
            max_order_notional_usd=self.ordem_maxima_usd,
            max_total_exposure_usd=self.exposicao_total_maxima_usd,
            max_mid_deviation_fraction=self.desvio_maximo_fracao)

    def contexto_guarda(self, *, caixa_usd, posicao_existente_usd=0.0,
                        perda_hoje_usd=0.0,
                        kill_switch_ativo=False) -> GuardContext:
        """Guard context carrying THIS model's cap and reserve."""
        return GuardContext(
            cash_usd=caixa_usd,
            existing_position_usd=posicao_existente_usd,
            loss_today_usd=perda_hoje_usd,
            kill_switch_active=kill_switch_ativo, config=self.config,
            per_coin_cap_usd=self.teto_por_moeda_usd,
            reserve_floor_usd=self.reserva_minima_usd)

    def como_dicionario(self) -> dict:
        return {name: getattr(self, name) for name in (
            "modelo", "versao", "base", "teto_por_moeda_usd",
            "ordem_long_maxima_usd", "ordem_maxima_usd",
            "exposicao_long_maxima_usd", "exposicao_short_maxima_usd",
            "exposicao_total_maxima_usd", "reserva_minima_usd",
            "perda_diaria_maxima_usd", "desvio_maximo_fracao",
            "permite_short")} | {"fontes": list(self.fontes)}


def _positivo(valor) -> bool:
    return (isinstance(valor, (int, float)) and not isinstance(valor, bool)
            and math.isfinite(valor) and valor > 0)


def limites_do_modelo(nome, params=None, *, config=DEFAULT_CONFIG,
                      valor_atual_usd=None) -> LimitesPaper:
    """Derive one model's paper limits from its frozen params.

    ``params=None`` reads ``agente.VARIANTES[nome]`` (lazy import:
    this module must stay importable without the live agent). An
    unrecognised sizing shape fails closed -- a new thesis registers
    its sizing in a shape named here, or it gets no limits.
    """
    if params is None:
        from .agente import VARIANTES
        if nome not in VARIANTES:
            raise ValueError(f"modelo_desconhecido: {nome!r} is not in "
                             "agente.VARIANTES; no limits are guessed")
        params = VARIANTES[nome]
    if not isinstance(params, dict):
        raise ValueError("params_invalidos: frozen thesis params dict "
                         "is required")
    inicial = config.capital_inicial
    if valor_atual_usd is not None and not _positivo(valor_atual_usd):
        raise ValueError("valor_atual_invalido: current wallet value "
                         "must be a positive finite number or None")
    atual = inicial if valor_atual_usd is None else float(valor_atual_usd)
    base = ("initial capital (no current value supplied)"
            if valor_atual_usd is None else "current wallet value")
    regua = params.get("modo") in ("buy_and_hold", "dca")
    fontes = []
    # The sizing numbers themselves, at the source. Until 2026-12-18
    # a NaN slice derived a NaN cap (the crash came later, in another
    # module, naming neither thesis nor field), a negative slice a
    # negative cap, True a 100%-of-capital slice, text a TypeError
    # and a ladder without tranches_maximas a bare KeyError. Frozen
    # theses register positive finite numbers; anything else fails
    # closed here, by name.
    for campo in ("tranche_pct", "tranches_maximas",
                  "teto_por_moeda_pct", "exposicao_maxima_pct",
                  "fatia_por_moeda_pct", "max_por_moeda_pct"):
        if campo in params and not _positivo(params[campo]):
            raise ValueError(
                f"params_invalidos: {nome!r} {campo}="
                f"{params[campo]!r} is not a positive finite number; "
                "no limits are derived from it")
    if "tranche_pct" in params and "tranches_maximas" not in params:
        raise ValueError(
            f"params_invalidos: {nome!r} registers tranche_pct "
            "without tranches_maximas; the ladder has no hard cap")

    if params.get("modo") == "buy_and_hold":
        teto = ordem_long = inicial * config.max_por_moeda_pct
        fontes.append("per-coin/order: config.max_por_moeda_pct of "
                      "initial capital, bought once (agente ruler)")
    elif params.get("modo") == "dca":
        from .agente import DCA_PCT_POR_MOEDA
        ordem_long = inicial * DCA_PCT_POR_MOEDA
        # No per-coin cap is registered for the accumulating ruler;
        # the only derivable bound is the whole invested envelope.
        teto = atual * (1 - config.reserva_minima_stablecoin_pct)
        fontes.append("order: agente.DCA_PCT_POR_MOEDA of initial "
                      "capital weekly; per-coin: none registered, "
                      "bound is the invested envelope (weak, declared)")
    elif "tranche_pct" in params:
        ordem_long = inicial * params["tranche_pct"]
        teto = ordem_long * params["tranches_maximas"]
        fontes.append("order: tranche_pct of initial capital; "
                      "per-coin: tranches_maximas x tranche (the "
                      "ladder's hard cap)")
    elif "teto_por_moeda_pct" in params:
        teto = ordem_long = atual * params["teto_por_moeda_pct"]
        fontes.append("per-coin/order: teto_por_moeda_pct of current "
                      "value (rebalance target cap)")
    elif "exposicao_maxima_pct" in params:
        teto = ordem_long = atual * params["exposicao_maxima_pct"]
        fontes.append("per-coin/order: exposicao_maxima_pct of "
                      "current value (single-coin thesis; the "
                      "envelope itself, see NUMEROS_DE_P2)")
    elif "fatia_por_moeda_pct" in params:
        teto = ordem_long = inicial * params["fatia_por_moeda_pct"]
        fontes.append("per-coin/order: fatia_por_moeda_pct of "
                      "initial capital (frozen thesis slice/target)")
    elif "score_compra" in params or "max_por_moeda_pct" in params:
        pct = params.get("max_por_moeda_pct", config.max_por_moeda_pct)
        teto = ordem_long = inicial * pct
        fontes.append(
            "per-coin/order: thesis max_por_moeda_pct of initial "
            "capital" if "max_por_moeda_pct" in params else
            "per-coin/order: config.max_por_moeda_pct of initial "
            "capital (thesis registers no slice)")
    else:
        raise ValueError(
            f"dimensionamento_desconhecido: {nome!r} registers no "
            "sizing shape this module can derive from; failing "
            "closed instead of guessing a cap")

    permite_short = params.get("permitir_short") is True
    short_max = (len(config.short_moedas) * config.short_pct * inicial
                 if permite_short else 0.0)
    envelope = atual * (1 - config.reserva_minima_stablecoin_pct)
    # Live cash includes short proceeds (portfolio.abrir_short), so
    # the reserve check alone lets longs reach envelope + proceeds.
    long_max = envelope + short_max
    fontes.append(
        "long/total: (1 - config.reserva_minima_stablecoin_pct) of "
        "the base"
        + (" + registered short-proceeds ceiling (cash includes "
           "short proceeds; no tighter limit is registered)"
           if permite_short else ""))
    fontes.append(
        "short direction: len(config.short_moedas) x "
        "config.short_pct of initial capital; new shorts still "
        "suspended by the funding gate" if permite_short else
        "short direction: zero (thesis does not permit shorts)")
    reserva = (inicial if regua else atual) \
        * config.reserva_minima_stablecoin_pct
    fontes.append("reserve: config.reserva_minima_stablecoin_pct of "
                  + ("initial capital (ruler code)" if regua
                     else "current value (live code)"))
    fontes.append("daily loss: portao.CRITERIOS.perda_diaria_max_pct "
                  "of initial capital (portao-v1)")
    fontes.append("fat-finger: execucao_simulada.ParametrosExecucao"
                  ".desvio_maximo_pct (declared assumption, P2 to "
                  "confirm)")
    return LimitesPaper(
        modelo=nome, versao=str(params.get("versao", "")), base=base,
        teto_por_moeda_usd=teto, ordem_long_maxima_usd=ordem_long,
        ordem_maxima_usd=max(ordem_long,
                             inicial * config.short_pct
                             if permite_short else 0.0),
        exposicao_long_maxima_usd=long_max,
        exposicao_short_maxima_usd=short_max,
        exposicao_total_maxima_usd=long_max + short_max,
        reserva_minima_usd=reserva,
        perda_diaria_maxima_usd=inicial
        * CRITERIOS.perda_diaria_max_pct / 100.0,
        desvio_maximo_fracao=ParametrosExecucao().desvio_maximo_pct,
        permite_short=permite_short, fontes=tuple(fontes),
        config=config)


def limites_de_todos(*, config=DEFAULT_CONFIG, valor_atual_usd=None) -> dict:
    """Every registered model (live, rulers, candidates), derived."""
    from .agente import VARIANTES
    return {nome: limites_do_modelo(nome, params, config=config,
                                    valor_atual_usd=valor_atual_usd)
            for nome, params in VARIANTES.items()}


def checar_paper(limites, intent, *, caixa_usd, preco_decisao_usd,
                 preco_mid_usd, exposicao_long_usd=0.0,
                 exposicao_short_usd=0.0, posicao_existente_usd=0.0,
                 perda_hoje_usd=0.0, kill_switch=None) -> PreTradeVerdict:
    """Every R03 leg for one model: guard + order machine + direction.

    ``order_machine.pre_trade_check`` sees one total-exposure scalar,
    so aggregate DIRECTION exposure (and a long-only thesis opening
    a short) is checked here. Reduce-only closes are never trapped
    by direction caps, exactly as in the guard.
    """
    motivos_extra = []
    for rotulo, valor in (("long", exposicao_long_usd),
                          ("short", exposicao_short_usd)):
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) \
                or not math.isfinite(valor) or valor < 0:
            motivos_extra.append(
                f"exposicao_{rotulo}_invalida: current {rotulo} "
                "exposure must be a finite number >= 0 (unknown "
                "exposure fails closed)")
    total = (exposicao_long_usd + exposicao_short_usd
             if not motivos_extra else -1.0)
    veredito = pre_trade_check(
        intent,
        limites.contexto_guarda(
            caixa_usd=caixa_usd,
            posicao_existente_usd=posicao_existente_usd,
            perda_hoje_usd=perda_hoje_usd),
        limites.pre_trade_limits(),
        decision_price_usd=preco_decisao_usd, mid_price_usd=preco_mid_usd,
        current_total_exposure_usd=total, kill_switch=kill_switch)
    if not motivos_extra and getattr(intent, "reduce_only", None) is not True \
            and _positivo(getattr(intent, "notional_usd", None)):
        if getattr(intent, "short", None) is True:
            if not limites.permite_short:
                motivos_extra.append(
                    "short_nao_permitido_pela_tese: this thesis "
                    "registers permitir_short=False")
            elif exposicao_short_usd + intent.notional_usd \
                    > limites.exposicao_short_maxima_usd + 1e-9:
                motivos_extra.append(
                    "exposicao_short_excedida: existing + new short "
                    "exposure exceeds the registered short direction "
                    "ceiling")
        elif exposicao_long_usd + intent.notional_usd \
                > limites.exposicao_long_maxima_usd + 1e-9:
            motivos_extra.append(
                "exposicao_long_excedida: existing + new long "
                "exposure exceeds the registered long envelope")
    motivos = tuple(veredito.reasons) + tuple(motivos_extra)
    return PreTradeVerdict(ok=not motivos, reasons=motivos,
                           warnings=veredito.warnings)


def registro_do_veredito(limites, intent, veredito) -> dict:
    """Serialisable refusal/approval record: who, what, why, limits.

    The order manager already persists refusals it drives
    (``REFUSED_BEFORE_SEND``) and the shadow tape records guard
    codes; this is the same record for a pure paper check, so a
    refusal is never just a boolean somebody saw once.
    """
    return {
        "modelo": limites.modelo, "versao": limites.versao,
        "ok": veredito.ok, "motivos": list(veredito.reasons),
        "avisos": list(veredito.warnings),
        "intencao": {name: getattr(intent, name, None) for name in (
            "side", "symbol", "notional_usd", "reference",
            "reduce_only", "short", "leverage")},
        "limites": limites.como_dicionario(),
    }
