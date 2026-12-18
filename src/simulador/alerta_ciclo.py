"""Dead-man's switch for the hourly cycle: silence itself alerts.

``monitoramento.saude_do_ciclo`` already answers "is the cycle
alive?"; nothing turned that answer into an alert a human receives
(slices S20/R12). This module is that missing half, built for a
separately scheduled job that does NOT run the cycle: it checks out
the committed state, reads the control model's ``evolucao.csv`` and
exits

- ``0`` -- the last cycle is within the observed jitter;
- ``1`` -- late (or a future timestamp: clock trouble);
- ``2`` -- presumed dead, no data, or an unreadable record.

A non-zero exit turns the scheduled run red, and the host notifies
the repository owner of a failed scheduled run -- that notification
is the alert channel, so no mail server, token or webhook secret is
needed. The exact workflow to add, and why it is not live yet (the
available token has no ``workflow`` scope), are in OPERACAO.md.
Until it runs live, S20/R12 stay open/blocked, never closed here.

Stated bound, honestly: the thresholds are 2.5h (late) and 6h
(dead), and the checker runs once per interval, so silence is
reported at most one checker interval after crossing a threshold
-- late by ~3.5h of silence, dead by ~7h. The first version of
this paragraph trusted an hourly host schedule for that interval;
live evidence (2026-12-18: most scheduled runs dropped, gaps of
6-7.5h) reopened ruler R12, and the cadence is now the project's
own self-dispatch chain with an issue alert a human receives --
``simulador.alerta_cadeia``, which also derives the bound from its
constants and names host runner-allocation delay as not guaranteed.
A checker that never runs alerts nobody; that residual risk (host
down, schedules disabled) is declared in OPERACAO.md, not hidden.

Read-only and standard library only: it never writes state, never
touches the network, and needs no installed dependencies, so the
checker job cannot fail for the cycle's own reasons (a broken price
source, a dependency outage) and mask the silence it exists to
report. An unreadable or empty record is an alert (exit 2), never a
traceback and never "healthy".
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

from simulador.monitoramento import (
    ATRASADO_HORAS,
    MORTO_HORAS,
    instantes_de_linhas,
    saude_do_ciclo,
)

CODIGOS = {"ok": 0, "atrasado": 1, "relogio": 1,
           "morto": 2, "sem_dados": 2, "ilegivel": 2}

_O_QUE_CONFERIR = (
    "What to check, in order: (1) the scheduled cycle's recent runs "
    "-- a red or cancelled run names its own cause; (2) whether the "
    "schedule was disabled by the host (long inactivity, fork); "
    "(3) a state push rejected by a concurrent code push (the cycle "
    "ran but its hour was lost; OPERACAO.md, slice S20); (4) the "
    "price sources -- with no source at all the cycle exits BEFORE "
    "recording (main._cmd_ciclo), so a total source outage also "
    "reads as silence here; the run log distinguishes it ('No "
    "prices this cycle') from a scheduler or push failure."
)


def verificar(caminho_evolucao: Path,
              agora: datetime | None = None) -> dict:
    """Health of the committed record, with the exit code attached."""
    agora = agora or datetime.now(timezone.utc)
    try:
        with caminho_evolucao.open(newline="", encoding="utf-8") as f:
            linhas = list(csv.DictReader(f))
    except (OSError, UnicodeDecodeError, csv.Error) as erro:
        return {"status": "ilegivel", "codigo": CODIGOS["ilegivel"],
                "leitura": f"cannot read {caminho_evolucao}: {erro} "
                           "-- health is unknown, which is an alert, "
                           "not a pass",
                "conferir": _O_QUE_CONFERIR}
    instantes = instantes_de_linhas(linhas)
    saude = saude_do_ciclo(instantes, agora)
    saude["codigo"] = CODIGOS[saude["status"]]
    # The cycles themselves, for the per-wallet check
    # (alerta_carteiras): wallet silence is judged against the
    # control cycles already read here, never by re-reading this
    # file with a second parser that could drift from this one.
    # Nothing printed or decided in this module changes.
    saude["instantes"] = instantes
    # Rows whose timestamp did not parse are named, never silently
    # dropped: a record rotting row by row is visible before it is
    # empty.
    saude["linhas_sem_instante_valido"] = len(linhas) - len(instantes)
    if saude["codigo"]:
        saude["conferir"] = _O_QUE_CONFERIR
    return saude


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Dead-man's switch: exit non-zero when the "
                    "hourly paper-trading cycle has gone silent")
    parser.add_argument("--evolucao", type=Path,
                        default=Path("state/evolucao.csv"),
                        help="control model's evolucao.csv "
                             "(default: state/evolucao.csv)")
    parser.add_argument("--agora", default=None,
                        help="ISO timestamp to judge against "
                             "(rehearsal only; default: now, UTC)")
    args = parser.parse_args(argv)
    agora = None
    if args.agora:
        agora = datetime.fromisoformat(args.agora.replace("Z", "+00:00"))
        if agora.tzinfo is None:
            agora = agora.replace(tzinfo=timezone.utc)
    saude = verificar(args.evolucao, agora)
    rotulo = "OK" if saude["codigo"] == 0 else "ALERT"
    print(f"{rotulo} [{saude['status']}] {saude['leitura']}")
    print(f"thresholds: late > {ATRASADO_HORAS}h, dead > {MORTO_HORAS}h; "
          f"one check per chain interval, so silence is reported "
          f"within one interval of crossing, plus host "
          f"runner-allocation delay (alerta_cadeia.limite_declarado)")
    if saude.get("linhas_sem_instante_valido"):
        print(f"warning: {saude['linhas_sem_instante_valido']} row(s) "
              f"with an unparseable timestamp in {args.evolucao}")
    if saude["codigo"]:
        print(saude["conferir"])
    print("Paper trading only; no real money is at stake in this alert.")
    return saude["codigo"]


if __name__ == "__main__":
    sys.exit(main())
