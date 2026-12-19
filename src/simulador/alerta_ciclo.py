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

The manual CLI judges the wallets too (2026-12-18, its own named
slice, because this widens what its exit code means). The live chain
has judged every recorded sleeve and cohort wallet since
``alerta_carteiras`` landed, but a person running this module by hand
still read only the control: OK, exit 0, over a wallet stopped for
six control cycles. ``main`` now reuses that same judge -- the same
missed-control-cycle lines, the same last-row-only claim, no second
logic to drift -- over the control record's own directory, names
every failing wallet up to the issue body's own cap with the omitted
count stated, and exits with the worse of the two codes, exactly as
the chain already did. The control's 2.5h/6h and its lines are
untouched; the one word that can change is the first, which now
reads ALERT when a wallet is down behind a fresh control, because a
hurried reader's first word must be the whole tree's. ``verificar``
stays control-only on purpose: the chain and the rehearsal call it
and then judge wallets themselves, so widening it would double-judge
and change their decisions behind their backs. No compatibility flag
restores the control-only exit: no workflow or script consumes this
CLI's code (the chain runs its own step), the ``--agora`` rehearsal
reads the same, and an escape hatch back to an OK that hides a dead
wallet is the defect, kept. A control CSV with no wallets beside it,
and a control too unreadable to judge wallets against, are named as
exactly that -- never dressed as wallets verified. What the wallet
half cannot see is ``alerta_carteiras``' declared list, unchanged:
expected sleeves and dated retirements from the committed
registry (2026-12-18; a retired wallet is named as retired here),
last row only, values unjudged.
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

# The unreadable reading's ceiling (2026-12-18, the queue's last
# unbounded refusal text). This line travels to the chain log and
# into an issue body the host refuses past 65,536 characters, and it
# carried the evolution path and the OS error raw and whole: a
# 10,062-character path made a 20,223-character reading (the error
# repeats the path), escape sequences, backticks and mentions
# included. The path is operator- or workflow-fixed, not tree text,
# so this is diagnostics hygiene, not an injection door -- but a
# diagnostic nobody can read, or that can paint the terminal reading
# it, is a defect all the same. 500 is the reconciliation listing's
# own per-entry ceiling, restated here because this checker imports
# no strategy code; the workflow's own relative path and its error,
# and an ordinary absolute one, fit it whole, byte-identical.
# The path keeps at most 200 of it, tail first, so the file stays
# named; the error keeps the rest, head first, where the errno and
# the message live.
_TETO_LEITURA_ILEGIVEL = 500
_TETO_CAMINHO_NA_LEITURA = 200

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


def _texto_inerte(texto: str) -> str:
    """Text as an inert log/issue line, never markup or terminal paint.

    The one-character-to-one map of ``alerta_carteiras.nome_seguro``
    (the tests hold the two to the same answers), without its
    80-character name ceiling: that ceiling is right for a wallet
    name and would amputate the file off the end of a path and the
    message off an OS error. The caller cuts before this scan, so a
    giant path never makes the checker scan what it will not show.
    """
    return "".join(c if c.isprintable() and c not in "`<>@" else "?"
                   for c in texto)


def _cortado(texto: str, teto: int, *, cauda: bool = False) -> str:
    """``texto`` within ``teto``, the cut named with its size.

    Anything that fits comes back byte-identical. ``cauda`` keeps
    the end -- a path's file -- instead of its start.
    """
    if len(texto) <= teto:
        return texto
    marca = f"...[{len(texto)} chars]"
    sobra = max(teto - len(marca), 0)
    return marca + texto[len(texto) - sobra:] if cauda \
        else texto[:sobra] + marca


def _caminho_na_leitura(caminho: Path) -> str:
    """The record's path as a diagnostic names it: bounded, inert,
    the file kept. An ordinary path is byte-identical."""
    return _texto_inerte(_cortado(str(caminho),
                                  _TETO_CAMINHO_NA_LEITURA, cauda=True))


def _leitura_ilegivel(caminho_evolucao: Path, erro: Exception) -> str:
    """Why the record could not be read, within the named ceiling.

    A reading that already fit is the old words byte for byte, once
    rendered inert; past the ceiling the path keeps its tail (the
    file named, its size said) and the error the rest of the budget
    from its head (the errno and the message, never a bare type).
    """
    antes = "cannot read "
    depois = " -- health is unknown, which is an alert, not a pass"
    caminho, detalhe = str(caminho_evolucao), str(erro)
    if len(antes + caminho + ": " + detalhe + depois) \
            <= _TETO_LEITURA_ILEGIVEL:
        return (antes + _texto_inerte(caminho) + ": "
                + _texto_inerte(detalhe) + depois)
    caminho = _cortado(caminho, _TETO_CAMINHO_NA_LEITURA, cauda=True)
    orcamento = (_TETO_LEITURA_ILEGIVEL
                 - len(antes + caminho + ": " + depois))
    return (antes + _texto_inerte(caminho) + ": "
            + _texto_inerte(_cortado(detalhe, orcamento)) + depois)


