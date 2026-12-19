"""Per-wallet silence: the alert the control wallet cannot give.

Why this exists (DATED_QUEUE.md item 17, 2026-12-18). The checker
chain (``alerta_cadeia``) watched only the control wallet. With
per-wallet isolation in the cycle, a corrupt sleeve loses only
itself and keeps the run red every hour -- but a red self-dispatched
run notifies nobody (the host notifies whoever triggered it: its
own bot), the cohort fails open behind its own guard, and the
checker saw a fresh control and stayed green. Proven on the base
before this module: a sleeve six control cycles behind read
"OK ... no issue write needed", exit 0, no write. Sleeve or cohort
silence had no human alert.

What the committed record proves, and the design that follows it:

- **Every wallet records every cycle it runs, trade or no trade.**
  A sleeve writes one ``evolucao.csv`` row per cycle; a cohort
  wallet writes one ``ciclos.jsonl`` line per cycle. Standing still
  is recorded, not silent: suspended shorts, a governor pause, a
  kill switch refusing trades, weekly DCA, no signal and refused
  intents all still produce that cycle's row. So a missing row is
  never a thesis choosing to do nothing.
- **All wallets in one cycle share one timestamp** (the cycle's
  single ``agora``; the live record shows the control, every sleeve
  and every cohort wallet on the same instant). Silence is therefore
  judged *relative to the control's recorded cycles*, never against
  the wall clock: host jitter, a total price-source outage and a
  stopped scheduler move every wallet together and stay the control
  alert's job, with its 2.5h/6h bound untouched. No new wall-clock
  threshold is invented here.
- **One missed control cycle can be legitimate; two cannot.** Every
  wallet refuses a cycle starting under the same minimum interval
  after its own last one (``ciclo_idempotente``, the duplicate
  guard). If the control failed a cycle the sleeves recorded, an
  early retry can be accepted by the control and refused, correctly,
  by every sleeve: one control cycle ahead, nobody broken. But the
  next control cycle starts at least that same minimum interval
  after the retry, hence more than the minimum after the sleeve's
  last row, so a healthy sleeve must record it. Whatever the
  minimum's value, two control cycles after a wallet's last row
  prove that wallet did not run a cycle it was offered. That is the
  alert line (``CICLOS_PERDIDOS_ALERTA``), derived, not tuned.
  Escalation at six missed control cycles
  (``CICLOS_PERDIDOS_MORTO``) mirrors the control's own reasoning --
  six missed hourly cycles is a stopped system, not jitter -- in
  the unit this record actually proves, cycles, not hours.

Declared bound: a wallet failure is reported at the first checker
check after the second control cycle it missed is committed -- at
most one checker interval (``alerta_cadeia.INTERVALO_SEGUNDOS``)
plus the run's own work and host runner-allocation delay, which is
not guaranteed, exactly as the control bound already declares.
There is deliberately no bound in hours from the wallet's last row:
if the control itself stops, no further control cycles exist to
miss, and the control alert is the human alert for the whole tree.
An unreadable, missing or empty record for a wallet that exists,
and a timestamp in the future, alert at the first check that sees
them, with no cycle counting.

One aggregated issue, not one per wallet: a cohort that stops whole
is one failure a human should read once, naming every wallet, not
fourteen mentions. Its title and marker are its own, so it can
neither mute nor be closed by the control alert or the rehearsal,
and dedup still requires the workflow bot as author (the caller
looks it up with ``alerta_cadeia.issue_do_bot``). The marker is a
fingerprint of *which wallets, in which state* -- never of ages or
missed counts -- so an unchanged failure writes nothing hour after
hour, while a wallet joining, worsening past the six-cycle line,
changing state or recovering beside wallets still down updates the
issue instead of hiding behind the first failure. Recovery of the
last wallet closes it and re-arms the switch.

Expected wallets come from the committed record alone: the sleeve
directories that exist, and the cohort manifesto's theses plus
rulers. The strategy code is never imported -- a checker that
imports the agent dies of exactly the broken-strategy failure it
exists to report, and the checker installs nothing. The price,
named rather than hidden:

- a sleeve declared in code that never recorded a directory, and a
  sleeve directory deleted whole, are **not detectable** here; a
  committed sleeve registry (the cohort manifesto's counterpart)
  would close that, and is left open as its own slice, not invented
  inside an alert;
- a wallet retired in code whose directory remains, a cohort thesis
  stopped on version drift, and the cohort switched off by
  environment all read as silence, because the record carries no
  retirement or operator-off registry. Alerting is the safe side --
  each is a wallet that stopped without a dated record saying so --
  and a retirement registry is a policy decision left open, never a
  guess in this module;
- only each wallet's *last* row is judged, from a bounded tail
  (``_CAUDA_MAXIMA_BYTES``; the whole tape is never read). Earlier
  corruption, wrong values, a boolean cash or a wallet that records
  fresh rows with nonsense inside are **not** this check's claim:
  it proves a cycle was recorded, not that the cycle was right.
  Tape validation by name is its own dated slice;
- with no control timestamps at all (unreadable or empty control),
  relative silence is unverifiable: nothing is claimed, no wallet
  issue is closed on a guess, and the control alert already has a
  human looking at the tree.

The cohort before birth (no ``coorte_robo/`` at all) is not a
failure; a cohort directory without its manifesto, a corrupt
manifesto, a manifesto name that would escape the cohort directory,
and a manifesto wallet with no tape are. Read-only always: this
module never writes ``state/``, never runs a cycle, never touches
the network; the only writes are the caller's issue calls. Standard
library only. Paper trading only.
"""
from __future__ import annotations

