"""Issue-alert rehearsal: prove the workflow's own channel, once, safely.

Why this exists, and why it is a separate module (OPERACAO.md, "The
issue rehearsal, corrected 2026-12-18"). The checker chain
(``alerta_cadeia``) can open an issue mentioning the repository owner
when the hourly cycle goes silent, but that exact channel -- the
workflow token's ``issues: write`` permission and a bot-to-owner
mention -- has never been observed live. Rehearsing it locally with a
personal token would prove the wrong channel at the price of a
public, unlabeled false alarm; dispatching a rehearsal into
``alerta-ciclo.yml`` would queue behind the sleeping checker and
contaminate the cadence observation R12 still needs. So the rehearsal
is its own manual workflow (``.github/workflows/ensaio-alerta.yml``,
``workflow_dispatch`` only: no schedule, no self-dispatch, its own
concurrency group, short timeout) running this module. As built,
the real alert code was not edited at all; a later adversarial fix
(2026-12-18) moved the bounded open-issue listing and the
bot-authorship rule into ``alerta_cadeia`` for both callers to
share, because title-only dedup let any passer-by silence the real
switch or block this rehearsal forever -- see guard 1.

The safety design, in order:

1. **A provably healthy window, or refusal.** The committed live
   record is read first (read-only, the same ``alerta_ciclo.verificar``
   the checker runs). Anything other than healthy -- late, dead,
   future clock, no data, unreadable or malformed -- refuses the
   rehearsal with a non-zero exit and no issue at all. A wallet
   down behind a fresh control (``alerta_carteiras``) refuses the
   same way, before the API is asked: healthy means the whole tree,
   not the one wallet this rehearsal was first built beside. An open
   real alert issue -- control or wallet -- also refuses: that
   issue belongs to the checker chain,
   this module never closes, edits or comments on it, and a rehearsal
   beside it could only confuse whoever is reading. An already-open
   rehearsal issue refuses too (a previous run whose closure
   failed; a human looks first, and this module never closes an
   issue it did not create in this run). Both lookups require the
   workflow bot as author (``alerta_cadeia.issue_do_bot``): a title
   is public text, so a same-title issue from anyone else neither
   blocks the rehearsal forever nor is ever commented on or closed
   by it -- it is ignored, exactly as the checker ignores a forged
   real alert.
2. **Synthetic silence, labeled, outside ``state/``.** The stale CSV
   is generated on the runner in a directory the caller must name
   explicitly, refused if it sits inside the live record's directory.
   The filename and every row carry
   ``REHEARSAL-SYNTHETIC-NOT-A-REAL-RECORD``. The synthetic record is
   then judged by the real health code and must read exactly "dead"
   before anything is posted; a generator bug therefore refuses
   instead of posting nonsense.
3. **An issue that cannot collide with the real alert.** The real
   dedup (``alerta_cadeia.issue_de_alerta``) matches one exact title,
   open, workflow-bot author, pull requests ignored, and reads
   severity from its own
   marker. The rehearsal title is different (and starts with
   ``[REHEARSAL]``), the body opens with an explicit rehearsal
   banner, and the marker is its own -- the real marker string never
   appears. Tests prove both directions: an open rehearsal neither
   mutes a real silence nor is closed or escalated by the checker on
   a healthy check, and the rehearsal never touches the real issue.
4. **Closed by the same run, on purpose.** Right after creating the
   issue this module re-reads the live record, comments the rehearsal
   result and the live reading, and closes the issue. The written
   tension: the mention notification is born at creation, so closing
   seconds later does not un-send it, but what a closed rehearsal
   proves is only POST plus closure with the workflow's token -- it
   does NOT prove the notification reached a human. That closes only
   when the owner confirms having received it, a human act that is
   never faked here. Closing is still the right trade: an open
   rehearsal left behind is residue that can confuse a reader (and
   block the next rehearsal, per guard 1) long after its minute of
   usefulness, while the closed issue stays as the permanent, clearly
   labeled record.

Exit codes: ``0`` rehearsed and closed with the live record healthy
before and after; ``2`` refused, or the live record stopped being
healthy during the rehearsal (the rehearsal issue is still closed --
the real checker owns the real alert -- and the run goes red saying
so); ``3`` the host API failed (including a token without the needed
permission), never swallowed. If the closing comment fails, closure
is still attempted before the failure is raised; if closure itself
fails, the issue number is printed loudly so a human can close it.

Permissions note: OPERACAO.md first sketched "the same minimal
permissions" as the checker. The checker needs ``actions: write``
only to list its runs and dispatch its successor; the rehearsal
deliberately dispatches nothing, so the truly minimal set drops it
and keeps exactly the channel under test -- ``contents: read`` plus
``issues: write`` for the workflow token. Granting an unused
dispatch capability to a manual workflow would be surface without a
purpose.

Nothing here runs on its own: building this module dispatched no
workflow, opened no issue and mentioned nobody. The dispatch is the
owner's decision and act (OPERACAO.md says exactly how). Paper
trading only; read-only toward the sample, always -- no cycle, no
``state/`` write, no thesis, fee or sample is touched.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from simulador.alerta_cadeia import (
    ISSUES_SEM_VERIFICACAO,
    ApiHost,
    ErroApi,
    issue_de_alerta,
    issue_do_bot,
    issues_abertas,
)
from simulador.alerta_carteiras import (
    PROBLEMAS_LISTADOS,
    TITULO_ISSUE_CARTEIRAS,
    nome_seguro,
    verificar_carteiras,
)
from simulador.alerta_ciclo import verificar
from simulador.monitoramento import MORTO_HORAS

TITULO_ENSAIO = ("[REHEARSAL] Dead-man's switch alert rehearsal "
                 "- not a real silence")
ROTULO_SINTETICO = "REHEARSAL-SYNTHETIC-NOT-A-REAL-RECORD"
# Derived from the running threshold, so the synthetic record stays
# "dead" by construction if the threshold is ever retuned.
IDADE_SINTETICA_HORAS = MORTO_HORAS + 2.0
_CODIGO_RECUSA = 2
# The open-issue listing is alerta_cadeia.issues_abertas, shared
# with the checker: the guards below are only honest if the whole
# open list was actually seen, so an incomplete list refuses here
# (where the checker, whose silence is the failure, alerts anyway).
_CABECALHO = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
              "trades_total,taxas_acumuladas_usd,funding_acumulado_usd,"
              "rotulo_ensaio\n")


class _Recusa(Exception):
    """A guard refused the rehearsal. No issue was written."""


def issue_de_ensaio(issues: list[dict]) -> dict | None:
    """The open rehearsal issue: exact title AND workflow-bot author.

    The real dedup's own lookup with a different title, which is the
    whole non-collision argument: neither can return the other's
    issue, and neither returns a same-title issue somebody else
    opened -- that one blocks nothing and is touched by nothing.
    """
    return issue_do_bot(issues, TITULO_ENSAIO)


def gerar_csv_sintetico(diretorio: Path, caminho_vivo: Path,
                        agora: datetime) -> Path:
    """The labeled stale record, on the runner, never inside state/.

    Refused (``_Recusa``) if the directory is the live record's
    directory or inside it: the synthetic file must be impossible to
    mistake for, or commit as, sample state.
    """
    destino = diretorio.resolve()
    vivo = caminho_vivo.resolve()
    if destino == vivo.parent or vivo.parent in destino.parents:
        raise _Recusa(
            f"synthetic directory {destino} is inside the live "
            f"record's directory {vivo.parent}: refusing -- the "
            f"rehearsal record never lives beside the sample")
    destino.mkdir(parents=True, exist_ok=True)
    caminho = destino / f"{ROTULO_SINTETICO}-evolucao.csv"
    instante = agora - timedelta(hours=IDADE_SINTETICA_HORAS)
    caminho.write_text(
        _CABECALHO
        + f"{instante.isoformat()},10000,10000,0.0,{ROTULO_SINTETICO},"
          f"0,0.0,0.0,{ROTULO_SINTETICO}\n",
        encoding="utf-8")
    return caminho


def corpo_do_ensaio(saude_sintetica: dict, saude_viva: dict,
                    dono: str) -> str:
    """Banner first, mention included, real marker never present.

    The mention is the channel under test (a bot-to-owner mention is
    what a real silence relies on), so it is in the body on purpose;
    the banner above it is what the reader sees first.
    """
    return (
        f"> **REHEARSAL -- this is not a real silence.** The hourly "
        f"cycle was provably healthy when this was posted "
        f"([{saude_viva['status']}] {saude_viva['leitura']}), and this "
        f"issue closes itself in the same workflow run. No action is "
        f"needed beyond the owner confirming whether the notification "
        f"arrived.\n\n"
        f"@{dono} rehearsal of the dead-man's switch issue alert "
        f"(OPERACAO.md): can the workflow's own token open an issue "
        f"and mention the owner? The silence below is synthetic, "
        f"generated on the runner outside the sample state and "
        f"labeled {ROTULO_SINTETICO}; no real record was touched.\n\n"
        f"Synthetic reading, judged by the real health code: "
        f"**[{saude_sintetica['status']}] "
        f"{saude_sintetica['leitura']}**\n\n"
        f"What this proves if you are reading it closed: the workflow "
        f"token could POST this issue and close it. What it does not "
        f"prove by itself: that the mention notification reached a "
        f"human -- only the owner confirming receipt closes that, and "
        f"it is never assumed here. This title and marker are "
        f"deliberately different from the real alert's, so this issue "
        f"can neither mute a real silence nor be closed or escalated "
        f"by the checker chain.\n\n"
        f"Paper trading only; no real money is at stake in this "
        f"rehearsal.\n\n<!-- ensaio-alerta: "
        f"{saude_sintetica['status']}-sintetico -->\n")


def _fechar_ensaio(cliente, numero: int, saude_viva: dict) -> None:
    """Comment the result, then close -- closure attempted regardless.

    A failed comment must not leave the rehearsal open, so the close
    is tried even then and the comment failure is raised afterwards.
    A failed close is loud and names the issue a human must close.
    """
    falha_do_comentario = None
    try:
        cliente.pedir("POST", f"/issues/{numero}/comments", {"body":
                      f"Rehearsal complete: this issue was created and "
                      f"is now closed by the same manual workflow run. "
                      f"Live record at closure: [{saude_viva['status']}] "
                      f"{saude_viva['leitura']}. POST plus closure are "
                      f"proven; whether the mention notification "
                      f"reached the owner is the owner's confirmation "
                      f"to give, never assumed. Not a real silence; no "
                      f"sample state was touched."})
    except ErroApi as erro:
        falha_do_comentario = erro
    try:
        cliente.pedir("PATCH", f"/issues/{numero}",
                      {"state": "closed"})
    except ErroApi as erro:
        raise ErroApi(
            f"rehearsal issue #{numero} was created but could NOT be "
            f"closed ({erro}): a human must close it; until then the "
            f"guard refuses any new rehearsal") from erro
    if falha_do_comentario is not None:
        raise ErroApi(
            f"rehearsal issue #{numero} was created and closed, but "
            f"the closing comment failed ({falha_do_comentario})")


def ensaiar(cliente, dono: str, caminho_vivo: Path,
            diretorio_sintetico: Path,
            agora: datetime | None = None) -> int:
    """Guard, synthesize, post once, close in the same run.

    Returns 0 or 2 (see the module docstring); ``ErroApi`` propagates
    so the caller exits 3 loudly, exactly like the real alert path.
    """
    injetado = agora is not None
    agora = agora or datetime.now(timezone.utc)
    try:
        saude_viva = verificar(caminho_vivo, agora)
        if saude_viva["codigo"] != 0:
            raise _Recusa(
                f"live record is not provably healthy "
                f"([{saude_viva['status']}] {saude_viva['leitura']}): "
                f"refusing -- a rehearsal never runs beside a real "
                f"silence, and no issue was written")
        carteiras = verificar_carteiras(
            Path(caminho_vivo).parent,
            saude_viva.get("instantes", []), agora)
        if carteiras["nao_verificado"] or carteiras["problemas"]:
            # Inert names and the issue's own list cap, omitted
            # count named (2026-12-18: raw and uncapped, this one
            # refusal line carried terminal escapes and ran to
            # 93,144 characters over 3,000 failing wallets; the
            # checker log is where every wallet is named).
            problemas = carteiras["problemas"]
            detalhe = carteiras["nao_verificado"] or (
                "; ".join(f"[{p['status']}] "
                          f"{nome_seguro(p['carteira'])}"
                          for p in problemas[:PROBLEMAS_LISTADOS])
                + (f"; and {len(problemas) - PROBLEMAS_LISTADOS} "
                   f"more failing wallet(s) not listed "
                   f"(cap {PROBLEMAS_LISTADOS}); the checker log "
                   f"names every one"
                   if len(problemas) > PROBLEMAS_LISTADOS else ""))
            raise _Recusa(
                f"wallets are not provably healthy ({detalhe}): "
                f"refusing -- a rehearsal never runs beside a real "
                f"wallet failure, and no issue was written")
        abertas, lista_inteira = issues_abertas(cliente)
        if not lista_inteira:
            raise _Recusa(
                f"at least {ISSUES_SEM_VERIFICACAO} open issues: the "
                f"guards cannot see the whole list, so the rehearsal "
                f"refuses as unverified instead of guessing")
        real = issue_de_alerta(abertas)
        if real is not None:
            raise _Recusa(
                f"real alert issue #{real.get('number')} is open: "
                f"refusing -- that issue belongs to the checker "
                f"chain, this rehearsal never touches it, and no "
                f"issue was written")
        das_carteiras = issue_do_bot(abertas, TITULO_ISSUE_CARTEIRAS)
        if das_carteiras is not None:
            raise _Recusa(
                f"wallet alert issue #{das_carteiras.get('number')} "
                f"is open: refusing -- that issue belongs to the "
                f"checker chain, this rehearsal never touches it, "
                f"and no issue was written")
        anterior = issue_de_ensaio(abertas)
        if anterior is not None:
            raise _Recusa(
                f"rehearsal issue #{anterior.get('number')} is already "
                f"open (a closure that failed; only a workflow-bot "
                f"issue counts here): refusing -- a human looks "
                f"and closes it first; this run never closes an issue "
                f"it did not create, and no issue was written")
        sintetico = gerar_csv_sintetico(diretorio_sintetico,
                                        caminho_vivo, agora)
        saude_sintetica = verificar(sintetico, agora)
        if saude_sintetica["status"] != "morto":
            raise _Recusa(
                f"synthetic record reads "
                f"[{saude_sintetica['status']}] "
                f"{saude_sintetica['leitura']}, not dead: refusing -- "
                f"a generator bug posts nothing")
    except _Recusa as recusa:
        print(f"REHEARSAL REFUSED: {recusa}", file=sys.stderr)
        return _CODIGO_RECUSA
    criada = cliente.pedir("POST", "/issues", {
        "title": TITULO_ENSAIO,
        "body": corpo_do_ensaio(saude_sintetica, saude_viva, dono)})
    numero = criada.get("number") if isinstance(criada, dict) else None
    if not numero:
        raise ErroApi("issue POST answered without a number: a "
                      "rehearsal issue may exist unclosed -- a human "
                      "must look; failing loud")
    print(f"rehearsal issue opened: #{numero} "
          f"(synthetic [{saude_sintetica['status']}]; live "
          f"[{saude_viva['status']}] {saude_viva['leitura']})")
    # Re-read the live record before closing, so the closing comment
    # carries the live reading at closure, not the one from the guard.
    saude_depois = verificar(
        caminho_vivo, agora if injetado else datetime.now(timezone.utc))
    _fechar_ensaio(cliente, numero, saude_depois)
    print(f"rehearsal issue #{numero} closed by the same run. Proven: "
          f"POST plus closure with the workflow token. NOT proven: "
          f"that the mention reached a human -- only the owner "
          f"confirming the notification closes that.")
    if saude_depois["codigo"] != 0:
        print(f"WARNING: live record stopped being healthy during "
              f"the rehearsal ([{saude_depois['status']}] "
              f"{saude_depois['leitura']}); the rehearsal issue is "
              f"closed and the real checker owns the real alert",
              file=sys.stderr)
        return _CODIGO_RECUSA
    print("Paper trading only; no real money is at stake in this "
          "rehearsal.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Manual rehearsal of the issue alert channel: "
                    "healthy live record or refusal, labeled "
                    "synthetic silence, one rehearsal issue created "
                    "and closed in the same run")
    parser.add_argument("--evolucao", type=Path,
                        default=Path("state/evolucao.csv"),
                        help="committed live record, read only "
                             "(default: state/evolucao.csv)")
    parser.add_argument("--diretorio-sintetico", type=Path, required=True,
                        help="runner directory for the labeled "
                             "synthetic CSV; refused inside the live "
                             "record's directory")
    args = parser.parse_args(argv)
    token = os.environ.get("GH_TOKEN", "")
    repositorio = os.environ.get("GITHUB_REPOSITORY", "")
    dono = os.environ.get("GITHUB_REPOSITORY_OWNER", "")
    if not token or not repositorio or not dono:
        print("ERROR: GH_TOKEN / GITHUB_REPOSITORY / "
              "GITHUB_REPOSITORY_OWNER missing: the channel under "
              "test cannot work, failing loud", file=sys.stderr)
        return 3
    cliente = ApiHost(token, repositorio,
                      os.environ.get("GITHUB_API_URL",
                                     "https://api.github.com"))
    try:
        return ensaiar(cliente, dono, args.evolucao,
                       args.diretorio_sintetico)
    except ErroApi as erro:
        print(f"ERROR: host API failure: {erro}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
