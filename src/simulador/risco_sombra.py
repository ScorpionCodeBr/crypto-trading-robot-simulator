"""Risk in shadow mode: records what it WOULD have done, changes nothing.

The live theses are pre-registered and their sample is running
(PORTAO.md). Bolting a kill-switch onto the live cycle today would
change the thing being measured. So every limit here is evaluated in
shadow: pure functions over value history and positions, returning
events ("the shadow would have halted here") and a separate shadow
state. Nothing here mutates a wallet, a decision or a file — a test
proves the inputs come out byte-identical. Turning any of this on
live is a dated decision by the owner, never a side effect.

Limits, and why these numbers (ours, calibrated 2026-12-17 on the five
recorded 121-day snapshots, live engine: control thesis worst day
-4.63%, worst drawdown 14.57%; buy-and-hold worst day -15.43%,
drawdown up to 43.25% — auxiliary past data, not evidence):

- **Daily loss limit 6% of wallet value in 24h** — beyond the control
  thesis's worst observed day (-4.63%) so it does not fire on ordinary
  bad days, and well before the live governor's 10%/24h buy pause, so
  the shadow answers "would an earlier brake have mattered?".
  Shadow action: no new entries for the rest of the UTC day; exits and
  stops always run. Re-arms automatically next UTC day.
- **Kill-switch at 18% drawdown from the all-time peak** — above the
  worst thesis drawdown observed (14.57%) and above the design
  envelope of the stops themselves (<=80% exposed x 15% stop ~= 12%
  if every stop fired at its price; 18% means gaps or a bug ate the
  stops). Shadow action: close everything, halt. Cancelling orders is
  not closing positions, so the shadow says "close", explicitly.
- **Re-arm rule (the part most kill-switches forget)**: a kill never
  re-arms itself. It needs (a) a recorded human decision id, (b) at
  least 7 days halted, and (c) drawdown back under 10% OR a new thesis
  version. All three checked in code; a missing one keeps it dead.

Diagnostics that inform the NEXT pre-registered thesis, never retune
the current one: aggregate exposure across models (11 wallets holding
the same coin is one bet wearing 11 hats), return correlation and
effective number of bets, close-to-close volatility and a pseudo-ATR
(true ATR needs highs/lows we do not record — labelled, not faked),
and fractional Kelly as a capped diagnostic only: no measured edge,
no Kelly; never an autopilot.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .data import SeriePrecos
from .validacao import ROTULO_AUXILIAR


@dataclass(frozen=True)
class ParametrosRiscoSombra:
    limite_perda_dia_pct: float = 0.06       # see module docstring
    kill_drawdown_pct: float = 0.18
    religar_min_dias: int = 7
    religar_drawdown_max_pct: float = 0.10
    # Aggregate exposure flags: a coin held by >=6 of 11 models, or
    # whose summed notional passes 30% of ONE wallet's capital, is a
    # concentration worth naming (each wallet alone caps at 4-8%).
    concentracao_min_modelos: int = 6
    concentracao_notional_pct_capital: float = 0.30
    kelly_fracao: float = 0.25               # quarter Kelly, diagnostic
    kelly_min_trades: int = 30               # same floor as the gate


PARAMETROS_RISCO = ParametrosRiscoSombra()


def estado_sombra_inicial() -> dict:
    return {"modo": "normal", "morto_desde": None, "pausado_ate": None,
            "eventos": []}


def _evento(tipo: str, quando: datetime, detalhe: str, **dados) -> dict:
    return {"tipo": tipo, "quando": quando.isoformat(), "sombra": True,
            "detalhe": detalhe, **dados}


def avaliar_risco_sombra(pontos: list[tuple[datetime, float]],
                         valor_atual: float, agora: datetime,
                         estado: dict | None = None,
                         params: ParametrosRiscoSombra = PARAMETROS_RISCO
                         ) -> dict:
    """Evaluate the shadow limits for one wallet at one instant.

    ``pontos`` are (when, total value) snapshots, as the live governor
    takes them. Returns the NEW shadow state (the input is not mutated),
    the events fired now, and the measured numbers. Missing history
    triggers nothing and says so — no invented drawdown.
    """
    estado = dict(estado or estado_sombra_inicial())
    estado["eventos"] = list(estado.get("eventos", []))
    eventos: list[dict] = []
    historico = [v for q, v in pontos if q <= agora]
    if not historico or valor_atual <= 0:
        return {"estado": estado, "eventos": eventos,
                "drawdown_pico_pct": None, "perda_24h_pct": None,
                "leitura": "no history: shadow measures nothing, fires nothing",
                "rotulo": ROTULO_AUXILIAR}
    pico = max(max(historico), valor_atual)
    dd = (pico - valor_atual) / pico
    janela = [v for q, v in pontos if agora - timedelta(hours=24) <= q <= agora]
    perda_24h = None
    if janela:
        referencia = max(janela)
        perda_24h = (referencia - valor_atual) / referencia if referencia else None

    if estado["modo"] == "pausado_dia" and estado.get("pausado_ate"):
        if agora >= datetime.fromisoformat(estado["pausado_ate"]):
            estado.update(modo="normal", pausado_ate=None)
            eventos.append(_evento(
                "sombra_religou_dia", agora,
                "daily shadow pause expired at the UTC day boundary"))

    if estado["modo"] != "morto" and dd >= params.kill_drawdown_pct:
        estado.update(modo="morto", morto_desde=agora.isoformat(),
                      pausado_ate=None)
        eventos.append(_evento(
            "sombra_kill_switch", agora,
            f"SHADOW kill-switch: drawdown {dd:.1%} from peak >= "
            f"{params.kill_drawdown_pct:.0%}; would CLOSE every position "
            "(not merely cancel orders) and halt until the re-arm rule "
            "is met. Live wallet untouched.",
            drawdown_pct=round(dd * 100, 2), pico=round(pico, 2),
            valor=round(valor_atual, 2)))
    elif (estado["modo"] == "normal" and perda_24h is not None
          and perda_24h >= params.limite_perda_dia_pct):
        fim_do_dia = (agora + timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0)
        estado.update(modo="pausado_dia", pausado_ate=fim_do_dia.isoformat())
        eventos.append(_evento(
            "sombra_limite_diario", agora,
            f"SHADOW daily loss limit: -{perda_24h:.1%} in 24h >= "
            f"{params.limite_perda_dia_pct:.0%}; would block NEW entries "
            "until the next UTC day (exits/stops always run). "
            "Live wallet untouched.",
            perda_24h_pct=round(perda_24h * 100, 2),
            pausado_ate=fim_do_dia.isoformat()))
    estado["eventos"].extend(eventos)
    return {"estado": estado, "eventos": eventos,
            "drawdown_pico_pct": round(dd * 100, 2),
            "perda_24h_pct": (round(perda_24h * 100, 2)
                              if perda_24h is not None else None),
            "modo": estado["modo"], "rotulo": ROTULO_AUXILIAR}


def religar_sombra(estado: dict, agora: datetime, drawdown_atual_pct: float,
                   decisao_registrada: str = "", nova_versao_tese: bool = False,
                   params: ParametrosRiscoSombra = PARAMETROS_RISCO) -> dict:
    """The re-arm rule. All conditions, or it stays dead (docstring)."""
    if estado.get("modo") != "morto":
        return {"religou": False, "estado": estado,
                "motivo": "shadow is not halted; nothing to re-arm"}
    faltas = []
    if not decisao_registrada.strip():
        faltas.append("no recorded human decision id")
    morto_desde = datetime.fromisoformat(estado["morto_desde"])
    dias = (agora - morto_desde).total_seconds() / 86400
    if dias < params.religar_min_dias:
        faltas.append(f"halted {dias:.1f}d < {params.religar_min_dias}d minimum")
    if (drawdown_atual_pct / 100 >= params.religar_drawdown_max_pct
            and not nova_versao_tese):
        faltas.append(
            f"drawdown {drawdown_atual_pct:.1f}% still >= "
            f"{params.religar_drawdown_max_pct:.0%} and no new thesis version")
    if faltas:
        return {"religou": False, "estado": estado,
                "motivo": "stays halted: " + "; ".join(faltas)}
    novo = dict(estado)
    novo.update(modo="normal", morto_desde=None, pausado_ate=None)
    novo["eventos"] = list(estado.get("eventos", [])) + [_evento(
        "sombra_religou", agora,
        f"shadow re-armed under recorded decision {decisao_registrada!r} "
        f"after {dias:.1f} days")]
    return {"religou": True, "estado": novo,
            "motivo": "decision recorded, minimum halt served, "
                      "drawdown/version condition met"}


def reproduzir_sombra(pontos: list[tuple[datetime, float]],
                      params: ParametrosRiscoSombra = PARAMETROS_RISCO) -> dict:
    """Replay a value history through the shadow: when WOULD it have acted?

    A kill stays killed for the rest of the replay (re-arming needs a
    human decision that history does not contain) — so later events
    after a kill are correctly absent, and the report says why.
    """
    ordenados = sorted(pontos)
    estado = estado_sombra_inicial()
    # Linear replay (2026-12-18, SPEED.md): handing avaliar_risco_sombra
    # the whole prefix at every point rescanned the history twice per
    # point -- quadratic in an hourly record. That function reads
    # exactly two things from the prefix: the all-time maximum up to
    # now, and the values inside the last 24h. So the peak point plus
    # the 24h window is the same input in everything it can observe
    # (a duplicated peak inside the window changes no max), and the
    # same single engine still judges every point -- no forked rule.
    # Equivalence against the whole-prefix replay is test-checked.
    pico = None
    inicio_janela = 0
    for i, (quando, valor) in enumerate(ordenados):
        if pico is None or valor > pico[1]:
            pico = (quando, valor)
        while ordenados[inicio_janela][0] < quando - timedelta(hours=24):
            inicio_janela += 1
        r = avaliar_risco_sombra(
            [pico, *ordenados[inicio_janela:i + 1]],
            valor, quando, estado, params)
        estado = r["estado"]
    return {"eventos": estado["eventos"], "modo_final": estado["modo"],
            "pontos": len(ordenados),
            "leitura": ("shadow replay only: the live wallet did whatever "
                        "it did; a kill here never re-arms inside a replay"),
            "rotulo": ROTULO_AUXILIAR, "evidencia_p1": False}


# ---------------------------------------------------------------- diagnostics

def exposicao_agregada(carteiras: dict[str, dict[str, float]],
                       capital_por_carteira: float = 10_000.0,
                       params: ParametrosRiscoSombra = PARAMETROS_RISCO) -> dict:
    """Aggregate exposure across models.

    ``carteiras``: ``{modelo: {moeda: signed US$ value}}`` (negative =
    short). Eleven separate wallets can still be one correlated bet;
    this names the coins where they pile up, plus gross/net and the
    concentration (HHI / effective coins) of the aggregate.
    """
    por_moeda: dict[str, dict] = {}
    for modelo, posicoes in carteiras.items():
        for moeda, valor in posicoes.items():
            if not valor:
                continue
            x = por_moeda.setdefault(moeda, {"liquido_usd": 0.0,
                                             "bruto_usd": 0.0, "modelos": []})
            x["liquido_usd"] += valor
            x["bruto_usd"] += abs(valor)
            x["modelos"].append(modelo)
    bruto_total = sum(x["bruto_usd"] for x in por_moeda.values())
    alertas = []
    for moeda, x in por_moeda.items():
        x["liquido_usd"] = round(x["liquido_usd"], 2)
        x["bruto_usd"] = round(x["bruto_usd"], 2)
        x["num_modelos"] = len(x["modelos"])
        x["bruto_sobre_capital_pct"] = round(
            x["bruto_usd"] / capital_por_carteira * 100, 2)
        if (x["num_modelos"] >= params.concentracao_min_modelos
                or x["bruto_usd"] >= params.concentracao_notional_pct_capital
                * capital_por_carteira):
            alertas.append(
                f"{moeda}: {x['num_modelos']} models, gross "
                f"US$ {x['bruto_usd']:.2f} "
                f"({x['bruto_sobre_capital_pct']:.1f}% of one wallet) — "
                "one bet wearing several hats")
    hhi = (sum((x["bruto_usd"] / bruto_total) ** 2 for x in por_moeda.values())
           if bruto_total else None)
    return {"por_moeda": por_moeda, "modelos": len(carteiras),
            "bruto_total_usd": round(bruto_total, 2),
            "liquido_total_usd": round(
                sum(x["liquido_usd"] for x in por_moeda.values()), 2),
            "hhi": round(hhi, 4) if hhi else None,
            "moedas_efetivas": round(1 / hhi, 2) if hhi else None,
            "alertas_concentracao": alertas,
            "rotulo": ROTULO_AUXILIAR, "evidencia_p1": False}


def _retornos(precos: list[float]) -> list[float]:
    return [(precos[i] - precos[i - 1]) / precos[i - 1]
            for i in range(1, len(precos)) if precos[i - 1]]


def correlacao_e_volatilidade(series: list[SeriePrecos],
                               janela_dias: int = 30) -> dict:
    """Mean pairwise return correlation, effective bets, volatility.

    Pseudo-ATR warning: we record closes only, so the true range is
    unknowable; ``pseudo_atr`` is the mean absolute close-to-close move
    and UNDERSTATES intra-day range. It is a diagnostic, not a stop
    input, until highs/lows are recorded.
    """
    rets = {s.moeda: _retornos(s.precos[-(janela_dias + 1):]) for s in series}
    rets = {m: r for m, r in rets.items() if len(r) >= 5}
    moedas = sorted(rets)
    pares = []
    for i, a in enumerate(moedas):
        for b in moedas[i + 1:]:
            n = min(len(rets[a]), len(rets[b]))
            x, y = rets[a][-n:], rets[b][-n:]
            if statistics.pstdev(x) and statistics.pstdev(y):
                pares.append(statistics.correlation(x, y))
    media = statistics.mean(pares) if pares else None
    n = len(moedas)
    # Effective independent bets for equal weights and mean correlation
    # rho: n / (1 + (n-1)*rho). rho=1 -> 1 bet; rho=0 -> n bets.
    efetivas = None
    if media is not None and n:
        denominador = 1 + (n - 1) * max(media, 0.0)
        efetivas = round(n / denominador, 2)
    por_moeda = {}
    for s in series:
        r = rets.get(s.moeda)
        if not r:
            continue
        movimentos = [abs(s.precos[i] - s.precos[i - 1])
                      for i in range(max(1, len(s.precos) - janela_dias),
                                     len(s.precos))]
        por_moeda[s.moeda] = {
            "vol_diaria_pct": round(statistics.pstdev(r) * 100, 2),
            "vol_anualizada_pct": round(statistics.pstdev(r)
                                        * math.sqrt(365) * 100, 1),
            "pseudo_atr_usd": round(statistics.mean(movimentos), 6),
            "pseudo_atr_pct_preco": (round(statistics.mean(movimentos)
                                           / s.precos[-1] * 100, 2)
                                     if s.precos[-1] else None),
        }
    return {"janela_dias": janela_dias, "moedas": n,
            "correlacao_media": round(media, 3) if media is not None else None,
            "apostas_efetivas": efetivas, "por_moeda": por_moeda,
            "limites": ("closes only: pseudo-ATR understates true range; "
                        "correlation in calm windows understates crash "
                        "correlation, when it matters"),
            "rotulo": ROTULO_AUXILIAR, "evidencia_p1": False}


def kelly_diagnostico(retornos_fechados: list[float],
                      teto_pct: float = 0.04,
                      params: ParametrosRiscoSombra = PARAMETROS_RISCO) -> dict:
    """Quarter-Kelly as a CAPPED DIAGNOSTIC — never an autopilot.

    Win probability enters at its Wilson 95% LOWER bound (the point
    estimate of the same sample that chose the thesis is how overfit
    sizing happens), the result is quartered, floored at 0 and capped
    at the live slice (``teto_pct``). Below 30 closed trades, or with
    no wins/losses to define the payoff, it refuses: no measured edge,
    no Kelly. ``aplicavel`` is always False here by design.
    """
    n = len(retornos_fechados)
    base = {"trades_fechados": n, "aplicavel": False,
            "rotulo": ROTULO_AUXILIAR, "evidencia_p1": False}
    ganhos = [r for r in retornos_fechados if r > 0]
    perdas = [r for r in retornos_fechados if r < 0]
    if n < params.kelly_min_trades or not ganhos or not perdas:
        return {**base, "kelly_diagnostico_pct": None,
                "leitura": (f"REFUSED: {n} closed trades (floor "
                            f"{params.kelly_min_trades}), {len(ganhos)} wins / "
                            f"{len(perdas)} losses — no measured edge, no Kelly")}
    p = len(ganhos) / n
    z = 1.96
    denominador = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / denominador
    margem = (z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
              / denominador)
    p_baixo = max(0.0, centro - margem)
    b = statistics.mean(ganhos) / abs(statistics.mean(perdas))
    cheio = (p_baixo * b - (1 - p_baixo)) / b if b else 0.0
    fracao = min(teto_pct, max(0.0, params.kelly_fracao * cheio))
    return {**base,
            "win_rate_pct": round(p * 100, 1),
            "win_rate_wilson_inferior_pct": round(p_baixo * 100, 1),
            "payoff_b": round(b, 3),
            "kelly_cheio_sobre_p_baixo_pct": round(cheio * 100, 2),
            "kelly_diagnostico_pct": round(fracao * 100, 2),
            "teto_pct": teto_pct * 100,
            "leitura": ("quarter Kelly on the Wilson lower bound, capped at "
                        "the live slice; ignores correlation, gaps and fat "
                        "tails. Diagnostic only — sizing changes need a "
                        "pre-registered thesis version")}


def beta_e_estresse(series: list[SeriePrecos], posicoes_usd: dict[str, float],
                    caixa_usd: float, referencia: str = "bitcoin",
                    janela_dias: int = 30,
                    choques_pct=(-10.0, -30.0, -50.0)) -> dict:
    """Beta to the reference coin and correlated-shock stress (S18).

    Added at the 2026-12-17 integration, because the slice criterion
    named beta and stress and correlation alone does not answer either
    question. Beta is the ordinary-least-squares slope of each coin's
    daily returns on the reference coin's, over the same closes the
    correlation diagnostic uses; a coin with too little history or a
    flat reference gets ``None``, never an invented 1.0.

    Stress is deliberately crude and labelled so: the reference falls
    by the shock, every held coin falls by beta x shock (floored at
    -100%), cash is untouched, and stops are assumed NOT to save us --
    the question is what a gap through every stop costs, because that
    is the scenario the shadow kill switch exists for. A held coin
    without a measurable beta is shocked at beta 1.0 and named, so the
    stress never quietly assumes it is safe. Past-window betas
    understate crash co-movement; read the -50% line as a floor on the
    damage, not a prediction. Diagnostic only, never P1 evidence.
    """
    rets = {s.moeda: _retornos(s.precos[-(janela_dias + 1):]) for s in series}
    ref = rets.get(referencia) or []
    betas: dict[str, float | None] = {}
    for moeda, r in rets.items():
        n = min(len(r), len(ref))
        if n < 5:
            betas[moeda] = None
            continue
        x, y = ref[-n:], r[-n:]
        variancia = statistics.pvariance(x)
        if not variancia:
            betas[moeda] = None
            continue
        mx, my = statistics.mean(x), statistics.mean(y)
        covariancia = statistics.mean([(a - mx) * (b - my)
                                       for a, b in zip(x, y, strict=True)])
        betas[moeda] = round(covariancia / variancia, 3)
    total = caixa_usd + sum(posicoes_usd.values())
    sem_beta = sorted(m for m in posicoes_usd if betas.get(m) is None)
    cenarios = {}
    for choque in choques_pct:
        valor = caixa_usd
        for moeda, usd in posicoes_usd.items():
            beta = betas.get(moeda)
            queda = max(-100.0, (1.0 if beta is None else beta) * choque)
            valor += usd * (1 + queda / 100.0)
        cenarios[f"choque_{choque:g}pct"] = {
            "valor_usd": round(valor, 2),
            "variacao_pct": (round(100.0 * (valor / total - 1), 2)
                             if total else None)}
    return {"referencia": referencia, "janela_dias": janela_dias,
            "betas": betas, "sem_beta_chocadas_a_1": sem_beta,
            "valor_atual_usd": round(total, 2), "cenarios": cenarios,
            "limites": ("stops assumed gapped through; past-window beta "
                        "understates crash correlation; cash assumed at "
                        "par (a stablecoin depeg is the data breakers' "
                        "scenario, not this one)"),
            "rotulo": ROTULO_AUXILIAR, "evidencia_p1": False}
