"""Gate P2 (testnet) evidence collector — preparation, offline.

P2 has not started: it comes only after P1, needs >= 14 testnet days
and the owner's later real-person account/key step. What can exist
now is the record format and the mechanical collector, so that when
testnet runs, its verdict is computed from the record — and so an
offline rehearsal can never be counted as a testnet day.

Record: one JSON object per line in `state/testnet/registro.jsonl`,
written by the future execution layer:
  {"quando": iso8601 with timezone, "ambiente": "testnet",
   "endpoint": "https://testnet.binance.vision", "tipo": ...}
  tipo "ciclo"             — one completed testnet cycle
  tipo "execucao"          — {"resultado": "ok"|"falha",
                              "causa_identificada_e_corrigida": bool,
                              "diverge_do_simulador": bool}
  tipo "perda_diaria"      — {"perda_pct": float}  (negative = loss)
  tipo "kill_switch_teste" — {"ok": bool}

Fail-closed rules: records whose ambiente is not exactly "testnet"
(rehearsals, demos, offline tests) are excluded and counted, never
days; a testnet record on a non-allowlisted endpoint is an
unexplained execution failure; malformed lines raise. Days are whole
24h periods in the latest unbroken run of cycles (a gap over 48h
restarts the count — two weekends are not 14 days of robot).

Evidence scoping, registered 2026-12-18 before P2 ever runs
(DATED_QUEUE.md item 4; it only tightens, no threshold moves):
executions, kill-switch tests and daily losses count ONLY inside
that latest run, first to last cycle inclusive. Rows from before a
>48h gap neither pass the restarted run (an old kill-switch drill is
not this run's drill) nor block it (a fixed failure's count restarts
with the run, PORTAO.md); rows after the last cycle, or with no
cycles at all, are not a run's evidence yet. They are counted as
excluded, never silently dropped. The one exception: a testnet
claim on a non-allowlisted endpoint is never scoped away — a
mainnet-shaped row is an incident to investigate, not stale
evidence. Daily-loss coverage is per period: a "perda_diaria" row
covers the whole 24h period it falls in, end-inclusive (a loss is
known at the end of its day; a row stamped exactly at the run's
first cycle covers nothing, no day has elapsed), and
"perda_diaria_excedida" is False only when every whole period is
covered — one row never covers 14 days. A breach inside the run is
True even when coverage is incomplete. Replication is True only
with at least one execution in the run and none diverging. No
network, no key, no order. Paper/fake money only.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta
from pathlib import Path

from simulador.portao import avaliar_p2
from simulador.testnet import validate_endpoint

REGISTRO_PADRAO = Path("state") / "testnet" / "registro.jsonl"


def _quando(registro):
    if not isinstance(registro.get("quando"), str):
        raise ValueError(f"testnet record without timestamp: {registro!r}")
    quando = datetime.fromisoformat(registro["quando"])
    if quando.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {registro['quando']!r}")
    return quando


def coletar_evidencia_p2(caminho: Path = REGISTRO_PADRAO,
                         p1_aprovado: bool = False) -> dict:
    if not caminho.exists():
        evidencias = {"dias_testnet": 0, "falhas_execucao_nao_explicadas": 0,
                      "replica_simulador": None, "perda_diaria_excedida": None,
                      "kill_switch_testado": False}
        # The same shape the started answer carries: a JSON consumer
        # must not meet a second schema on the day P2 starts.
        return {"registro": None, "ciclos": 0,
                "registros_fora_de_testnet_excluidos": 0,
                "corrida_inicio": None, "corrida_fim": None,
                "registros_fora_da_corrida_excluidos": 0,
                "periodos_com_perda_diaria": 0,
                "evidencias": evidencias,
                "nota": "P2 has not started; no testnet record exists",
                "avaliacao": avaliar_p2(evidencias, p1_aprovado).como_dicionario()}
    registros = []
    for numero, linha in enumerate(
            caminho.read_text(encoding="utf-8").splitlines(), 1):
        if not linha.strip():
            continue
        try:
            registros.append(json.loads(linha))
        except RecursionError:
            raise ValueError(
                f"corrupt testnet record: line {numero} is nested "
                "too deep to read safely") from None
    reais, excluidos, falhas = [], 0, 0
    for r in registros:
        if not isinstance(r, dict):
            raise ValueError(f"corrupt testnet record (not an object): {r!r}")
        if r.get("ambiente") != "testnet":
            excluidos += 1
            continue
        if not validate_endpoint(r.get("endpoint")).ok:
            falhas += 1  # testnet claim on a refused endpoint
            continue
        _quando(r)  # every real record, not only cycles: an
        # execution/kill-switch row with no or naive timestamp used
        # to count as evidence sight unseen (2026-12-18 hunt)
        reais.append(r)
    ciclos = sorted(_quando(r) for r in reais if r.get("tipo") == "ciclo")
    inicio = ciclos[0] if ciclos else None
    for a, b in zip(ciclos, ciclos[1:], strict=False):
        if b - a > timedelta(hours=48):
            inicio = b
    fim = ciclos[-1] if ciclos else None
    dias = (fim - inicio).days if ciclos else 0
    # Scoping (2026-12-18): only the latest unbroken run judges P2.
    na_corrida = [r for r in reais
                  if inicio is not None and inicio <= _quando(r) <= fim]
    fora = len(reais) - len(na_corrida)
    execucoes = [r for r in na_corrida if r.get("tipo") == "execucao"]
    falhas += sum(1 for r in execucoes if r.get("resultado") != "ok"
                  and r.get("causa_identificada_e_corrigida") is not True)
    perdas, periodos = [], set()
    for r in na_corrida:
        if r.get("tipo") != "perda_diaria":
            continue
        perda = r.get("perda_pct")
        if isinstance(perda, bool) or not isinstance(perda, (int, float)) \
                or not math.isfinite(perda):
            # JSON accepts NaN, and NaN < -10 is False: a corrupt
            # daily loss read as "limit not exceeded".
            raise ValueError(f"corrupt perda_pct in testnet record: {perda!r}")
        perdas.append(perda)
        decorrido = _quando(r) - inicio
        if decorrido > timedelta(0):
            # End-inclusive period: (start+k*24h, start+(k+1)*24h].
            periodo = (decorrido - timedelta(microseconds=1)) \
                // timedelta(days=1)
            if periodo < dias:
                periodos.add(periodo)
    # An execution that never says whether it diverged is missing
    # evidence, not replication (it used to read True).
    divergencias = [r.get("diverge_do_simulador") for r in execucoes]
    evidencias = {
        "dias_testnet": dias,
        "falhas_execucao_nao_explicadas": falhas,
        "replica_simulador": (not any(divergencias)
                              if execucoes and all(
                                  isinstance(d, bool) for d in divergencias)
                              else None),
        # A breach is True at once; False needs every whole 24h
        # period covered (one row is not 14 days); else missing.
        "perda_diaria_excedida": (
            True if any(p < -10.0 for p in perdas)
            else False if dias and len(periodos) == dias else None),
        "kill_switch_testado": any(r.get("tipo") == "kill_switch_teste"
                                   and r.get("ok") is True
                                   for r in na_corrida),
    }
    return {"registro": str(caminho), "ciclos": len(ciclos),
            "registros_fora_de_testnet_excluidos": excluidos,
            "corrida_inicio": inicio.isoformat() if inicio else None,
            "corrida_fim": fim.isoformat() if fim else None,
            "registros_fora_da_corrida_excluidos": fora,
            "periodos_com_perda_diaria": len(periodos),
            "evidencias": evidencias,
            "avaliacao": avaliar_p2(evidencias, p1_aprovado).como_dicionario()}