import bisect
import csv
import hashlib
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from simulador.alerta_ciclo import CODIGOS
from simulador.texto_recusa import texto_inerte

TITULO_ISSUE_CARTEIRAS = ("Dead-man's switch: wallet silence "
                          "or failure")
# Derived in the module docstring: one missed control cycle is the
# duplicate guard's legitimate asymmetry, two are proof; six mirror
# the control's "six missed cycles is a stopped system".
CICLOS_PERDIDOS_ALERTA = 2
CICLOS_PERDIDOS_MORTO = 6
# Bounded tail per wallet, the cohort tape's own tail window
# (coorte_livro._CAUDA_BYTES): a last line that does not fit it is
# already a record the cycle itself refuses, so it alerts by name
# instead of making an hourly checker read a tape without a cap.
_CAUDA_MAXIMA_BYTES = 1024 * 1024
_CAUDA_INICIAL_BYTES = 64 * 1024
_MARCADOR = re.compile(r"<!-- alerta-carteiras: ([0-9a-f]{64}) -->")
# The host refuses an issue body past 65,536 characters, and a
# refused write is no alert at all (measured 2026-12-18: 500
# wallets rendered 117,794 characters, one long manifesto name
# 91,936). Names are capped for display and at most this many
# wallets are listed, with the omitted count named; the marker
# fingerprint always covers the whole set.
_NOME_MAXIMO = 80
PROBLEMAS_LISTADOS = 100


def _nome_seguro(nome: str) -> str:
    """A directory name as inert issue text, never markup.

    Wallet names are the project's own, but a name is still text read
    from a tree: backticks, comment markers and control characters
    cannot break out of the line -- or forge this module's marker --
    through it.
    """
    # Cut before the scan (2026-12-18): a manifesto name can run to
    # the manifesto's 1 MiB cap and the log, issue and refusal each
    # render it, so scanning whole what will never be shown was the
    # pathological cost. Exact, not approximate: the mapping below
    # is one character to one, so the kept prefix renders byte for
    # byte as the whole-string version did (oracle in the tests).
    cortado = len(nome) > _NOME_MAXIMO
    if cortado:
        nome = nome[:_NOME_MAXIMO - 3]
    limpo = texto_inerte(nome)   # the shared one-to-one map
    return limpo + "..." if cortado else limpo or "?"


# The chain's update comment owes a wallet name the same treatment
# as the issue body (2026-12-18: it carried names raw, mentions,
# backticks and all).
nome_seguro = _nome_seguro


def _problema(carteira: str, status: str, leitura: str,
              ciclos_perdidos: int | None = None,
              ultimo_ciclo: str | None = None) -> dict:
    return {"carteira": carteira, "status": status,
            "codigo": CODIGOS[status], "leitura": leitura,
            "ciclos_perdidos": ciclos_perdidos,
            "ultimo_ciclo": ultimo_ciclo}


def _instante(texto) -> datetime | None:
    if not isinstance(texto, str) or not texto.strip():
        return None
    try:
        quando = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError:
        return None
    return quando if quando.tzinfo else quando.replace(
        tzinfo=timezone.utc)