def verificar(caminho_evolucao: Path,
              agora: datetime | None = None) -> dict:
    """Health of the committed record, with the exit code attached."""
    agora = agora or datetime.now(timezone.utc)
    try:
        with caminho_evolucao.open(newline="", encoding="utf-8") as f:
            linhas = list(csv.DictReader(f))
    except (OSError, UnicodeDecodeError, csv.Error) as erro:
        return {"status": "ilegivel", "codigo": CODIGOS["ilegivel"],
                "leitura": _leitura_ilegivel(caminho_evolucao, erro),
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


def _imprimir_carteiras(carteiras: dict) -> None:
    """The wallet half of the manual reading, bounded and inert."""
    from simulador.alerta_carteiras import (
        CICLOS_PERDIDOS_ALERTA,
        CICLOS_PERDIDOS_MORTO,
        PROBLEMAS_LISTADOS,
        linha_aposentadas,
        nome_seguro,
    )
    if carteiras["nao_verificado"]:
        print(f"warning: wallets not checked: "
              f"{carteiras['nao_verificado']}; no wallet health is "
              f"claimed, and the control code above already alerts")
        return
    problemas = carteiras["problemas"]
    if not carteiras["verificadas"] and not problemas:
        print("wallets: 0 recorded wallets beside the control "
              "record -- nothing wallet-shaped was checked, so this "
              "reading is the control alone")
        return
    regua = (f"judged in missed control cycles "
             f"({CICLOS_PERDIDOS_ALERTA} alert, "
             f"{CICLOS_PERDIDOS_MORTO} read as stopped), last row "
             f"only (alerta_carteiras; OPERACAO.md)")
    aposentadas = linha_aposentadas(carteiras.get("aposentadas", []))
    if not problemas:
        print(f"wallets: {carteiras['verificadas']} checked, none "
              f"silent or unreadable -- {regua}")
        if aposentadas:
            print(aposentadas)
        return
    print(f"wallets: {carteiras['verificadas']} checked, "
          f"{len(problemas)} problem(s) -- {regua}")
    for problema in problemas[:PROBLEMAS_LISTADOS]:
        # A wallet name is text read from a tree: inert here too, so
        # an escape sequence or a mention in a directory name cannot
        # paint the terminal reading it.
        print(f"ALERT [{problema['status']}] "
              f"{nome_seguro(problema['carteira'])}: "
              f"{problema['leitura']}")
    if len(problemas) > PROBLEMAS_LISTADOS:
        print(f"... and {len(problemas) - PROBLEMAS_LISTADOS} more "
              f"wallet problem(s) not listed (cap "
              f"{PROBLEMAS_LISTADOS}); the exit code covers the "
              f"whole set")
    print("What to check for wallets: the cycle runs' logs name a "
          "failed wallet and its cause; then the named wallet's "
          "committed record; a wallet retired or switched off "
          "without a dated registry entry reads as silence on "
          "purpose (OPERACAO.md).")
    if aposentadas:
        print(aposentadas)


def main(argv: list[str] | None = None) -> int:
    # Here, not at module top: alerta_carteiras imports CODIGOS from
    # this module, and the chain already defers the same import.
    from simulador.alerta_carteiras import verificar_carteiras
    parser = argparse.ArgumentParser(
        description="Dead-man's switch: exit non-zero when the "
                    "hourly paper-trading cycle, or any recorded "
                    "wallet behind it, has gone silent")
    parser.add_argument("--evolucao", type=Path,
                        default=Path("state/evolucao.csv"),
                        help="control model's evolucao.csv "
                             "(default: state/evolucao.csv); the "
                             "wallets judged are the ones recorded "
                             "in its own directory")
    parser.add_argument("--agora", default=None,
                        help="ISO timestamp to judge against "
                             "(rehearsal only; default: now, UTC)")
    args = parser.parse_args(argv)
    agora = None
    if args.agora:
        try:
            agora = datetime.fromisoformat(
                args.agora.replace("Z", "+00:00"))
        except ValueError:
            # A typo in a rehearsal clock is a usage error named as
            # one, never a traceback a hurried reader could take for
            # the alert itself (found by hand, 2026-12-18).
            parser.error(f"--agora is not an ISO timestamp: "
                         f"{args.agora!r}")
        if agora.tzinfo is None:
            agora = agora.replace(tzinfo=timezone.utc)
    # One clock for both halves, so the control and its wallets are
    # never judged against two different "nows".
    agora = agora or datetime.now(timezone.utc)
    saude = verificar(args.evolucao, agora)
    carteiras = verificar_carteiras(
        Path(args.evolucao).parent, saude.get("instantes", []), agora)
    # The chain's rule, the same here: a fresh control never greens a
    # dead wallet, and a wallet failure never softens the control's
    # code. Unverified wallets add nothing -- the control that could
    # not be read already exits 2.
    codigo = max([saude["codigo"]]
                 + [p["codigo"] for p in carteiras["problemas"]])
    rotulo = "OK" if codigo == 0 else "ALERT"
    print(f"{rotulo} [{saude['status']}] {saude['leitura']}")
    print(f"thresholds: late > {ATRASADO_HORAS}h, dead > {MORTO_HORAS}h; "
          f"one check per chain interval, so silence is reported "
          f"within one interval of crossing, plus host "
          f"runner-allocation delay (alerta_cadeia.limite_declarado)")
    if saude.get("linhas_sem_instante_valido"):
        # The same path, the same treatment as the unreadable
        # reading: raw here, an escape in an operator path still
        # painted the terminal (2026-12-18).
        print(f"warning: {saude['linhas_sem_instante_valido']} row(s) "
              f"with an unparseable timestamp in "
              f"{_caminho_na_leitura(args.evolucao)}")
    if saude["codigo"]:
        print(saude["conferir"])
    _imprimir_carteiras(carteiras)
    print("Paper trading only; no real money is at stake in this alert.")
    return codigo


if __name__ == "__main__":
    sys.exit(main())
