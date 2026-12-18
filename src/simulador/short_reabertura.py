"""Offline/shadow design for reopening shorts -- the glue that was missing.

2026-12-18, item 5 of the short design. Full inventory, sequence and
honest limits: ``SHORT_REOPENING.md``. Nothing here is imported by
the live cycle, the P1 sample or the robot cohort, nothing writes a
file, and nothing flips ``config.funding_verificado``: this module
is the tested design a future dated decision would wire in, and a
mock rehearsal of it. Shorts stay suspended today.

What already existed, and is reused rather than rebuilt:

- suspension by default, the four shortable coins, the 8% slice and
  the +10% short stop (``config.py``); gate P0.3 and the provisional
  short-P&L mark (``portao.py``, ``PORTAO.md``);
- the mechanical 7-day funding clock, which never authorises
  anything by itself (``evidencia_funding.py``), settled-rate
  reconstruction and the plausible-rate ceiling
  (``funding_liquidado.py``);
- the guard: shortable set, per-short cap, leverage exactly 1x,
  reduce-only never trapped (``testnet.py``); per-thesis paper
  limits including short-direction exposure, derived and never
  invented (``limites_pre_trade.py``); the kill switch
  (``kill_switch.py``); faithful simulated execution
  (``execucao_simulada.py``);
- cohort v1 refusing every short opening whatever the live flag
  says, and ``take_profit`` named as conditional with its own birth
  (``coorte_robo.py``, ``ROBOT_COHORT.md``).

The gaps this module closes, and only these:

1. **The bool was the whole gate.** ``shorts_novos_permitidos`` and
   the guard ask only ``funding_verificado`` plus a rate, so one
   flipped boolean -- by a patch, a merge, a tired hand -- reopened
   shorts with no 7-day record and no dated decision anywhere in
   code. ``avaliar_reabertura`` requires the collector's evidence
   (recomputed, never the boolean alone), a dated express decision
   recorded AFTER eligibility, a named new sample and funding
   source, and the registered time floor. Completing the clock
   opens nothing by itself.
2. **Funding charged a nominal hour.** The live cycle calls
   ``agente.aplicar_funding`` without ``horas``, so a dropped cycle
   (the host scheduler drops most hourly alerts) charges one hour
   for three. The live sample is not touched; the new sample's
   design charges the real interval, refuses a missing/implausible
   rate instead of booking zero, and refuses a single rate stretched
   past one 8h funding period (longer gaps need the settled-rate
   reconstruction, never an extrapolation).
3. **A short close by notional leaves dust.** The cohort solved the
   mirror trap for long closes; a buy-back is the other side: the
   adverse price is ABOVE the mid, so notional-at-mid buys back
   less than the position and a residue stays open forever. The
   rehearsal books the exact target quantity at the faithful price,
   partial only when depth really caps it.
4. **``take_profit``'s birth was prose.** Its cohort criteria live
   in ``ROBOT_COHORT.md`` and nowhere in code. The manifest below
   transcribes them, with rulers born at the same instant, and
   refuses to exist without the authorisation above.

Honest limits, stated: pure code validates the FORM and consistency
of a decision record; it cannot prove authorship. A well-formed
record written by the wrong hand is indistinguishable here -- which
is why wiring this in must read the decision from the dated record
the owner actually made (commit/doc), reviewed as such, never from
an environment variable or a caller-supplied dict at runtime. The
book keeps the live cash semantics (proceeds credited, buy-back
debited) for comparability: there is no futures margin or
liquidation model, at 1x, and inventing one is a dated decision
before birth, not a patch mid-sample. No P2 robot number is
invented (``limites_pre_trade.NUMEROS_DE_P2`` stands). No model has
proved anything; R02 and R03 stay open.

Paper only: fictitious money, no key, no account, no network.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone

from .config import DEFAULT_CONFIG, Config
from .evidencia_funding import MAX_GAP_HORAS
from .execucao_simulada import PARCIAL, PREENCHIDA, executar
from .funding_liquidado import TAXA_MAX_ABS
from .intencao import IntencaoOrdem, validade_de
from .limites_pre_trade import checar_paper, limites_do_modelo
from .portao import CRITERIOS
from .testnet import SHORTABLE_SYMBOLS, OrderIntent

#: The funding clock can complete 2026-12-23 21:00 UTC if every
#: cycle stays covered (ROBOT_COHORT.md). No reopening before that
#: instant, whatever any record claims; a broken streak moves
#: eligibility later, never earlier -- the evidence governs then.
PISO_REABERTURA_UTC = datetime(2026, 12, 23, 21, 0, tzinfo=timezone.utc)

#: The one scope a reopening decision may carry. Exact match: a
#: decision about something else (a thesis swap, a testnet step)
#: must never be readable as this one.
ESCOPO_REABERTURA = "reabrir_shorts_paper_amostra_nova"

#: Samples a reopening may never retrofit into. The running P1
#: sample and cohort v1 were born long-only/suspended; shorts enter
#: a new sample with its own birth, or not at all.
AMOSTRAS_RESERVADAS = frozenset({
    "p1", "vivo", "live", "coorte_robo", "coorte-v1", "cohort-v1",
    "coorte", "cohort",
})

_PERIODO_FUNDING_HORAS = 8.0
# fullmatch, not $: $ also matches before a trailing newline, and
# "nova-v1\n" is not a plain sample id (hidden clients, 2026-12-18).
_AMOSTRA_RE = re.compile(r"[a-z0-9][a-z0-9._-]{2,63}")


@dataclass(frozen=True)
class DecisaoReaberturaShort:
    """One dated express decision, as data. No validation here on
    purpose: ``avaliar_reabertura`` judges every field, so a
    malformed record is refused with named reasons, not an
    exception a caller might swallow into a default."""

    decidida_em: str            # ISO-8601, timezone required
    escopo: str                 # exactly ESCOPO_REABERTURA
    amostra_id: str             # the NEW sample, never P1/cohort v1
    teses: tuple                # short-permitting frozen theses only
    fonte_funding: str          # the verified source, by name
    registro: str               # where the dated decision is recorded


@dataclass(frozen=True)
class VereditoReabertura:
    ok: bool
    motivos: tuple = ()
    elegivel_em: str | None = None

    @property
    def codigos(self) -> tuple:
        return tuple(m.split(":", 1)[0] for m in self.motivos)


def _instante(valor) -> datetime | None:
    """Aware ISO-8601 or None. Naive text is refused, not guessed:
    a floor in UTC judged against a naive local time is how a gate
    opens three hours early."""
    if not isinstance(valor, str) or not valor.strip():
        return None
    try:
        momento = datetime.fromisoformat(valor.replace("Z", "+00:00"))
    except ValueError:
        return None
    return momento if momento.tzinfo is not None else None


def _numero(valor) -> bool:
    return (isinstance(valor, (int, float)) and not isinstance(valor, bool)
            and math.isfinite(valor))


def _teses_short() -> dict:
    from .agente import VARIANTES
    return {nome: p for nome, p in VARIANTES.items()
            if p.get("permitir_short") is True}


def avaliar_reabertura(evidencia, decisao, *, agora) -> VereditoReabertura:
    """May a new paper sample open shorts at ``agora``? Fail closed.

    ``evidencia`` is the dict ``evidencia_funding`` collects; every
    number is recomputed from its timestamps, so ``elegivel_7_dias``
    alone -- asserted, edited, or stale -- authorises nothing. The
    streak must also still be CURRENT: silence past the collector's
    own ``MAX_GAP_HORAS`` breaks a streak there, and a reopening
    judged on a record that stopped days ago would be judging a
    source nobody has exercised since.

    ``decisao=None`` is the default state of the world and refuses:
    completing the clock never opens anything by itself.
    """
    motivos: list[str] = []
    instante = _instante(agora)
    if instante is None:
        return VereditoReabertura(False, (
            "agora_invalido: an aware ISO-8601 instant is required; "
            "a naive or missing clock fails closed",))
    if instante < PISO_REABERTURA_UTC:
        motivos.append(
            "antes_do_piso: no reopening before "
            f"{PISO_REABERTURA_UTC.isoformat()}, whatever any record "
            "claims (ROBOT_COHORT.md)")

    # -- evidence: recomputed, never the boolean alone --------------
    elegivel_em = None
    if not isinstance(evidencia, dict):
        motivos.append("evidencia_ausente: the funding collector's "
                       "dict is required; no record, no reopening")
        evidencia = {}
    inicio = _instante(evidencia.get("sequencia_inicio"))
    ultimo = _instante(evidencia.get("ultimo_ciclo"))
    elegivel = _instante(evidencia.get("elegivel_em"))
    dias_minimos = CRITERIOS.min_dias_funding_verificado
    if inicio is None or ultimo is None or elegivel is None:
        motivos.append(
            "evidencia_sem_tempos: sequence start, latest cycle and "
            "eligibility instant must all be aware timestamps")
    else:
        elegivel_em = elegivel.isoformat()
        horas = (ultimo - inicio).total_seconds() / 3600.0
        if evidencia.get("elegivel_7_dias") is not True:
            motivos.append("relogio_incompleto: the collector does "
                           "not report the 7-day clock complete")
        if horas < dias_minimos * 24.0:
            motivos.append(
                f"sequencia_curta: {horas:.2f}h covered < "
                f"{dias_minimos} consecutive days (gate P0.3)")
        try:
            esperado = inicio + timedelta(days=dias_minimos)
        except OverflowError:      # a year-9999 claim fails closed
            esperado = None
        if elegivel != esperado:
            motivos.append(
                "elegibilidade_inconsistente: elegivel_em is not the "
                "sequence start plus the registered window")
        dias = evidencia.get("dias_consecutivos")
        if not isinstance(dias, int) or isinstance(dias, bool) \
                or dias != int(horas // 24):
            motivos.append(
                "dias_inconsistentes: dias_consecutivos does not "
                "recompute from the sequence timestamps")
        declaradas = evidencia.get("sequencia_horas")
        if not _numero(declaradas) or abs(declaradas - horas) > 0.02:
            motivos.append(
                "horas_inconsistentes: sequencia_horas does not "
                "recompute from the sequence timestamps")
        ciclos = evidencia.get("ciclos_na_sequencia")
        # A gapless streak (collector rule) over this span needs at
        # least this many cycles; two timestamps a week apart are a
        # claim, not a week of covered cycles.
        minimos = math.ceil(horas / MAX_GAP_HORAS) + 1 if horas > 0 else 1
        if not isinstance(ciclos, int) or isinstance(ciclos, bool) \
                or ciclos < minimos:
            motivos.append(
                f"ciclos_insuficientes: {ciclos!r} covered cycles "
                f"cannot span {horas:.1f}h with no gap over "
                f"{MAX_GAP_HORAS}h (at least {minimos})")
        if ultimo > instante:
            motivos.append("evidencia_do_futuro: the latest covered "
                           "cycle is after the instant judged")
        elif (instante - ultimo) > timedelta(hours=MAX_GAP_HORAS):
            motivos.append(
                "evidencia_velha: the latest covered cycle is more "
                f"than {MAX_GAP_HORAS}h old; the streak is no longer "
                "current and the source must be exercised again")

    # -- the dated express decision -----------------------------------
    if decisao is None:
        motivos.append(
            "sem_decisao_datada: completing the funding clock opens "
            "nothing by itself; a dated express decision is required")
    elif not isinstance(decisao, DecisaoReaberturaShort):
        motivos.append("decisao_forma_errada: a "
                       "DecisaoReaberturaShort record is required")
    else:
        decidida = _instante(decisao.decidida_em)
        if decidida is None:
            motivos.append("decisao_sem_data: decidida_em must be an "
                           "aware ISO-8601 instant")
        else:
            if decidida < PISO_REABERTURA_UTC:
                motivos.append("decisao_antes_do_piso: a decision "
                               "dated before the registered floor "
                               "decided on evidence that did not exist")
            if elegivel is not None and decidida < elegivel:
                motivos.append(
                    "decisao_antes_da_evidencia: the decision predates "
                    "eligibility; the record is judged first, the "
                    "decision comes after, never the reverse")
            if decidida > instante:
                motivos.append("decisao_do_futuro: the decision is "
                               "dated after the instant judged")
        if decisao.escopo != ESCOPO_REABERTURA:
            motivos.append(
                f"escopo_errado: scope must be exactly "
                f"{ESCOPO_REABERTURA!r}, not {decisao.escopo!r}")
        amostra = decisao.amostra_id
        if not isinstance(amostra, str) or not _AMOSTRA_RE.fullmatch(amostra):
            motivos.append("amostra_invalida: the new sample needs a "
                           "plain lowercase id")
        elif amostra in AMOSTRAS_RESERVADAS or "coorte_robo" in amostra:
            motivos.append(
                "amostra_reservada: shorts are never retrofitted "
                "into the running P1 sample or cohort v1; a new "
                "sample with its own birth, or not at all")
        teses = decisao.teses
        permitidas = _teses_short()
        if not isinstance(teses, (tuple, list)) or not teses \
                or len(teses) > len(permitidas) \
                or any(not isinstance(t, str) for t in teses) or len(set(teses)) != len(teses) \
                or any(t not in permitidas for t in teses):
            motivos.append(
                "teses_invalidas: name each thesis once, and only "
                "frozen theses that register permitir_short=True "
                f"({', '.join(sorted(permitidas))})")
        for campo in ("fonte_funding", "registro"):
            valor = getattr(decisao, campo)
            if not isinstance(valor, str) or not valor.strip() \
                    or len(valor) > 200:
                motivos.append(
                    f"{campo}_ausente: the decision must name it, "
                    "plainly and bounded")
    return VereditoReabertura(not motivos, tuple(motivos), elegivel_em)


# --- funding on real hours (the new sample only) ---------------------

def funding_intervalo_real(*, valor_posicao_usd, taxa_8h, inicio, fim,
                           fonte) -> dict:
    """One funding accrual on the REAL interval, or a loud refusal.

    Positive rate: the short receives. Negative: the short pays.
    A missing, non-finite or implausible rate is never booked as
    zero -- zero is a measurement, and nobody measured it. A single
    observed rate may cover at most one 8h funding period; a longer
    silence is reconstructed from settled rates
    (``funding_liquidado.calcular_correcoes``) or the sample's P&L
    stays marked incomplete, never extrapolated from one print.
    """
    comeco, termino = _instante(inicio), _instante(fim)
    if comeco is None or termino is None:
        raise ValueError("funding_sem_tempos: aware interval "
                         "timestamps are required")
    horas = (termino - comeco).total_seconds() / 3600.0
    if horas <= 0:
        raise ValueError(f"funding_intervalo_invalido: {horas}h is "
                         "not an interval (zero/negative time "
                         "accrues nothing and hides a clock bug)")
    if horas > _PERIODO_FUNDING_HORAS:
        raise ValueError(
            f"funding_intervalo_longo: {horas:.2f}h under one "
            "observed rate spans more than one 8h funding period; "
            "reconstruct from settled rates, never extrapolate")
    if not _numero(valor_posicao_usd) or valor_posicao_usd <= 0:
        raise ValueError("funding_posicao_invalida: position value "
                         "must be a positive finite number")
    if not _numero(taxa_8h) or abs(taxa_8h) > TAXA_MAX_ABS:
        raise ValueError(
            f"funding_taxa_invalida: {taxa_8h!r} is missing, "
            f"non-finite or past the plausible ceiling "
            f"({TAXA_MAX_ABS}); never booked as zero")
    if not isinstance(fonte, str) or not fonte.strip():
        raise ValueError("funding_sem_fonte: every accrual names "
                         "its source")
    valor = round(valor_posicao_usd * taxa_8h
                  * (horas / _PERIODO_FUNDING_HORAS), 4)
    return {"valor_usd": valor, "horas_reais": horas,
            "taxa_8h": float(taxa_8h), "fonte": fonte,
            "sentido": "recebido" if valor >= 0 else "pago",
            "inicio": comeco.isoformat(), "fim": termino.isoformat()}


def stop_short_atingido(preco_entrada, preco_atual,
                        config: Config = DEFAULT_CONFIG) -> bool:
    """The registered short stop, pure: price rose ``stop_short_pct``
    or more from entry. Same number and rule as the live book
    (``portfolio.verificar_stop``), read from config, never copied."""
    if not (_numero(preco_entrada) and preco_entrada > 0
            and _numero(preco_atual) and preco_atual > 0):
        raise ValueError("stop_precos_invalidos: entry and current "
                         "prices must be positive finite numbers; an "
                         "unpriceable stop is named, never assumed safe")
    return (preco_atual / preco_entrada - 1.0) >= config.stop_short_pct


# --- opening and closing, judged -------------------------------------

def _veredito(ok, motivos=(), avisos=(), **extra) -> dict:
    return {"ok": bool(ok), "motivos": list(motivos),
            "codigos": [m.split(":", 1)[0] for m in motivos],
            "avisos": list(avisos), **extra}


def checar_abertura_short_sombra(
        *, modelo, moeda, valor_usd, preco_decisao_usd, preco_mid_usd,
        evidencia, decisao, agora, taxa_funding_8h, fonte_funding,
        caixa_usd, exposicao_long_usd=0.0, exposicao_short_usd=0.0,
        posicao_existente_usd=0.0, perda_hoje_usd=0.0,
        kill_switch=None, alavancagem=1.0, config: Config = DEFAULT_CONFIG,
        referencia="sombra-short-abertura") -> dict:
    """Every leg for one shadow short opening, in gate order.

    Authorisation first (evidence + dated decision + floor), then
    the thesis the decision named, the shortable coin, this cycle's
    rate FROM THE VERIFIED SOURCE (switching sources silently would
    reopen on an unverified one), and only then the thesis's own
    paper limits through ``checar_paper`` -- guard caps, 1x, daily
    loss, kill switch, direction exposure, fat finger.

    The guard still asks the boolean, so an ephemeral config COPY
    carries ``funding_verificado=True`` after, and only after, the
    authorisation passed. The live config object is never mutated;
    that copy is the shadow's, and it dies with the call.
    """
    autorizacao = avaliar_reabertura(evidencia, decisao, agora=agora)
    if not autorizacao.ok:
        return _veredito(False, autorizacao.motivos, etapa="portao")
    motivos = []
    if modelo not in decisao.teses:
        motivos.append(
            f"tese_fora_da_decisao: {modelo!r} is not named by the "
            "dated decision; a decision for one thesis opens no other")
    if not isinstance(moeda, str) or moeda not in config.short_moedas \
            or moeda not in SHORTABLE_SYMBOLS:
        motivos.append(
            f"moeda_nao_shortavel: shorts only in "
            f"{', '.join(config.short_moedas)} (BTC/ETH/BNB/SOL)")
    if fonte_funding != decisao.fonte_funding:
        motivos.append(
            f"fonte_nao_verificada: this cycle's rate is from "
            f"{fonte_funding!r}, the decision verified "
            f"{decisao.fonte_funding!r}; switching sources needs a "
            "new dated decision")
    if not _numero(taxa_funding_8h) or abs(taxa_funding_8h) > TAXA_MAX_ABS:
        motivos.append(
            "funding_do_ciclo_invalido: no plausible rate this cycle, "
            "no opening (funding 'not measured' is gate P0.3 itself)")
    if motivos:
        return _veredito(False, motivos, etapa="desenho")
    sombra = replace(config, funding_verificado=True)
    limites = limites_do_modelo(modelo, config=sombra)
    intencao = OrderIntent(
        side="sell", symbol=SHORTABLE_SYMBOLS[moeda],
        notional_usd=valor_usd, reference=referencia, short=True,
        leverage=alavancagem)
    julgado = checar_paper(
        limites, intencao, caixa_usd=caixa_usd,
        preco_decisao_usd=preco_decisao_usd, preco_mid_usd=preco_mid_usd,
        exposicao_long_usd=exposicao_long_usd,
        exposicao_short_usd=exposicao_short_usd,
        posicao_existente_usd=posicao_existente_usd,
        perda_hoje_usd=perda_hoje_usd, kill_switch=kill_switch)
    return _veredito(julgado.ok, julgado.reasons, julgado.warnings,
                     etapa="limites", limites=limites.como_dicionario())


def checar_fechamento_short_sombra(
        *, modelo, moeda, valor_usd, posicao_existente_usd,
        preco_decisao_usd, preco_mid_usd, caixa_usd,
        exposicao_long_usd=0.0, exposicao_short_usd=0.0,
        perda_hoje_usd=0.0, kill_switch=None, alavancagem=1.0,
        config: Config = DEFAULT_CONFIG,
        referencia="sombra-short-fechamento") -> dict:
    """A reduce-only buy-back, judged with NO authorisation at all.

    No evidence, no decision, no funding rate, suspension in force,
    kill switch engaged, daily loss reached: the close still passes,
    exactly as the guard already rules -- a safety switch must never
    trap an open position, and a stop that needs permission is not
    a stop. Only shape binds it: a real shortable coin, 1x, and
    never more than the position that exists.
    """
    if not isinstance(moeda, str) or moeda not in SHORTABLE_SYMBOLS:
        return _veredito(False, [
            f"moeda_nao_shortavel: {moeda!r} has no short book"],
            etapa="desenho")
    limites = limites_do_modelo(modelo, config=config)
    intencao = OrderIntent(
        side="buy", symbol=SHORTABLE_SYMBOLS[moeda],
        notional_usd=valor_usd, reference=referencia, short=True,
        reduce_only=True, leverage=alavancagem)
    julgado = checar_paper(
        limites, intencao, caixa_usd=caixa_usd,
        preco_decisao_usd=preco_decisao_usd, preco_mid_usd=preco_mid_usd,
        exposicao_long_usd=exposicao_long_usd,
        exposicao_short_usd=exposicao_short_usd,
        posicao_existente_usd=posicao_existente_usd,
        perda_hoje_usd=perda_hoje_usd, kill_switch=kill_switch)
    return _veredito(julgado.ok, julgado.reasons, julgado.warnings,
                     etapa="limites")


# --- take_profit's own birth, as data --------------------------------

def manifesto_nascimento_take_profit(evidencia, decisao, *, agora,
                                     config: Config = DEFAULT_CONFIG) -> dict:
    """The manifest a future wiring would write at birth. Writes
    nothing, births nothing (``nascida`` is False): criteria
    transcribed from ``ROBOT_COHORT.md`` (2026-12-18), rulers born
    at the same instant because a thesis judged against rulers from
    another window is judged against another market, and cohort v1
    untouched -- it keeps refusing shorts either way."""
    autorizacao = avaliar_reabertura(evidencia, decisao, agora=agora)
    if not autorizacao.ok:
        raise ValueError("nascimento_recusado: "
                         + "; ".join(autorizacao.motivos))
    if "take_profit" not in decisao.teses:
        raise ValueError("nascimento_recusado: the dated decision "
                         "does not name take_profit")
    from .agente import VARIANTES
    elenco = ["take_profit", "buy_and_hold", "dca"]
    return {
        "amostra_id": decisao.amostra_id,
        "nascimento": agora, "nascida": False,
        "rotulo": ("desenho sombra; dinheiro ficticio; nenhum fill "
                   "real; nenhuma tese provada"),
        "teses": ["take_profit"], "reguas": ["buy_and_hold", "dca"],
        "versoes": {n: VARIANTES[n]["versao"] for n in elenco},
        "criterios": {"dias_minimos": 30, "fechados_minimos": 30,
                      "longs_e_shorts_contados_separados": True,
                      "drawdown_maximo_pct": 20.0,
                      "perna_short_julgada_sozinha": True,
                      "contagem_comparacoes_multiplas": 13,
                      "fonte": "ROBOT_COHORT.md (2026-12-18)"},
        "capital_por_carteira_usd": config.capital_inicial,
        "funding": {"fonte_verificada": decisao.fonte_funding,
                    "horas": "reais, por intervalo",
                    "intervalo_maximo_sob_uma_taxa_h": _PERIODO_FUNDING_HORAS,
                    "taxa_ausente": "recusa nomeada, nunca zero"},
        "limites_take_profit": limites_do_modelo(
            "take_profit", config=config).como_dicionario(),
        "decisao": {"decidida_em": decisao.decidida_em,
                    "escopo": decisao.escopo,
                    "registro": decisao.registro},
        "evidencia": {"elegivel_em": autorizacao.elegivel_em,
                      "sequencia_inicio": evidencia.get("sequencia_inicio"),
                      "ultimo_ciclo": evidencia.get("ultimo_ciclo"),
                      "ciclos_na_sequencia": evidencia.get(
                          "ciclos_na_sequencia")},
        "regras": [
            "coorte v1 intocada: continua recusando short",
            "P1 intocada: amostra nova, nascimento e janela proprios",
            "fechamento reduce-only nunca preso por portao, kill "
            "switch ou perda diaria",
            "fechamento por quantidade exata ao preco fiel",
            "caixa na semantica do vivo (proventos creditados); sem "
            "modelo de margem/liquidacao, 1x, limite declarado",
            "nenhum numero de P2 inventado (NUMEROS_DE_P2)",
        ],
        "pre_registro": "SHORT_REOPENING.md + ROBOT_COHORT.md",
    }


# --- end-to-end mock rehearsal ---------------------------------------

def ensaiar_short_sombra(
        *, evidencia, decisao, agora_abertura, mercado_abertura,
        intervalos_funding, agora_fechamento, mercado_fechamento,
        modelo="take_profit", moeda="bitcoin", valor_usd=800.0,
        taxa_funding_8h=0.0001, fonte_funding=None, kill_switch=None,
        alavancagem=1.0, antes_do_fechamento=None,
        config: Config = DEFAULT_CONFIG) -> dict:
    """One whole short, mock and in memory: gate -> limits -> faithful
    fill -> real-hours funding (each interval explicit) -> exact-
    quantity buy-back. Synthetic prices are the caller's and are
    labelled as such; this proves the chain adds up, never that a
    thesis works. ``antes_do_fechamento`` is the rehearsal script's
    hook (engage the kill switch, say); the chain does not know.

    A funding interval that cannot be measured stops the rehearsal
    with the position OPEN and no P&L claimed. In the real new
    sample a stop close is never trapped by that (see
    ``checar_fechamento_short_sombra``); what stays blocked is the
    VERDICT, until settled rates reconstruct the term.
    """
    abertura_em, fechamento_em = (_instante(agora_abertura),
                                  _instante(agora_fechamento))
    if fechamento_em is None or (abertura_em is not None
                                 and fechamento_em <= abertura_em):
        return {"estado": "recusado", "etapa": "tempo",
                "motivos": ["fechamento_invalido: the close must be an "
                            "aware instant after the opening; a close "
                            "before its own opening claims a P&L on "
                            "time that never passed"],
                "caixa_usd": float(config.capital_inicial),
                "posicao": None, "pnl_usd": None, "simulado": True,
                "rotulo": "ensaio mock; precos sinteticos; nada provado"}
    caixa = float(config.capital_inicial)
    fonte = fonte_funding if fonte_funding is not None else (
        decisao.fonte_funding if isinstance(
            decisao, DecisaoReaberturaShort) else "")
    abertura = checar_abertura_short_sombra(
        modelo=modelo, moeda=moeda, valor_usd=valor_usd,
        preco_decisao_usd=mercado_abertura.preco_medio,
        preco_mid_usd=mercado_abertura.preco_medio,
        evidencia=evidencia, decisao=decisao, agora=agora_abertura,
        taxa_funding_8h=taxa_funding_8h, fonte_funding=fonte,
        caixa_usd=caixa, kill_switch=kill_switch,
        alavancagem=alavancagem, config=config)
    if not abertura["ok"]:
        return {"estado": "recusado", "etapa": abertura["etapa"],
                "motivos": abertura["motivos"], "caixa_usd": caixa,
                "posicao": None, "pnl_usd": None, "simulado": True,
                "rotulo": "ensaio mock; precos sinteticos; nada provado"}
    intencao = IntencaoOrdem(
        id_cliente="sombra-short-abertura", moeda=moeda, lado="vender",
        valor_usd=valor_usd, preco_referencia=mercado_abertura.preco_medio,
        tipo="short", modelo=modelo, reduzir_apenas=False,
        motivo="ensaio mock de reabertura", emitida_em=agora_abertura,
        valida_ate=validade_de(agora_abertura))
    fill = executar(intencao, mercado_abertura, config=config)
    if fill.status not in (PREENCHIDA, PARCIAL):
        return {"estado": "recusado", "etapa": "venue",
                "motivos": [fill.motivo], "caixa_usd": caixa,
                "posicao": None, "pnl_usd": None, "simulado": True}
    quantidade = fill.quantidade
    caixa = round(caixa + fill.valor_executado_usd - fill.taxa_usd, 4)
    posicao = {"moeda": moeda, "quantidade": quantidade,
               "preco_entrada": fill.preco_executado,
               "proventos_usd": fill.valor_executado_usd,
               "taxa_abertura_usd": fill.taxa_usd}
    # The intervals must TILE the position's life exactly, from the
    # verified source (hidden clients, 2026-12-18: duplicated,
    # pre-opening, partial, empty and foreign-source funding all
    # closed with a claimed P&L -- missing funding booked as zero,
    # the very thing gate P0.3 exists to refuse).  Any hole,
    # overlap or foreign rate leaves the position open and the
    # verdict blocked, never a number.
    lancamentos, cursor = [], abertura_em
    if not isinstance(intervalos_funding, (list, tuple)):
        intervalos_funding = [intervalos_funding]
    for intervalo in intervalos_funding:
        try:
            if not isinstance(intervalo, dict):
                raise ValueError("funding_intervalo_forma_errada: "
                                 "each interval is a dict")
            if intervalo.get("fonte") != decisao.fonte_funding:
                raise ValueError(
                    f"funding_fonte_nao_verificada: accrual from "
                    f"{intervalo.get('fonte')!r}, the decision "
                    f"verified {decisao.fonte_funding!r}")
            if not _numero(intervalo.get("preco_posicao")) \
                    or intervalo["preco_posicao"] <= 0:
                raise ValueError("funding_preco_posicao_invalido: a "
                                 "positive finite price, never a bool")
            if _instante(intervalo.get("inicio")) != cursor:
                raise ValueError(
                    "funding_nao_contiguo: intervals must tile the "
                    "position exactly (no hole, overlap, duplicate "
                    "or time before the opening); this one starts "
                    f"{intervalo.get('inicio')!r}, coverage is at "
                    f"{cursor.isoformat()}")
            accrual = funding_intervalo_real(
                valor_posicao_usd=quantidade * intervalo["preco_posicao"],
                taxa_8h=intervalo["taxa_8h"], inicio=intervalo["inicio"],
                fim=intervalo["fim"], fonte=intervalo["fonte"])
            if _instante(intervalo["fim"]) > fechamento_em:
                raise ValueError("funding_alem_do_fechamento: an "
                                 "accrual past the buy-back charges "
                                 "time the position did not live")
            cursor = _instante(intervalo["fim"])
        except (ValueError, KeyError, TypeError) as erro:
            return {"estado": "funding_pendente", "etapa": "funding",
                    "motivos": [str(erro)], "caixa_usd": caixa,
                    "posicao": posicao, "funding": lancamentos,
                    "pnl_usd": None, "simulado": True,
                    "rotulo": ("posicao aberta; nenhum PnL alegado "
                               "sem o termo de funding")}
        caixa = round(caixa + accrual["valor_usd"], 4)
        lancamentos.append(accrual)
    if cursor != fechamento_em:
        return {"estado": "funding_pendente", "etapa": "funding",
                "motivos": ["funding_incompleto: coverage ends at "
                            f"{cursor.isoformat()}, the position "
                            f"lives to {fechamento_em.isoformat()}; "
                            "unmeasured funding is never zero"],
                "caixa_usd": caixa, "posicao": posicao,
                "funding": lancamentos, "pnl_usd": None,
                "simulado": True,
                "rotulo": ("posicao aberta; nenhum PnL alegado "
                           "sem o termo de funding")}
    if antes_do_fechamento is not None:
        antes_do_fechamento()
    existente = quantidade * mercado_fechamento.preco_medio
    fechamento = checar_fechamento_short_sombra(
        modelo=modelo, moeda=moeda, valor_usd=existente,
        posicao_existente_usd=existente,
        preco_decisao_usd=mercado_fechamento.preco_medio,
        preco_mid_usd=mercado_fechamento.preco_medio, caixa_usd=caixa,
        exposicao_short_usd=existente, kill_switch=kill_switch,
        config=config)
    if not fechamento["ok"]:
        return {"estado": "fechamento_recusado", "etapa": "limites",
                "motivos": fechamento["motivos"], "caixa_usd": caixa,
                "posicao": posicao, "funding": lancamentos,
                "pnl_usd": None, "simulado": True}
    recompra = IntencaoOrdem(
        id_cliente="sombra-short-fechamento", moeda=moeda, lado="comprar",
        valor_usd=existente, preco_referencia=mercado_fechamento.preco_medio,
        tipo="short", modelo=modelo, reduzir_apenas=True,
        quantidade_alvo=quantidade, motivo="ensaio mock: recompra",
        emitida_em=agora_fechamento,
        valida_ate=validade_de(agora_fechamento))
    volta = executar(recompra, mercado_fechamento, config=config)
    if volta.status not in (PREENCHIDA, PARCIAL):
        return {"estado": "fechamento_recusado", "etapa": "venue",
                "motivos": [volta.motivo], "caixa_usd": caixa,
                "posicao": posicao, "funding": lancamentos,
                "pnl_usd": None, "simulado": True}
    # The dust trap: a buy-back's faithful price sits above the mid,
    # so the notional-based venue returns less than the position.
    # The order was for a QUANTITY; book it exactly at that price,
    # partial only when depth really capped the venue.
    if mercado_fechamento.profundidade_usd is not None \
            and mercado_fechamento.profundidade_usd < existente:
        fechada = min(quantidade, volta.quantidade)
    else:
        fechada = quantidade
    custo = round(fechada * volta.preco_executado, 2)
    taxa = round(fechada * volta.preco_executado
                 * config.taxa_futures_pct + config.gas_usd, 2)
    caixa = round(caixa - custo - taxa, 4)
    restante = quantidade - fechada
    return {
        "estado": "fechado" if restante <= 0 else "fechado_parcial",
        "caixa_usd": caixa,
        "pnl_usd": (round(caixa - config.capital_inicial, 4)
                    if restante <= 0 else None),
        "posicao": (None if restante <= 0 else
                    {**posicao, "quantidade": restante}),
        "abertura": posicao, "funding": lancamentos,
        "funding_total_usd": round(
            sum(f["valor_usd"] for f in lancamentos), 4),
        "fechamento": {"quantidade": fechada,
                       "preco_executado": volta.preco_executado,
                       "custo_usd": custo, "taxa_usd": taxa,
                       "avisos": fechamento["avisos"]},
        "simulado": True,
        "rotulo": "ensaio mock; precos sinteticos; nada provado",
    }
