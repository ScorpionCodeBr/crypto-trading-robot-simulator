"""Mechanical funding-evidence collector for gate P0.3 (see PORTAO.md).

`config.funding_verificado` may only flip after a funding source is
verified applied every cycle for >= 7 consecutive days. This module
counts that streak from the committed record (`state/historico.csv`
funding rows + `state/evolucao.csv` cycle timestamps), so the verdict
is computed, never asserted from memory or from a commit date.

Definitions (fixed here, before the streak completes; conservative):
- A recorded cycle is a timestamp in `evolucao.csv`.
- A cycle is COVERED only if it has at least one applied funding row
  (motivo naming its source: Binance, or OKX labelled proxy) and no
  "Funding not calculated" row. A cycle with no funding rows at all
  (e.g. no open short) is NOT covered: the source was not exercised
  that cycle, so it cannot count toward verification.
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
    }
    if not historico.exists() or not evolucao.exists():
        resultado["evidencia_ausente"] = True
        return resultado

    ciclos: list[datetime] = []
    with evolucao.open(encoding="utf-8", newline="") as f:
        for linha in csv.DictReader(f):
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
            if fonte is None:
                nao_calculadas.add(quando)
                resultado["linhas_funding_nao_calculadas"] += 1
            else:
                aplicadas.setdefault(quando, []).append(fonte)
                resultado["linhas_funding_aplicadas"] += 1

    # Walk backwards from the latest cycle while covered and gapless.
    sequencia: list[datetime] = []
    for i in range(len(ciclos) - 1, -1, -1):
        ciclo = ciclos[i]
        if ciclo not in aplicadas or ciclo in nao_calculadas:
            break
        if sequencia and (sequencia[-1] - ciclo) > timedelta(
                hours=MAX_GAP_HORAS):
            break
        sequencia.append(ciclo)
    sequencia.reverse()

    if sequencia:
        fontes: dict[str, int] = {}
        for ciclo in sequencia:
            for fonte in aplicadas[ciclo]:
                fontes[fonte] = fontes.get(fonte, 0) + 1
        dias = int((sequencia[-1] - sequencia[0]).total_seconds()
                   // 86400)
        resultado.update({
            "dias_consecutivos": dias,
            "ciclos_na_sequencia": len(sequencia),
            "sequencia_inicio": sequencia[0].isoformat(),
            "fontes_na_sequencia": fontes,
            "elegivel_7_dias": dias >= DIAS_VERIFICACAO,
        })
    return resultado