def _cauda(caminho: Path) -> tuple[bytes, bool] | None:
    """(tail bytes holding the whole last line, truncated?), or None.

    None means the last line alone exceeds the declared window.
    Grows from 64 KiB only while the last line's start is not in
    hand, so the ordinary check reads kilobytes per wallet however
    old the tape gets -- never the whole record.
    """
    tamanho = caminho.stat().st_size
    janela = _CAUDA_INICIAL_BYTES
    while True:
        inicio = max(0, tamanho - janela)
        with caminho.open("rb") as f:
            f.seek(inicio)
            dados = f.read()
        if inicio == 0 or b"\n" in dados.rstrip(b"\r\n"):
            return dados, inicio > 0
        if janela >= _CAUDA_MAXIMA_BYTES:
            return None
        janela = min(janela * 4, _CAUDA_MAXIMA_BYTES)


def _ultima_linha(caminho: Path) -> tuple[str | None, str | None]:
    """(last non-empty line, problem status) for one wallet record.

    Exactly one of the two is set, except that an empty file is
    ``sem_dados``. ``OSError`` (missing, a directory where the file
    belongs, unreadable) is the caller's to name, because only the
    caller knows whether absence is the story.
    """
    cauda = _cauda(caminho)
    if cauda is None:
        return None, "ilegivel"
    dados, cortado = cauda
    if cortado:
        dados = dados.split(b"\n", 1)[1]  # first fragment is half a line
    try:
        texto = dados.decode("utf-8")
    except UnicodeDecodeError:
        return None, "ilegivel"
    linhas = [l for l in texto.splitlines() if l.strip()]
    return (linhas[-1], None) if linhas else (None, "sem_dados")


def _ultimo_de_csv(caminho: Path) -> tuple[datetime | None, str | None, str]:
    """(last cycle instant, problem status, detail) from evolucao.csv.

    The last row is the wallet's claim: a final row whose timestamp
    does not parse alerts as unreadable instead of being skipped in
    favour of an older row, because a record rotting at its end is
    the failure, not a row to step over. The header is read from the
    file's first line, so the timestamp column is found by name.
    """
    with caminho.open("rb") as f:
        cabecalho_bruto = f.readline(_CAUDA_INICIAL_BYTES)
    if not cabecalho_bruto.strip():
        return None, "sem_dados", "the record is empty"
    try:
        cabecalho = next(csv.reader(
            io.StringIO(cabecalho_bruto.decode("utf-8"))))
    except (UnicodeDecodeError, csv.Error, StopIteration):
        return None, "ilegivel", "the header does not parse"
    if "quando" not in cabecalho:
        return None, "ilegivel", "the header has no 'quando' column"
    linha, problema = _ultima_linha(caminho)
    if problema:
        return None, problema, ("no cycle row" if problema == "sem_dados"
                                else "the last row is unreadable or "
                                     "exceeds the tail window")
    if linha == cabecalho_bruto.decode("utf-8").strip():
        return None, "sem_dados", "a header and no cycle row"
    try:
        campos = next(csv.reader(io.StringIO(linha)))
    except (csv.Error, StopIteration):
        return None, "ilegivel", "the last row does not parse as CSV"
    indice = cabecalho.index("quando")
    instante = _instante(campos[indice]) if indice < len(campos) else None
    if instante is None:
        return None, "ilegivel", "the last row has no valid timestamp"
    return instante, None, ""


def _ultimo_de_jsonl(caminho: Path, tese: str
                     ) -> tuple[datetime | None, str | None, str]:
    """(last cycle instant, problem status, detail) from ciclos.jsonl.

    Only the cycle key and the wallet's identity are judged: that a
    cycle was recorded for *this* wallet. The values inside the line
    are tape validation's claim, never this check's (module
    docstring). A truncated final line alerts here and closes itself
    when the next cycle redoes it, rather than reading as fresh.
    """
    linha, problema = _ultima_linha(caminho)
    if problema:
        return None, problema, ("no cycle line" if problema == "sem_dados"
                                else "the last line is unreadable or "
                                     "exceeds the tail window")
    try:
        registro = json.loads(linha)
    except (ValueError, RecursionError):
        return None, "ilegivel", "the last cycle line does not parse"
    if not isinstance(registro, dict):
        return None, "ilegivel", "the last cycle line is not an object"
    if registro.get("tese") != tese:
        return None, "ilegivel", (
            f"the last cycle line names thesis "
            f"{_nome_seguro(str(registro.get('tese')))!r}, not this wallet")
    instante = _instante(registro.get("chave"))
    if instante is None:
        return None, "ilegivel", "the last cycle line has no valid cycle key"
    return instante, None, ""


