"""Checker chain: a dead-man's switch whose cadence the project controls.

Why this exists (ruler R12, reopened 2026-12-18 on live evidence):
``alerta_ciclo`` was correct but its hourly host schedule was mostly
dropped -- observed runs 2026-12-17T23:56Z, 2026-12-18T05:57Z and
13:27Z, gaps of about 6 and 7.5 hours -- so silence did NOT alert
within the bound written next to it. No honest bound can be declared
from a scheduler that drops runs without a guarantee. The cycle
already solved the same problem for itself (sleep + self-dispatch,
running hourly for days); this module gives the checker the same
chain, with two things the cycle did not need:

1. **An alert a human actually receives.** A red run is not an alert
   by itself: the host notifies whoever *triggered* a run, and a
   self-dispatched run is triggered by the host's own bot token, so
   its failure notification reaches nobody (scheduled runs notify
   the schedule's author, which is exactly the cadence that gets
   dropped). So on silence this module opens ONE repository issue
   mentioning the repository owner -- a mention notifies regardless
   of who triggered the run -- escalates it once if "late" becomes
   "dead", and closes it itself on recovery, so a stale open issue
   can never suppress the next alert. The run still exits non-zero:
   red in the Actions tab AND an issue, never one instead of the
   other. Only an issue AUTHORED by the workflow bot counts for
   that dedup (``AUTOR_DO_WORKFLOW``): a title is public text, so
   title-only matching let any passer-by silence the switch by
   opening the exact title with the marker -- and let this checker
   comment on and close somebody else's issue on recovery. A
   same-title issue from anyone else (or with no author the API
   names) is ignored entirely: never dedup, never written to. The
   open-issue listing is paginated to a declared bound
   (``issues_abertas``); what happens when the whole list could not
   be seen is declared there and in ``verificar_e_alertar``, not
   guessed.

2. **A duplicate-chain guard that is engineered, not assumed.**
   Three layers, each sufficient to keep the chain single:

   - the workflow's concurrency group (``alerta-unico``,
     ``cancel-in-progress: false``): per the host's documentation a
     group holds at most one running and one pending run, and a
     newly queued run cancels and replaces the pending one. This
     was also observed live on the cycle's group 2026-12-18: a
     scheduled run queued at 14:51:02Z behind the sleeping cycle
     was cancelled when the cycle self-dispatched at 14:52:11Z.
     So schedule and self-dispatch can never run two checkers at
     once, and the sleep inside the running run sets the cadence
     no matter which queued run survives;
   - before dispatching, the run asks the API whether any other
     run of this workflow is alive (queued/in progress/...). If
     one is, it dispatches nothing: that run is the sole successor.
     A run therefore never increases the number of alive runs when
     a successor already exists;
   - each run dispatches at most one successor, ever.

   If the guard query itself fails, survival wins over tidiness:
   the successor is dispatched anyway (the concurrency group still
   caps duplicates) and the step then exits non-zero, so the
   unverified guard is visible, never swallowed.

Declared bound, derived from the constants below (``limite_declarado``):
thresholds 2.5h (late) and 6h (dead), one check per
``INTERVALO_SEGUNDOS`` of sleep plus the run's own work (measured
under a minute: checkout, one CSV read plus a bounded tail per
wallet, and the issue calls), so
silence is reported within about 3.5h (late) / 7h (dead) of the
last recorded cycle, PLUS whatever delay the host adds allocating
a runner -- that part is not ours and is not guaranteed, and this
module does not promise it. A checker chain that dies outright
(host down, workflow disabled, dispatch rejected for good) alerts
nobody until the kept hourly schedule bootstraps it again; that
residual risk is declared in OPERACAO.md, not hidden. R12 does not
close on this code: closing needs the chain observed live.

The same check also judges every recorded wallet against the
control's cycles (``alerta_carteiras``, DATED_QUEUE.md item 17): a
corrupt sleeve or a silent cohort behind a fresh control used to
have no human alert at all. That slice has its own issue, title,
marker and cycle-counted bound, declared in its module; the
control thresholds and the bound above are not moved by it, and a
check where every wallet is healthy prints and writes exactly
what the control-only checker did.

Read-only toward the sample, always: this module never writes
``state/``, never runs a cycle, never touches a thesis, a fee or a
sample (P1 or the robot cohort). Its only writes are the alert
issues and the successor dispatch. Standard library only, and the
health import is lazy, so a broken monitoring import cannot kill
the chain step that keeps the checker alive. Paper trading only.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# One check per hour of sleep: enough for the declared bound above
# (2.5h/6h thresholds), not shorter for vanity. The runner is held
# for the sleep either way -- the same cost the cycle chain already
# pays -- and each run is otherwise seconds of work.
INTERVALO_SEGUNDOS = 3600
WORKFLOW = "alerta-ciclo.yml"
TITULO_ISSUE = "Dead-man's switch: hourly cycle silent"
# Run statuses that mean "a successor already exists".
STATUS_VIVOS = frozenset(
    {"queued", "in_progress", "waiting", "pending", "requested"})
# Alert severity by health status: escalation is late -> dead.
SEVERIDADE = {"atrasado": 1, "relogio": 1,
              "morto": 2, "sem_dados": 2, "ilegivel": 2}
_TENTATIVAS_DISPARO = 3
_ESPERAS_DISPARO = (10, 30)  # seconds between dispatch attempts
_MARCADOR = re.compile(r"<!-- alerta-status: (\w+) -->")
# The workflow token's author identity on the host. This, not the
# public title, is what makes an issue OURS: nobody else can open an
# issue as this login, and every issue this chain (or the rehearsal)
# creates with the workflow token carries it.
AUTOR_DO_WORKFLOW = "github-actions[bot]"
# Open-issue listing, bounded and shared with the rehearsal: ten
# pages plus one probe page (see ``issues_abertas``). A short page
# anywhere proves the whole list was seen -- exactly 1,000 open
# issues included, never misread as "more than 1,000" -- and only
# eleven full pages leave completeness unverified.
POR_PAGINA_ISSUES = 100
MAX_PAGINAS_ISSUES = 10
# The smallest open count that can come back unverified: eleven
# full pages. Below it the list is always seen whole.
ISSUES_SEM_VERIFICACAO = POR_PAGINA_ISSUES * (MAX_PAGINAS_ISSUES + 1)


class ErroApi(RuntimeError):
    """The host API refused or could not be reached. Never swallowed."""


def limite_declarado() -> dict:
    """The alert bound, computed from the constants that run live.

    ``alocacao_do_host`` is named as excluded on purpose: runner
    allocation delay belongs to the host, has no guarantee, and a
    bound that silently includes it would be the same dishonesty
    that reopened R12.
    """
    from simulador.monitoramento import ATRASADO_HORAS, MORTO_HORAS
    intervalo_h = INTERVALO_SEGUNDOS / 3600
    return {
        "intervalo_horas": intervalo_h,
        "atrasado_reportado_ate_horas": ATRASADO_HORAS + intervalo_h,
        "morto_reportado_ate_horas": MORTO_HORAS + intervalo_h,
        "mais": "the run's own work (under a minute, measured) and "
                "host runner-allocation delay (not guaranteed)",
    }


# --- pure decisions (tested without any network) -------------------------

def sucessor_necessario(runs: list[dict], meu_id: int) -> tuple[bool, str]:
    """Dispatch only if no OTHER run of this workflow is alive.

    This is the guard's whole logic: with a successor already queued
    (a schedule that fired during the sleep, a manual dispatch),
    dispatching again is how two chains would be born, so it never
    happens here. Completed runs are history, not successors.
    """
    vivos = [r for r in runs
             if r.get("id") != meu_id
             and r.get("status") in STATUS_VIVOS]
    if vivos:
        outro = vivos[0]
        return False, (f"run {outro.get('id')} is already "
                       f"{outro.get('status')}: it is the sole "
                       f"successor, dispatching nothing")
    return True, "no other live checker run: dispatching the successor"


def do_bot_do_workflow(issue: dict) -> bool:
    """Authored by the workflow token, provably -- anything else is not.

    A missing, null or malformed ``user`` is NOT the bot: the real
    API names an author on every issue, so an authorless record can
    only be a fake or a shape this code does not understand, and the
    safe side of a dead-man's switch is to alert, never to dedup on
    it or write to it.
    """
    autor = issue.get("user")
    return isinstance(autor, dict) \
        and autor.get("login") == AUTOR_DO_WORKFLOW


def issue_do_bot(issues: list[dict], titulo: str) -> dict | None:
    """The open bot-authored issue with this exact title, if any.

    Shared by the real alert and the rehearsal, so the authorship
    rule cannot drift between them. Pull requests never count, and
    a same-title issue from anyone else is skipped, not returned
    and not a blocker -- the caller acts as if it were not there,
    which is also why it is never commented on or closed.
    """
    for issue in issues:
        if "pull_request" in issue:
            continue
        if issue.get("title") == titulo \
                and issue.get("state", "open") == "open" \
                and do_bot_do_workflow(issue):
            return issue
    return None


def issue_de_alerta(issues: list[dict]) -> dict | None:
    """The open alert issue: exact title AND workflow-bot author."""
    return issue_do_bot(issues, TITULO_ISSUE)


def status_registrado(issue: dict) -> str | None:
    achado = _MARCADOR.search(issue.get("body") or "")
    return achado.group(1) if achado else None


def acao_de_alerta(saude: dict, issue: dict | None) -> str:
    """One of criar / escalar / fechar / nada, from health + issue state.

    Healthy closes an open issue (recovery must re-arm the switch);
    silence with no issue creates one; silence already reported at
    the same or higher severity writes nothing (no hourly spam);
    only a real worsening escalates. An issue whose marker is
    missing or unknown escalates rather than staying silent.
    """
    if saude["codigo"] == 0:
        return "fechar" if issue else "nada"
    if issue is None:
        return "criar"
    anterior = SEVERIDADE.get(status_registrado(issue) or "", 0)
    return "escalar" if SEVERIDADE[saude["status"]] > anterior else "nada"


def corpo_da_issue(saude: dict, dono: str,
                   lista_nao_vista_inteira: bool = False) -> str:
    limite = limite_declarado()
    nao_verificada = (
        f"Unverified dedup, named rather than hidden: at least "
        f"{ISSUES_SEM_VERIFICACAO} issues are open, so the bounded "
        f"listing could not see the whole list and an older alert may be "
        f"buried past the bound. This issue was opened anyway -- a "
        f"visible duplicate is noise, a silenced switch is the "
        f"failure this exists to prevent -- and, being the newest, "
        f"it is the one the next check sees first and dedups on.\n\n"
        if lista_nao_vista_inteira else "")
    return (
        f"@{dono} the hourly paper-trading cycle has gone silent.\n\n"
        f"**[{saude['status']}] {saude['leitura']}**\n\n"
        f"{saude.get('conferir', '')}\n\n"
        f"Declared bound: late reported within about "
        f"{limite['atrasado_reportado_ate_horas']}h and dead within "
        f"about {limite['morto_reportado_ate_horas']}h of the last "
        f"recorded cycle, plus {limite['mais']}. This issue was "
        f"opened by the checker chain (OPERACAO.md); it escalates "
        f"once if late becomes dead and closes itself when a cycle "
        f"is recorded again. Closing it by hand while the cycle is "
        f"still silent only makes the next check open a new one.\n\n"
        f"{nao_verificada}"
        f"Paper trading only; no real money is at stake in this "
        f"alert.\n\n<!-- alerta-status: {saude['status']} -->\n")


# --- host API (thin; tests inject a fake with the same ``pedir``) --------

_MAX_RESPOSTA_BYTES = 10 * 1024 * 1024


class ApiHost:
    def __init__(self, token: str, repositorio: str,
                 base: str = "https://api.github.com"):
        partes = urllib.parse.urlsplit(base)
        if partes.scheme not in ("https", "http") or (
            partes.scheme == "http"
            and partes.hostname not in ("127.0.0.1", "localhost", "::1")
        ):
            raise ValueError(
                f"esquema de URL nao permitido para ApiHost: {base!r}")
        self._token = token
        self._repo = repositorio
        self._base = base.rstrip("/")

    def pedir(self, metodo: str, caminho: str, corpo: dict | None = None):
        pedido = urllib.request.Request(
            f"{self._base}/repos/{self._repo}{caminho}",
            method=metodo,
            data=json.dumps(corpo).encode() if corpo is not None else None,
            headers={"Authorization": f"Bearer {self._token}",
                     "Accept": "application/vnd.github+json",
                     "Content-Type": "application/json",
                     "User-Agent": "crypto-trading-robot-simulator-checker"})
        # Read, decode and parse are INSIDE the wrap, on purpose: a
        # 200 that is proxy HTML, a truncated body
        # (http.client.IncompleteRead), non-UTF-8 bytes or a reset
        # mid-read used to escape raw past every ``except ErroApi``
        # -- including the successor step's "guard unverified,
        # dispatch anyway", so one mangled answer killed the chain
        # with no successor. OSError covers URLError, timeouts,
        # resets and TLS failures; ValueError covers the decode and
        # the JSON parse. The request above stays outside: a body
        # this code cannot even serialize is a programming error,
        # not a host failure, and must not be dressed as one.
        try:
            with urllib.request.urlopen(pedido, timeout=30) as resposta:
                bruto = resposta.read(_MAX_RESPOSTA_BYTES + 1)
            if len(bruto) > _MAX_RESPOSTA_BYTES:
                raise ErroApi(
                    f"{metodo} {caminho}: resposta excedeu "
                    f"{_MAX_RESPOSTA_BYTES} bytes")
            texto = bruto.decode()
            return json.loads(texto) if texto.strip() else None
        except (OSError, http.client.HTTPException, ValueError,
                RecursionError) as erro:
            raise ErroApi(f"{metodo} {caminho}: {erro!r}") from erro


def issues_abertas(cliente) -> tuple[list[dict], bool]:
    """Open issues, newest first, and whether the WHOLE list was seen.

    One page used to be the checker's whole world: an alert buried
    behind 100 newer open issues was neither deduped on nor closed
    on recovery. This is the rehearsal's bounded pagination, moved
    here so both callers share one listing and one bound: up to
    ``MAX_PAGINAS_ISSUES`` pages, then one probe page. The probe is
    the honest edge: a short page anywhere has no successor, so it
    proves the whole list was seen -- ten full pages and an empty
    eleventh is exactly 1,000, not "more than 1,000", and a short
    eleventh is likewise the whole list. Only eleven full pages
    (at least ``ISSUES_SEM_VERIFICACAO`` open) return completeness
    False, with everything seen still included. Newest-first is
    requested explicitly, not assumed from a default, because the checker's
    alert-anyway decision leans on a just-created alert being the
    first thing the next check sees. A wrong-shape answer (valid
    JSON that is not a list of issues) is ``ErroApi``, never a raw
    crash past the callers' failure handling. What an incomplete
    list MEANS is the caller's declared decision: the checker
    alerts anyway, naming it; the rehearsal refuses.
    """
    abertas: list[dict] = []
    for pagina in range(1, MAX_PAGINAS_ISSUES + 2):  # +1: the probe
        lote = cliente.pedir(
            "GET", f"/issues?state=open&per_page={POR_PAGINA_ISSUES}"
                   f"&sort=created&direction=desc&page={pagina}")
        if lote is None:
            lote = []
        if not isinstance(lote, list) or not all(
                isinstance(issue, dict) for issue in lote):
            raise ErroApi(f"open-issue listing page {pagina} answered "
                          f"{type(lote).__name__}, not a list of issues")
        abertas.extend(lote)
        if len(lote) < POR_PAGINA_ISSUES:
            return abertas, True  # a short page has no successor
    return abertas, False


# --- the two workflow steps ----------------------------------------------

def verificar_e_alertar(cliente, dono: str, caminho_evolucao: Path,
                        agora: datetime | None = None) -> int:
    """Check first, alert immediately, exit with the health code.

    Runs at the START of the job, before any sleep, so an alert is
    never delayed by the chain's own interval. An API failure while
    alerting (or re-arming) raises ``ErroApi``: the caller turns it
    into a loud non-zero exit, because a silent alert channel is
    the failure this module exists to prevent.

    The control is judged and acted on exactly as before, then
    every recorded wallet against the control's cycles
    (``alerta_carteiras``; the state tree is the control record's
    own directory, so the workflow needs no new path, permission
    or step). Both alerts share the one bounded issue listing and
    the bot-authorship rule, and nothing else: separate titles and
    markers, so neither can mute, escalate or close the other, and
    the rehearsal's title is a third. A check where every wallet
    is healthy and no wallet issue is open prints and writes
    exactly what the control-only checker did -- pinned by test on
    a copy of the live tree, not merely intended. The exit code is
    the worse of the two: a fresh control never greens a dead
    wallet, and a wallet failure never softens the control's code.
    """
    from simulador.alerta_carteiras import (
        PROBLEMAS_LISTADOS,
        TITULO_ISSUE_CARTEIRAS,
        acao_carteiras,
        corpo_da_issue_carteiras,
        linha_aposentadas,
        nome_seguro,
        verificar_carteiras,
    )
    from simulador.alerta_ciclo import verificar
    agora = agora or datetime.now(timezone.utc)
    saude = verificar(caminho_evolucao, agora)
    rotulo = "OK" if saude["codigo"] == 0 else "ALERT"
    print(f"{rotulo} [{saude['status']}] {saude['leitura']}")
    abertas, lista_inteira = issues_abertas(cliente)
    issue = issue_de_alerta(abertas)
    if not lista_inteira:
        # Declared decision, the same survival-over-tidiness rule as
        # the duplicate-chain guard: an alert FOUND in what was seen
        # is certain and acted on normally; silence with none found
        # alerts anyway, naming the unverified dedup in the issue
        # itself (a duplicate is visible noise, a silenced switch is
        # the failure; the new alert is the newest, so the next
        # check sees it first and dedups on it rather than spamming);
        # healthy with none found writes nothing, because an unseen
        # issue cannot be closed -- a buried stale alert can then
        # outlive its silence, which this warning names instead of
        # hiding, and it still cannot mute the next silence while it
        # stays past the bound, since that silence alerts anyway.
        print(f"WARNING: at least {ISSUES_SEM_VERIFICACAO} issues "
              f"open; the bounded listing did not see the whole "
              f"list, so dedup/re-arming past the bound is "
              f"unverified this check", file=sys.stderr)
    carteiras = verificar_carteiras(
        Path(caminho_evolucao).parent, saude.get("instantes", []), agora)
    issue_carteiras = issue_do_bot(abertas, TITULO_ISSUE_CARTEIRAS)
    acao_das_carteiras = acao_carteiras(carteiras, issue_carteiras)
    acao = acao_de_alerta(saude, issue)
    if acao == "criar":
        criada = cliente.pedir("POST", "/issues", {
            "title": TITULO_ISSUE,
            "body": corpo_da_issue(saude, dono,
                                   lista_nao_vista_inteira=not lista_inteira)})
        numero = criada.get("number") if isinstance(criada, dict) else None
        print(f"alert issue opened: #{numero}")
    elif acao == "escalar":
        numero = issue["number"]
        # Body first (the marker is what stops hourly re-escalation),
        # then the mentioning comment that actually notifies.
        cliente.pedir("PATCH", f"/issues/{numero}",
                      {"body": corpo_da_issue(saude, dono)})
        cliente.pedir("POST", f"/issues/{numero}/comments", {"body":
                      f"@{dono} escalated: [{saude['status']}] "
                      f"{saude['leitura']}"})
        print(f"alert issue #{numero} escalated to {saude['status']}")
    elif acao == "fechar":
        numero = issue["number"]
        cliente.pedir("POST", f"/issues/{numero}/comments", {"body":
                      f"Recovered: {saude['leitura']}. Closing; the "
                      f"switch is re-armed."})
        cliente.pedir("PATCH", f"/issues/{numero}", {"state": "closed"})
        print(f"alert issue #{numero} closed on recovery")
    elif acao_das_carteiras == "nada" \
            and not carteiras["problemas"] \
            and not carteiras["nao_verificado"]:
        # The control-only line, only while it is still the whole
        # truth: beside a wallet write it would say "no issue write
        # needed" one line before an issue is opened.
        print("no issue write needed "
              f"({'alert already open' if issue else 'healthy'})")
    if carteiras["nao_verificado"]:
        print(f"WARNING: wallets not checked: "
              f"{carteiras['nao_verificado']}; no wallet alert was "
              f"invented and none was closed as recovered",
              file=sys.stderr)
    problemas = carteiras["problemas"]
    aposentadas = linha_aposentadas(carteiras.get("aposentadas", []))
    if aposentadas:
        # Only when one exists: a healthy check with none retired
        # prints exactly what the control-only checker did.
        print(aposentadas)
    # Every failing wallet, one bounded line each: the issue body
    # and update comment list at most PROBLEMAS_LISTADOS and promise
    # this log names every one, and a log has no host body limit to
    # fit -- but the name is inert, as there (2026-12-18: raw, it
    # carried terminal escapes, a newline could forge a healthy
    # line, and a manifesto name could run to the manifesto's own
    # cap). The reading beside it is already bounded by
    # alerta_carteiras (fixed text, counts, nome_seguro).
    for problema in problemas:
        print(f"ALERT [{problema['status']}] "
              f"{nome_seguro(problema['carteira'])}: "
              f"{problema['leitura']}")
    if acao_das_carteiras == "criar":
        criada = cliente.pedir("POST", "/issues", {
            "title": TITULO_ISSUE_CARTEIRAS,
            "body": corpo_da_issue_carteiras(
                problemas, dono, INTERVALO_SEGUNDOS / 3600,
                lista_nao_vista_inteira=not lista_inteira,
                issues_sem_verificacao=ISSUES_SEM_VERIFICACAO)})
        numero = criada.get("number") if isinstance(criada, dict) else None
        print(f"wallet alert issue opened: #{numero}")
    elif acao_das_carteiras == "atualizar":
        numero = issue_carteiras["number"]
        # Body first (the fingerprint is what stops hourly repeats),
        # then the mentioning comment that actually notifies: the
        # set of failing wallets or a wallet's state changed.
        cliente.pedir("PATCH", f"/issues/{numero}", {"body":
                      corpo_da_issue_carteiras(
                          problemas, dono, INTERVALO_SEGUNDOS / 3600)})
        # Names inert and the list bounded, as in the body: a raw
        # name here carried mentions and markup out of the tree,
        # and an unbounded list could refuse the comment write.
        listados = problemas[:PROBLEMAS_LISTADOS]
        cliente.pedir("POST", f"/issues/{numero}/comments", {"body":
                      f"@{dono} wallet failure changed: "
                      + "; ".join(f"[{p['status']}] "
                                  f"{nome_seguro(p['carteira'])}"
                                  for p in listados)
                      + (f"; and {len(problemas) - len(listados)} "
                         f"more, named in the checker log"
                         if len(problemas) > len(listados) else "")})
        print(f"wallet alert issue #{numero} updated")
    elif acao_das_carteiras == "fechar":
        numero = issue_carteiras["number"]
        cliente.pedir("POST", f"/issues/{numero}/comments", {"body":
                      f"Recovered: every recorded wallet "
                      f"({carteiras['verificadas']} checked) is "
                      f"recording cycles again. Closing; the wallet "
                      f"switch is re-armed."})
        cliente.pedir("PATCH", f"/issues/{numero}", {"state": "closed"})
        print(f"wallet alert issue #{numero} closed on recovery")
    elif problemas:
        print("wallet alert already open and unchanged; no write")
    if saude["codigo"]:
        print(saude.get("conferir", ""))
    print("Paper trading only; no real money is at stake in this alert.")
    return max([saude["codigo"]]
               + [p["codigo"] for p in problemas])


def agendar_proximo(cliente, meu_id: int, dormir=time.sleep,
                    intervalo: int = INTERVALO_SEGUNDOS) -> int:
    """Sleep one interval, then ensure exactly one successor.

    Exit 0: a successor exists (dispatched here, or already alive).
    Exit 3: successor dispatched but the duplicate guard could not
    be verified -- chain alive, failure visible. Exit 4: no
    successor could be dispatched after bounded retries; the kept
    hourly schedule is the bootstrap that must resurrect the chain,
    and this run is red saying so.
    """
    dormir(intervalo)
    guarda_verificada = True
    try:
        if not meu_id:
            # Without our own run id the guard would read THIS run
            # as an already-alive successor and the chain would die
            # quietly; unverified-and-dispatch is the safe side.
            raise ErroApi("run id unknown")
        resposta = cliente.pedir(
            "GET", f"/actions/workflows/{WORKFLOW}/runs?per_page=20")
        runs = resposta.get("workflow_runs") \
            if isinstance(resposta, dict) else None
        if not isinstance(runs, list) or not all(
                isinstance(run, dict) for run in runs):
            # Valid JSON of the wrong shape is an unverified guard,
            # not a raw crash with no successor.
            raise ErroApi("run listing answered an unexpected shape")
        necessario, motivo = sucessor_necessario(runs, meu_id)
        print(f"duplicate guard: {motivo}")
        if not necessario:
            return 0
    except ErroApi as erro:
        guarda_verificada = False
        print(f"WARNING: duplicate guard unverified ({erro}); "
              f"dispatching anyway -- the concurrency group still "
              f"caps the chain at one running + one pending",
              file=sys.stderr)
    ultimo_erro = None
    for tentativa in range(_TENTATIVAS_DISPARO):
        try:
            cliente.pedir("POST",
                          f"/actions/workflows/{WORKFLOW}/dispatches",
                          {"ref": "main"})
            print("next checker dispatched")
            return 0 if guarda_verificada else 3
        except ErroApi as erro:
            ultimo_erro = erro
            print(f"dispatch attempt {tentativa + 1}/"
                  f"{_TENTATIVAS_DISPARO} failed: {erro}",
                  file=sys.stderr)
            if tentativa < len(_ESPERAS_DISPARO):
                dormir(_ESPERAS_DISPARO[tentativa])
    print(f"ERROR: no successor dispatched ({ultimo_erro}); the "
          f"hourly schedule must bootstrap the chain again",
          file=sys.stderr)
    return 4


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Checker chain: alert on cycle silence, then "
                    "keep exactly one checker alive")
    sub = parser.add_subparsers(dest="passo", required=True)
    conferir = sub.add_parser("verificar-e-alertar")
    conferir.add_argument("--evolucao", type=Path,
                          default=Path("state/evolucao.csv"))
    sub.add_parser("agendar-proximo")
    args = parser.parse_args(argv)
    token = os.environ.get("GH_TOKEN", "")
    repositorio = os.environ.get("GITHUB_REPOSITORY", "")
    dono = os.environ.get("GITHUB_REPOSITORY_OWNER", "")
    if not token or not repositorio or (args.passo == "verificar-e-alertar"
                                        and not dono):
        print("ERROR: GH_TOKEN / GITHUB_REPOSITORY / "
              "GITHUB_REPOSITORY_OWNER missing: the alert channel "
              "cannot work, failing loud", file=sys.stderr)
        return 3
    cliente = ApiHost(token, repositorio,
                      os.environ.get("GITHUB_API_URL",
                                     "https://api.github.com"))
    try:
        if args.passo == "verificar-e-alertar":
            return verificar_e_alertar(cliente, dono, args.evolucao)
        meu_id = int(os.environ.get("GITHUB_RUN_ID", "0"))
        return agendar_proximo(cliente, meu_id)
    except ErroApi as erro:
        print(f"ERROR: host API failure: {erro}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
