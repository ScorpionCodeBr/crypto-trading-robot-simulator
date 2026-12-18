"""Mechanical funding-evidence collector for gate P0.3 (see PORTAO.md).

`config.funding_verificado` may only flip after a funding source is
verified applied every cycle for >= 7 consecutive days. This module
counts that streak from the committed record (`state/historico.csv`
funding rows + `state/evolucao.csv` cycle timestamps), so the verdict
is computed, never asserted from memory or from a commit date.

Definitions (fixed here, before the streak completes; conservative):
- A recorded cycle is a timestamp in `evolucao.csv`.
- A cycle is COVERED only if the source was exercised and answered
  that cycle, with no "Funding not calculated" row. Since the
  2026-12-17 fix (funding_liquidado.py) every cycle records the
  rate fetched for EVERY shortable coin in
  `state/funding_observacoes.csv`, short or no short, and cycles
  from the first observation on count only with all four coins ok.
  Earlier cycles keep the original rule (at least one applied
  funding row naming its source) — the old rule alone was a
  deadlock: funding rows need an open short and new shorts are
  suspended until verification, so the last short closing before
  day 7 would have frozen the streak forever.
- Settled-data coverage (`state/funding_liquidado.csv`, backfill
  included) is reported SEPARATELY: complete UTC days of real
  settled rates prove the data exists and let the zero-charged
  period be re-measured, but importing history is not applying a
  source live, so it never advances the 7-day live clock.
- The current streak is the run of covered cycles ending at the
  latest recorded cycle, with no gap over MAX_GAP_HORAS between
  consecutive cycles. A missing/uncovered cycle or a long silence
  breaks the streak; silence cannot inflate it.
- Streak length is whole 24h periods between the first and the
  latest cycle of the streak. Eligibility (>= 7 days) is reported
  only: this collector never flips `funding_verificado` and never
  authorises new shorts by itself — that remains a dated decision
  recorded in PORTAO.md.

Missing files yield missing evidence (eligible=False). Malformed
timestamps raise: corrupt evidence must fail loudly. Paper only.
"""
from __future__ import annotations

import csv
import math
from datetime import datetime, timedelta
from pathlib import Path

DIAS_VERIFICACAO = 7
MAX_GAP_HORAS = 2.0


def _parse_quando(texto: str) -> datetime:
    quando = datetime.fromisoformat(texto)
    if quando.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {texto!r}")
    return quando


def _fonte_aplicada(motivo: str) -> str | None:
    """Source named by an applied funding row, else None."""
    if "not calculated" in motivo:
        return None
    if "source: okx" in motivo:
        return "okx"
    if "source: binance" in motivo:
        return "binance"
    return None