def _ciclos_perdidos(controle: list[datetime],
                     instante: datetime) -> int:
    """Control cycles strictly after ``instante``, by bisect.

    ``controle`` is sorted -- ``verificar_carteiras`` sorts and
    deduplicates it before any wallet is judged, so a shuffled or
    repeated control record reaches here clean. ``bisect_right``
    skips every instant equal to the wallet's own, which is exactly
    the base scan's ``c > instante``: proven identical to that scan
    kept verbatim as a test oracle, exhaustively over small sorted
    lists with duplicates and on the edges (empty, equal, before,
    after). What it erases is the product term alone -- the base
    scanned every control instant per wallet (33 wallets x 43,800
    hourly instants, 70 ms CPU measured when this was named), so an
    hourly checker paid more every year for the same answer.
    """
    return len(controle) - bisect.bisect_right(controle, instante)


def _julgar(carteira: str, instante: datetime | None, status: str | None,
            detalhe: str, controle: list[datetime],
            agora: datetime) -> dict | None:
    """One wallet against the control's cycles: a problem, or None."""
    if status:
        return _problema(carteira, status,
                         f"{detalhe}: health is unknown, which is an "
                         f"alert, not a pass")
    if instante > agora:
        horas = (instante - agora).total_seconds() / 3600
        return _problema(
            carteira, "relogio",
            f"last cycle is {horas:.1f}h in the FUTURE: clock or "
            f"timezone trouble, and its own duplicate guard refuses "
            f"cycles until time catches up",
            ultimo_ciclo=instante.isoformat())
    perdidos = _ciclos_perdidos(controle, instante)
    if perdidos < CICLOS_PERDIDOS_ALERTA:
        return None  # current, ahead, or the guard's one legit cycle
    morto = perdidos >= CICLOS_PERDIDOS_MORTO
    return _problema(
        carteira, "morto" if morto else "atrasado",
        f"no cycle recorded for the last {perdidos} control "
        f"cycle(s) (last own cycle {instante.isoformat()}, control "
        f"last {controle[-1].isoformat()}): "
        + ("a stopped wallet, not jitter" if morto else
           "past the one cycle the duplicate guard can explain"),
        ciclos_perdidos=perdidos, ultimo_ciclo=instante.isoformat())


def _carteira_de_arquivo(carteira: str, caminho: Path, ler,
                         controle, agora) -> dict | None:
    """One wallet's record file, every failure named, none raised.

    A symlink is refused rather than followed: the committed record
    is regular files, and a checker must not be walked out of the
    state tree by the tree it is checking.
    """
    try:
        if caminho.is_symlink():
            return _problema(carteira, "ilegivel",
                             "the record is a symlink, not a committed "
                             "regular file: refused, never followed")
        instante, status, detalhe = ler(caminho)
    except FileNotFoundError:
        return _problema(carteira, "sem_dados",
                         f"no record at {caminho.name}: a wallet that "
                         f"exists and never recorded, or whose record "
                         f"was removed")
    except (OSError, ValueError) as erro:
        # ValueError: an embedded NUL from a manifesto name crashed
        # the whole checker -- control alert included -- instead of
        # alerting this wallet (2026-12-18). The symlink probe is
        # inside the wrap for the same reason (2026-12-18, later): a
        # manifesto name past the filesystem's component limit
        # raises OSError out of is_symlink itself, so the giant name
        # crashed the checker before any alert could name it.
        return _problema(carteira, "ilegivel",
                         f"cannot read {caminho.name} "
                         f"({type(erro).__name__}): health is unknown, "
                         f"which is an alert, not a pass")
    return _julgar(carteira, instante, status, detalhe, controle, agora)


def _sleeves(estado: Path, controle, agora) -> tuple[int, list[dict]]:
    pasta = estado / "sleeves"
    if not pasta.exists():
        return 0, []  # no sleeves recorded yet is not a failure
    if pasta.is_symlink() or not pasta.is_dir():
        return 0, [_problema("sleeves", "ilegivel",
                             "sleeves is not a committed directory")]
    try:
        diretorios = sorted(pasta.iterdir(), key=lambda p: p.name)
    except OSError as erro:
        return 0, [_problema("sleeves", "ilegivel",
                             f"cannot list sleeves "
                             f"({type(erro).__name__}): health is "
                             f"unknown, which is an alert, not a pass")]
    problemas, verificadas = [], 0
    for diretorio in diretorios:
        if not diretorio.is_dir() and not diretorio.is_symlink():
            continue  # a stray file is not a wallet
        verificadas += 1
        carteira = f"sleeve/{diretorio.name}"
        if diretorio.is_symlink():
            problemas.append(_problema(
                carteira, "ilegivel",
                "the wallet directory is a symlink, not a committed "
                "record: refused, never followed"))
            continue
        problema = _carteira_de_arquivo(
            carteira, diretorio / "evolucao.csv", _ultimo_de_csv,
            controle, agora)
        if problema:
            problemas.append(problema)
    return verificadas, problemas


