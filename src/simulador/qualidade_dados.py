"""Data circuit breakers: never trade blind (2026-12-17, shadow first).

The live cycle trusts whatever the public source returned: a stale
price, an absurd jump, a NaN or a skewed clock would flow straight
into scores, stops and valuation. This module judges each series
BEFORE any decision and says, per coin and for the whole cycle, what
may be traded, what is quarantined and what is refused — always with
a written reason (a silent pause is a failure mode of its own).

Design choices that matter more than the thresholds:

- A big jump is not automatically bad data. Crypto really moves 30%
  in a day, and a breaker that simply blocks it would also block the
  stop-loss exactly when it is needed. So an unconfirmed jump puts
  the coin in QUARANTINE (no trade on that coin this cycle, loud
  alert); the same jump confirmed by a second source within tolerance
  is released with an alert. Bad data and a real crash look identical
  from one source — the second source is what tells them apart.
- NaN/inf/zero/negative, an empty series or a price from the future
  are refused outright: no interpretation makes them tradable.
- Systemic failure fails closed: if more than a declared fraction of
  the coins are unusable, the whole cycle pauses (the source is
  broken, not the market).
- Unknown age is reported as unknown. `SeriePrecos` carries no
  timestamps today, so staleness can only be judged when the caller
  supplies them; absent timestamps produce an alert, never a silent
  pass. Wiring real timestamps is the activation step (EXECUCAO_FIEL.md).

Mode: "sombra" (default) records exactly what WOULD have been blocked
and blocks nothing — the running P1 sample keeps its registered
behaviour. "ativo" blocks. Turning it active changes which cycles
trade, so it is a dated decision for a new sample, except that
NaN/zero refusal is a bug fix in any sample. Thresholds below are
pre-registered defaults with reasons, not tuned on results.
Fictitious money only; no provider name or endpoint.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

OK = "ok"
QUARENTENA = "quarentena"   # this coin does not trade this cycle
RECUSADA = "recusada"       # unusable data, no interpretation saves it


@dataclass(frozen=True)
class LimiaresQualidade:
    # Live price vs last closed close. 35%: beyond a normal violent
    # day for the tracked large coins, well below a decimal-point or
    # wrong-symbol error (usually 10x). Quarantine, not refusal.
    salto_maximo_pct: float = 0.35
    # Closed close vs previous closed close (a corrupt history point
    # poisons every score built on it).
    salto_historico_maximo_pct: float = 0.60
    # Two sources disagreeing by more than this: one of them is wrong
    # or stale. 3% is far above normal cross-source spread on liquid
    # coins and far below the jump threshold.
    divergencia_maxima_pct: float = 0.03
    # Hourly cycle: a live price older than 2 cycles is not "current".
    idade_maxima_preco_s: float = 7_200.0
    # The last closed daily close may legitimately be ~24h old; 48h
    # means a day went missing.
    idade_maxima_fechamento_s: float = 172_800.0
    tolerancia_futuro_s: float = 300.0     # small clock noise, not time travel
    # Local clock vs source clock. Hourly decisions tolerate seconds;
    # minutes mean candle boundaries are being misread.
    desvio_relogio_alerta_s: float = 30.0
    desvio_relogio_pausa_s: float = 600.0
    # Cash stablecoin: |price - 1| beyond this pauses new entries
    # (the wallet treats cash as exactly US$ 1 by definition).
    depeg_maximo_pct: float = 0.02
    # More than this fraction of coins unusable = broken source.
    fracao_falha_sistemica: float = 0.34
    fechamentos_minimos: int = 8           # score needs 7d momentum + margin
    # Identical closes this many days running on a volatile coin is a
    # frozen feed until proven otherwise (alert only: it can happen
    # to a truly illiquid coin, which is itself worth knowing).
    dias_congelado_alerta: int = 4


@dataclass
class QualidadeMoeda:
    moeda: str
    estado: str = OK
    motivos: list[str] = field(default_factory=list)
    alertas: list[str] = field(default_factory=list)

    @property
    def negociavel(self) -> bool:
        return self.estado == OK

    def _piorar(self, estado: str, motivo: str) -> None:
        ordem = {OK: 0, QUARENTENA: 1, RECUSADA: 2}
        if ordem[estado] > ordem[self.estado]:
            self.estado = estado
        self.motivos.append(motivo)


@dataclass
class QualidadeCiclo:
    modo: str
    por_moeda: dict[str, QualidadeMoeda]
    pausar_ciclo: bool = False
    pausar_entradas: bool = False
    motivos_ciclo: list[str] = field(default_factory=list)

    @property
    def bloqueia(self) -> bool:
        """Shadow mode never blocks; it only records."""
        return self.modo == "ativo"

    def negociavel(self, moeda: str) -> bool:
        if not self.bloqueia:
            return True
        if self.pausar_ciclo:
            return False
        q = self.por_moeda.get(moeda)
        return bool(q and q.negociavel)

    def linhas_log(self) -> list[dict]:
        """Flat, CSV/JSON-ready rows — every pause leaves a trace."""
        linhas = [{
            "moeda": q.moeda, "estado": q.estado, "modo": self.modo,
            "bloqueou": self.bloqueia and not q.negociavel,
            "motivos": "; ".join(q.motivos),
            "alertas": "; ".join(q.alertas),
        } for q in self.por_moeda.values()]
        if self.motivos_ciclo:
            linhas.append({
                "moeda": "_ciclo", "estado": ("pausado" if self.pausar_ciclo
                                              else "entradas_pausadas"
                                              if self.pausar_entradas else OK),
                "modo": self.modo,
                "bloqueou": self.bloqueia and (self.pausar_ciclo
                                               or self.pausar_entradas),
                "motivos": "; ".join(self.motivos_ciclo), "alertas": ""})
        return linhas


def _valido(x) -> bool:
    # True was a valid US$ 1.00 close here and a 400-digit integer
    # crashed math.isfinite (2026-12-18): the breaker itself must
    # never be the crash, nor wave a boolean through as a market.
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    try:
        return math.isfinite(x) and x > 0
    except OverflowError:
        return False


def avaliar_moeda(serie, limiares: LimiaresQualidade = LimiaresQualidade(),
                  agora: datetime | None = None,
                  preco_outra_fonte: float | None = None,
                  preco_atual_em: datetime | None = None,
                  ultimo_fechamento_em: datetime | None = None
                  ) -> QualidadeMoeda:
    """Judge one `SeriePrecos` (duck-typed: moeda/precos/preco_atual)."""
    q = QualidadeMoeda(moeda=serie.moeda)
    agora = agora or datetime.now(timezone.utc)
    precos = list(serie.precos or [])

    if len(precos) < limiares.fechamentos_minimos:
        q._piorar(RECUSADA, f"apenas {len(precos)} fechamentos "
                            f"(minimo {limiares.fechamentos_minimos})")
        return q
    ruins = [p for p in precos if not _valido(p)]
    if ruins:
        q._piorar(RECUSADA, f"{len(ruins)} fechamento(s) NaN/inf/zero/"
                            "negativo: historico inutilizavel")
        return q
    atual = serie.preco_atual
    if atual is not None and not _valido(atual):
        q._piorar(RECUSADA, f"preco atual invalido ({atual!r})")
        return q
    preco = atual if atual is not None else precos[-1]

    if (len(precos) >= limiares.dias_congelado_alerta
            and len(set(precos[-limiares.dias_congelado_alerta:])) == 1):
        q.alertas.append(f"fechamento identico ha "
                         f"{limiares.dias_congelado_alerta} dias: feed "
                         "congelado ou moeda sem negociacao")

    # Cross-source agreement is computed first: it is what can release
    # a jump from quarantine.
    confirmada = None
    if preco_outra_fonte is not None:
        if not _valido(preco_outra_fonte):
            q.alertas.append("segunda fonte devolveu preco invalido")
        else:
            divergencia = abs(preco / preco_outra_fonte - 1.0)
            confirmada = divergencia <= limiares.divergencia_maxima_pct
            if not confirmada:
                q._piorar(QUARENTENA,
                          f"fontes divergem {divergencia:.2%} (maximo "
                          f"{limiares.divergencia_maxima_pct:.0%}): uma "
                          "delas esta errada ou velha")

    # History: a spike that immediately reverts is a corrupt point; a
    # jump the following closes CONFIRM is a real crash already in the
    # record. Quarantining the second would ban a coin for a month for
    # having crashed once -- the breaker would become the damage.
    for i in range(1, len(precos)):
        variacao = precos[i] / precos[i - 1] - 1.0
        if abs(variacao) <= limiares.salto_historico_maximo_pct:
            continue
        if i == len(precos) - 1:
            if not confirmada:
                q._piorar(QUARENTENA,
                          f"ultimo fechamento saltou {variacao:+.1%} sem "
                          "fechamento seguinte nem segunda fonte que o "
                          "confirme")
        elif abs(precos[i + 1] / precos[i - 1] - 1.0) < 0.20:
            q._piorar(QUARENTENA,
                      f"pico de {variacao:+.1%} revertido no fechamento "
                      "seguinte: ponto corrompido envenena o score")
        else:
            q.alertas.append(f"salto historico de {variacao:+.1%} "
                             "sustentado pelos fechamentos seguintes "
                             "(crash real, nao dado ruim)")
        break

    salto = preco / precos[-1] - 1.0
    if abs(salto) > limiares.salto_maximo_pct:
        if confirmada:
            q.alertas.append(
                f"salto real de {salto:+.1%} confirmado pela segunda "
                "fonte: liberado (bloquear aqui bloquearia o stop)")
        else:
            q._piorar(QUARENTENA,
                      f"salto de {salto:+.1%} vs ultimo fechamento sem "
                      "confirmacao de segunda fonte: dado ruim e crash "
                      "real sao iguais vistos de uma fonte so")

    if preco_atual_em is None and ultimo_fechamento_em is None:
        q.alertas.append("idade do preco desconhecida (serie sem "
                         "timestamps): staleness nao verificada")
    for rotulo, quando, maxima in (
            ("preco atual", preco_atual_em, limiares.idade_maxima_preco_s),
            ("ultimo fechamento", ultimo_fechamento_em,
             limiares.idade_maxima_fechamento_s)):
        if quando is None:
            continue
        idade = (agora - quando).total_seconds()
        if idade < -limiares.tolerancia_futuro_s:
            q._piorar(RECUSADA, f"{rotulo} {-idade:.0f}s no futuro: "
                                "relogio ou timestamp errado")
        elif idade > maxima:
            q._piorar(QUARENTENA, f"{rotulo} velho: {idade / 3600:.1f}h "
                                  f"(maximo {maxima / 3600:.0f}h)")
    return q


def avaliar_ciclo(series, modo: str = "sombra",
                  limiares: LimiaresQualidade = LimiaresQualidade(),
                  agora: datetime | None = None,
                  precos_outra_fonte: dict | None = None,
                  timestamps: dict | None = None,
                  relogio_fonte: datetime | None = None,
                  preco_stablecoin: float | None = None) -> QualidadeCiclo:
    """Judge a whole cycle. `timestamps[moeda] = (preco_atual_em,
    ultimo_fechamento_em)`. Default mode is shadow: record, never block."""
    if modo not in ("sombra", "ativo"):
        raise ValueError(f"modo invalido: {modo!r} (sombra|ativo)")
    agora = agora or datetime.now(timezone.utc)
    outras = precos_outra_fonte or {}
    carimbos = timestamps or {}
    por_moeda = {}
    for serie in series:
        if serie.moeda in por_moeda:
            # A second series for one coin used to overwrite the
            # first: corrupt-then-good read as simply good, and the
            # systemic-failure denominator shrank (2026-12-18).
            # Ambiguous is refused, whichever copy was healthy.
            q = por_moeda[serie.moeda]
            q._piorar(RECUSADA, "serie duplicada da mesma moeda no "
                                "ciclo: dado ambiguo, recusado")
            continue
        atual_em, fechamento_em = carimbos.get(serie.moeda, (None, None))
        por_moeda[serie.moeda] = avaliar_moeda(
            serie, limiares, agora=agora,
            preco_outra_fonte=outras.get(serie.moeda),
            preco_atual_em=atual_em, ultimo_fechamento_em=fechamento_em)
    ciclo = QualidadeCiclo(modo=modo, por_moeda=por_moeda)

    if not por_moeda:
        ciclo.pausar_ciclo = True
        ciclo.motivos_ciclo.append("nenhuma serie: ciclo nao opera cego")
        return ciclo
    inutilizaveis = [q for q in por_moeda.values() if not q.negociavel]
    if len(inutilizaveis) / len(por_moeda) > limiares.fracao_falha_sistemica:
        ciclo.pausar_ciclo = True
        ciclo.motivos_ciclo.append(
            f"{len(inutilizaveis)}/{len(por_moeda)} moedas inutilizaveis "
            f"(> {limiares.fracao_falha_sistemica:.0%}): fonte quebrada, "
            "nao o mercado — ciclo inteiro pausado (fail-closed)")

    if relogio_fonte is not None:
        desvio = abs((agora - relogio_fonte).total_seconds())
        if desvio > limiares.desvio_relogio_pausa_s:
            ciclo.pausar_ciclo = True
            ciclo.motivos_ciclo.append(
                f"relogio local desvia {desvio:.0f}s da fonte: fronteiras "
                "de candle nao sao confiaveis, ciclo pausado")
        elif desvio > limiares.desvio_relogio_alerta_s:
            ciclo.motivos_ciclo.append(
                f"alerta: relogio local desvia {desvio:.0f}s da fonte")

    if preco_stablecoin is not None:
        if not _valido(preco_stablecoin):
            ciclo.pausar_entradas = True
            ciclo.motivos_ciclo.append("preco da stablecoin de caixa invalido")
        elif abs(preco_stablecoin - 1.0) > limiares.depeg_maximo_pct:
            ciclo.pausar_entradas = True
            ciclo.motivos_ciclo.append(
                f"stablecoin de caixa a US$ {preco_stablecoin:.4f} "
                f"(depeg > {limiares.depeg_maximo_pct:.0%}): entradas "
                "pausadas, caixa nao vale US$ 1 por definicao agora")
    return ciclo