def coletar_evidencia_funding(state_dir: str | Path) -> dict:
    base = Path(state_dir)
    historico = base / "historico.csv"
    evolucao = base / "evolucao.csv"
    resultado = {
        "elegivel_7_dias": False,
        "dias_consecutivos": 0,
        "ciclos_na_sequencia": 0,
        "sequencia_inicio": None,
        "ultimo_ciclo": None,
        "fontes_na_sequencia": {},
        "ciclos_registrados": 0,
        "linhas_funding_aplicadas": 0,
        "linhas_funding_nao_calculadas": 0,
        "funding_verificado_alterado": False,
        "sequencia_horas": 0.0,
        "elegivel_em": None,
        "liquidado_okx_proxy": None,
        "liquidado_binance_oficial": None,
    }
    # Settled-data coverage, independent of the live streak below.
    from simulador.funding_liquidado import dias_completos, ler_liquidado
    _liquidado = ler_liquidado(base / "funding_liquidado.csv")
    if _liquidado:
        resultado["liquidado_okx_proxy"] = dias_completos(_liquidado, "okx")
        resultado["liquidado_binance_oficial"] = dias_completos(
            _liquidado, "binance_vision")
    if not historico.exists() or not evolucao.exists():
        resultado["evidencia_ausente"] = True
        return resultado

    ciclos: list[datetime] = []
    with evolucao.open(encoding="utf-8", newline="") as f:
        for linha in csv.DictReader(f):
            if linha.get("valor_total_usd") not in (None, ""):
                try:
                    _v = float(linha["valor_total_usd"])
                except (TypeError, ValueError):
                    _v = math.nan
                if not math.isfinite(_v):
                    raise ValueError("non-finite valor_total_usd in "
                                     f"{evolucao}: a corrupt cycle "
                                     "cannot carry the funding clock")
            ciclos.append(_parse_quando(linha["quando"]))
    ciclos = sorted(set(ciclos))
    resultado["ciclos_registrados"] = len(ciclos)
    if not ciclos:
        resultado["evidencia_ausente"] = True
        return resultado
    resultado["ultimo_ciclo"] = ciclos[-1].isoformat()

    aplicadas: dict[datetime, list[str]] = {}
    nao_calculadas: set[datetime] = set()
    with historico.open(encoding="utf-8", newline="") as f:
        for linha in csv.DictReader(f):
            if linha.get("acao") != "funding":
                continue
            quando = _parse_quando(linha["quando"])
            fonte = _fonte_aplicada(linha.get("motivo") or "")
            for _campo in ("preco", "taxas_usd", "valor_usd"):
                if linha.get(_campo) not in (None, ""):
                    try:
                        if not math.isfinite(float(linha[_campo])):
                            fonte = None  # NaN money is not applied funding
                    except (TypeError, ValueError):
                        fonte = None
            if fonte is None:
                nao_calculadas.add(quando)
                resultado["linhas_funding_nao_calculadas"] += 1
            else:
                aplicadas.setdefault(quando, []).append(fonte)
                resultado["linhas_funding_aplicadas"] += 1

    # Per-cycle observations (2026-12-17 fix): all four shortable
    # coins ok, recorded whether or not a short is open.
    from simulador.funding_liquidado import (MOEDAS as _MOEDAS_FUNDING,
                                             TAXA_MAX_ABS)
    observacoes: dict[datetime, set] = {}
    _obs_vistas: dict = {}
    _obs_conflitos: set = set()
    _obs = base / "funding_observacoes.csv"
    if _obs.exists():
        with _obs.open(encoding="utf-8", newline="") as f:
            for linha in csv.DictReader(f):
                # "ok" must be ok (2026-12-18): a row with an
                # unparseable/implausible rate or no named source
                # used to cover its cycle, so garbage could carry
                # the 7-day clock. Real rows are untouched -- every
                # live observation names its source and rate.
                _taxa = None
                try:
                    _taxa = float(linha.get("taxa_8h"))
                except (TypeError, ValueError):
                    pass
                _quando_obs = _parse_quando(linha["quando"])
                _moeda = linha.get("moeda")
                _ok = (linha.get("status") == "ok"
                       # The only sources the fetcher can name
                       # (data.buscar_funding_rates_com_fonte); an
                       # invented string used to cover a cycle.
                       and linha.get("fonte") in ("okx", "binance")
                       and _taxa is not None and math.isfinite(_taxa)
                       and abs(_taxa) <= TAXA_MAX_ABS and bool(_moeda))
                _assinatura = (_ok, linha.get("fonte"), linha.get("taxa_8h"))
                _anterior = _obs_vistas.setdefault(
                    (_quando_obs, _moeda), _assinatura)
                if _anterior != _assinatura:
                    # Same coin/cycle both ok and failed (or two
                    # rates): the ok row used to win. Exact retries
                    # stay ok; a conflict covers nothing.
                    _obs_conflitos.add((_quando_obs, _moeda))
                observacoes.setdefault(_quando_obs, set())
                if _ok:
                    observacoes[_quando_obs].add(_moeda)
    for _q, _m in _obs_conflitos:
        observacoes.get(_q, set()).discard(_m)
    primeira_obs = min(observacoes) if observacoes else None

    def _coberto(ciclo: datetime) -> bool:
        if ciclo in nao_calculadas:
            return False
        if primeira_obs is not None and ciclo >= primeira_obs:
            return observacoes.get(ciclo, set()) >= set(_MOEDAS_FUNDING)
        return ciclo in aplicadas

    # Walk backwards from the latest cycle while covered and gapless.
    sequencia: list[datetime] = []
    for i in range(len(ciclos) - 1, -1, -1):
        ciclo = ciclos[i]
        if not _coberto(ciclo):
            break
        if sequencia and (sequencia[-1] - ciclo) > timedelta(
                hours=MAX_GAP_HORAS):
            break
        sequencia.append(ciclo)
    sequencia.reverse()

    if sequencia:
        fontes: dict[str, int] = {}
        for ciclo in sequencia:
            for fonte in aplicadas.get(ciclo, []):
                fontes[fonte] = fontes.get(fonte, 0) + 1
        dias = int((sequencia[-1] - sequencia[0]).total_seconds()
                   // 86400)
        resultado.update({
            "dias_consecutivos": dias,
            "ciclos_na_sequencia": len(sequencia),
            "sequencia_inicio": sequencia[0].isoformat(),
            "fontes_na_sequencia": fontes,
            "elegivel_7_dias": dias >= DIAS_VERIFICACAO,
            "sequencia_horas": round(
                (sequencia[-1] - sequencia[0]).total_seconds() / 3600, 2),
            # When the live clock completes IF every coming cycle
            # stays covered — a date computed from the record, not
            # a promise: one uncovered cycle restarts it.
            "elegivel_em": (sequencia[0] + timedelta(
                days=DIAS_VERIFICACAO)).isoformat(),
        })
    return resultado