def _coorte(estado: Path, controle, agora) -> tuple[int, list[dict]]:
    pasta = estado / "coorte_robo"
    if not pasta.exists():
        return 0, []  # before birth: no cohort, no failure
    if pasta.is_symlink() or not pasta.is_dir():
        return 0, [_problema("cohort", "ilegivel",
                             "coorte_robo is not a committed directory")]
    manifesto = pasta / "manifesto.json"
    if manifesto.is_symlink():
        return 0, [_problema("cohort/manifesto", "ilegivel",
                             "the manifesto is a symlink: refused, "
                             "never followed")]
    try:
        if manifesto.stat().st_size > _CAUDA_MAXIMA_BYTES:
            return 0, [_problema("cohort/manifesto", "ilegivel",
                                 "the manifesto exceeds the declared "
                                 "tail window: no registry is that large")]
        dados = json.loads(manifesto.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return 0, [_problema(
            "cohort/manifesto", "sem_dados",
            "the cohort directory exists with no manifesto: born "
            "wallets with no registry, or a registry removed")]
    except (OSError, UnicodeDecodeError, ValueError, RecursionError):
        return 0, [_problema("cohort/manifesto", "ilegivel",
                             "the manifesto does not parse: which "
                             "wallets should exist is unknown")]
    nomes = []
    if isinstance(dados, dict):
        for chave in ("teses", "reguas"):
            valor = dados.get(chave)
            if isinstance(valor, list):
                nomes.extend(valor)
            elif valor is not None:
                nomes = None
                break
    else:
        nomes = None
    if not nomes:
        return 0, [_problema("cohort/manifesto", "ilegivel",
                             "the manifesto names no theses or rulers "
                             "in the shape the cohort writes")]
    problemas, verificadas, vistos = [], 0, set()
    for nome in nomes:
        if not isinstance(nome, str) or nome in vistos:
            problemas.append(_problema(
                "cohort/manifesto", "ilegivel",
                "the manifesto repeats a wallet or names one that is "
                "not text"))
            continue
        vistos.add(nome)
        verificadas += 1
        carteira = f"cohort/{nome}"
        if nome in ("", ".", "..") or "/" in nome or "\\" in nome \
                or "\x00" in nome:
            problemas.append(_problema(
                carteira, "ilegivel",
                "the manifesto name would escape the cohort "
                "directory: refused, never read"))
            continue
        problema = _carteira_de_arquivo(
            carteira, pasta / nome / "ciclos.jsonl",
            lambda c, n=nome: _ultimo_de_jsonl(c, n), controle, agora)
        if problema:
            problemas.append(problema)
    return verificadas, problemas


def verificar_carteiras(estado: Path, instantes_controle: list[datetime],
                        agora: datetime) -> dict:
    """Every recorded wallet against the control's cycles, read-only.

    ``nao_verificado`` is set instead of guessing when the control
    has no timestamps: the caller then claims nothing and, above
    all, closes no open wallet issue as "recovered".
    """
    controle = sorted(set(instantes_controle))
    if not controle:
        return {"verificadas": 0, "problemas": [],
                "nao_verificado": "the control record has no cycle "
                                  "timestamps, so relative wallet "
                                  "silence is unverifiable this check"}
    total, problemas = 0, []
    for conferir in (_sleeves, _coorte):
        quantas, achados = conferir(Path(estado), controle, agora)
        total += quantas
        problemas.extend(achados)
    return {"verificadas": total, "problemas": problemas,
            "nao_verificado": None}


# --- the one aggregated issue (pure decisions; the caller writes) --------

def impressao_digital(problemas: list[dict]) -> str:
    """Which wallets, in which state -- never ages or counts.

    That exclusion is the no-spam rule: a wallet missing its third,
    fourth and fifth cycle is the same failure already reported, so
    nothing is written; crossing to six changes its state, a new
    wallet changes the set, and either updates the issue.
    """
    retrato = sorted((p["carteira"], p["status"]) for p in problemas)
    return hashlib.sha256(
        # surrogatepass: a sleeve directory whose name is not UTF-8
        # arrives with surrogates and crashed the fingerprint --
        # hence the alert -- instead of being named (2026-12-18).
        json.dumps(retrato, ensure_ascii=False).encode(
            "utf-8", "surrogatepass")
    ).hexdigest()


def acao_carteiras(resultado: dict, issue: dict | None) -> str:
    """One of criar / atualizar / fechar / nada.

    Unverified is always ``nada``: no alert invented from a control
    that cannot be read, and no recovery claimed either. An issue
    whose marker is missing updates rather than staying silent.
    """
    if resultado.get("nao_verificado"):
        return "nada"
    problemas = resultado["problemas"]
    if not problemas:
        return "fechar" if issue else "nada"
    if issue is None:
        return "criar"
    achado = _MARCADOR.search(issue.get("body") or "")
    if achado and achado.group(1) == impressao_digital(problemas):
        return "nada"
    return "atualizar"


def corpo_da_issue_carteiras(problemas: list[dict], dono: str,
                             intervalo_horas: float,
                             lista_nao_vista_inteira: bool = False,
                             issues_sem_verificacao: int = 0) -> str:
    linhas = "\n".join(
        f"- **[{p['status']}] `{_nome_seguro(p['carteira'])}`** -- "
        f"{p['leitura']}" for p in problemas[:PROBLEMAS_LISTADOS])
    if len(problemas) > PROBLEMAS_LISTADOS:
        linhas += (f"\n- ... and {len(problemas) - PROBLEMAS_LISTADOS} "
                   f"more failing wallet(s) not listed, so this body "
                   f"fits the host's issue limit; the checker log "
                   f"names every one, and the marker below covers "
                   f"the whole set")
    nao_verificada = (
        f"Unverified dedup, named rather than hidden: at least "
        f"{issues_sem_verificacao} issues are open, so the bounded "
        f"listing could not see the whole list and an older wallet "
        f"alert may be buried past the bound. This issue was opened "
        f"anyway -- a visible duplicate is noise, a silenced switch "
        f"is the failure this exists to prevent.\n\n"
        if lista_nao_vista_inteira else "")
    return (
        f"@{dono} a paper-trading wallet stopped recording cycles "
        f"while the control wallet kept going -- or its record "
        f"cannot be read. A red self-dispatched cycle run notifies "
        f"nobody, so this issue is the alert.\n\n"
        f"{linhas}\n\n"
        f"How this is judged, from the committed record alone: every "
        f"wallet records every cycle it runs, trade or no trade "
        f"(suspended shorts, a governor pause, a kill switch and no "
        f"signal all still write that cycle's row), and all wallets "
        f"in one cycle share one timestamp. One missed control cycle "
        f"is the duplicate guard's legitimate asymmetry; "
        f"{CICLOS_PERDIDOS_ALERTA} prove the wallet did not run a "
        f"cycle it was offered, and {CICLOS_PERDIDOS_MORTO} read as "
        f"stopped. Declared bound: reported at the first checker "
        f"check after the second missed control cycle is committed, "
        f"at most {intervalo_horas}h of checker interval plus the "
        f"run's own work and host runner-allocation delay (not "
        f"guaranteed). If the control itself stops, the control "
        f"alert owns the whole tree; this issue never replaces it. "
        f"Only each wallet's last row is judged: this proves a cycle "
        f"was or was not recorded, not that its values are right, "
        f"and the record carries no retirement registry, so a wallet "
        f"retired or switched off without a dated record reads as "
        f"silence here on purpose.\n\n"
        f"What to check, in order: (1) the cycle runs' logs -- a "
        f"failed wallet is named there with its cause, and a cohort "
        f"thesis stopped on version drift says so; (2) the named "
        f"wallet's committed record for corruption; (3) whether the "
        f"wallet was retired or the cohort switched off without a "
        f"dated record. This issue updates when the set of failing "
        f"wallets or a wallet's state changes, writes nothing while "
        f"the same failure merely ages, and closes itself when every "
        f"wallet records again. Closing it by hand while a wallet is "
        f"still down only makes the next check open a new one.\n\n"
        f"{nao_verificada}"
        f"Paper trading only; no real money is at stake in this "
        f"alert.\n\n<!-- alerta-carteiras: "
        f"{impressao_digital(problemas)} -->\n")
