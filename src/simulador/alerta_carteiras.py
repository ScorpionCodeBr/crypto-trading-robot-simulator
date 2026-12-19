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
directories that exist, the committed registry below, and the cohort
manifesto's theses plus rulers. The strategy code is never imported
-- a checker that imports the agent dies of exactly the
broken-strategy failure it exists to report, and the checker installs
nothing.

The two registries item 17 left open, built 2026-12-18 as one
committed file, ``state/registro_carteiras.json`` -- in the state
root, never inside ``sleeves/``, so deleting that directory whole
cannot delete the record that names it:

- **Sleeves.** Each code-declared live sleeve, with the instant it
  has been expected since. The roster is generated from the strategy
  code (``scripts/gerar_registro_carteiras.py``) and a test pins it
  to that code exactly, roster and order, so adding a sleeve without
  the registry is red in CI instead of a silent hole here -- and
  candidates declared in code but never live, like the cohort's
  conditional thesis in its manifesto, are expected by nobody. A
  registered sleeve with no directory alerts once two control cycles
  after its expected-since have been offered, the same derived line
  every wallet gets: the first cycle after a registration may have
  checked out before it landed, the second cannot explain itself.
  Never-recorded and deleted-whole are the same reading, named as
  both, because the record cannot tell them apart. A recorded
  directory nobody registered is still judged for silence: the
  registry adds the expected, it never subtracts the recorded.
- **Retirements.** A dated entry per retired or switched-off wallet
  (``sleeve/<name>`` or ``cohort/<name>``, the effective instant, a
  reason -- never the control, whose silence is the tree's). It
  answers *silence only*: a retired wallet's missed cycles alert
  nobody and it is named as retired, while a missing or unreadable
  record, a future row, and a row recorded after the retirement are
  still named problems a retirement never launders. An entry naming
  no known wallet is a problem beside whatever its typo failed to
  silence, so an entry lives while the wallet's registry, manifesto
  or directory entry does; cleaning a wallet out whole is one dated
  change that removes all of them. The effective instant is the
  switch-off's own, at or after it lands, so a cycle already in
  flight started before it.

The registry is read strictly and distrusted whole: a missing file
beside recorded wallets, a symlink, a file past the manifesto's own
1 MiB cap, or any malformation (shape, typo'd or extra key, escaping
name, duplicate, unparseable instant, reasonless retirement) is one
named ``registro`` problem, and a malformed registry suppresses
nothing and expects nothing -- every recorded wallet is still judged
exactly as before it existed. Before birth (no sleeves, no cohort)
its absence is not a failure. What still cannot be seen, named
rather than hidden:

- the registry, ``sleeves/`` and the cohort deleted together read as
  before birth; the CI test above is what refuses that tree, not this
  checker. A cohort thesis stopped on version drift, or the cohort
  switched off by environment, still reads as silence until a dated
  retirement entry says otherwise -- alerting is the safe side;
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
# The committed sleeve + retirement registry (module docstring), in
# the state root. "registro" is this module's own status -- a registry
# that cannot be trusted, or a wallet contradicting it -- at the
# unreadable code, without widening the control's CODIGOS.
REGISTRO_CARTEIRAS = "registro_carteiras.json"
_CODIGOS = {**CODIGOS, "registro": 2}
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
            "codigo": _CODIGOS[status], "leitura": leitura,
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
            agora: datetime,
            aposentada_em: datetime | None = None) -> dict | None:
    """One wallet against the control's cycles: a problem, or None.

    A dated retirement answers silence only (module docstring): the
    unreadable and future readings above it are untouched, and a row
    recorded after the retirement is its own named anomaly.
    """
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
    if aposentada_em is not None:
        if instante > aposentada_em:
            return _problema(
                carteira, "registro",
                f"recorded a cycle at {instante.isoformat()}, after "
                f"its dated retirement at "
                f"{aposentada_em.isoformat()}: either the wallet is "
                f"running again or the registry is wrong, and neither "
                f"is a silence to swallow",
                ultimo_ciclo=instante.isoformat())
        return None  # retired: missed cycles are the dated record's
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
                         controle, agora,
                         aposentada_em=None) -> dict | None:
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
    return _julgar(carteira, instante, status, detalhe, controle, agora,
                   aposentada_em)


def _nome_de_registro(nome) -> bool:
    """One path component, the manifesto's own escape rule."""
    return (isinstance(nome, str) and nome not in ("", ".", "..")
            and "/" not in nome and "\\" not in nome and "\x00" not in nome)


def _registro_malformado(dados):
    """(sleeves by name, retirements by wallet), or a fixed refusal.

    Strict on purpose, and the refusal is fixed text: a name or reason
    read from the tree never rides into a reading raw (the wallet
    field is what callers render inert). Any malformation distrusts
    the whole file -- a registry half believed is how a typo silences
    a wallet.
    """
    if not isinstance(dados, dict) \
            or set(dados) - {"rotulo", "sleeves", "aposentadas"} \
            or not {"sleeves", "aposentadas"} <= set(dados) \
            or not isinstance(dados["sleeves"], list) \
            or not isinstance(dados["aposentadas"], list):
        return "not an object with exactly the sleeves and " \
               "aposentadas lists (and an optional rotulo)"
    sleeves = {}
    for entrada in dados["sleeves"]:
        if not isinstance(entrada, dict) \
                or set(entrada) != {"nome", "esperada_desde"} \
                or not _nome_de_registro(entrada["nome"]) \
                or entrada["nome"] in sleeves \
                or _instante(entrada["esperada_desde"]) is None:
            return "a sleeve entry is misshapen, escapes the sleeves " \
                   "directory, repeats a sleeve, or has no valid " \
                   "expected-since instant"
        sleeves[entrada["nome"]] = _instante(entrada["esperada_desde"])
    aposentadas = {}
    for entrada in dados["aposentadas"]:
        carteira = entrada.get("carteira") \
            if isinstance(entrada, dict) else None
        prefixo, _, nome = carteira.partition("/") \
            if isinstance(carteira, str) else ("", "", "")
        if not isinstance(entrada, dict) \
                or set(entrada) != {"carteira", "aposentada_em", "motivo"} \
                or prefixo not in ("sleeve", "cohort") \
                or not _nome_de_registro(nome) \
                or carteira in aposentadas \
                or _instante(entrada["aposentada_em"]) is None \
                or not isinstance(entrada["motivo"], str) \
                or not entrada["motivo"].strip():
            return "a retirement entry is misshapen, names no " \
                   "sleeve/<name> or cohort/<name> wallet, repeats " \
                   "one, or carries no valid instant or reason"
        aposentadas[carteira] = _instante(entrada["aposentada_em"])
    return sleeves, aposentadas


def _ler_registro(estado: Path):
    """(sleeves, retirements, problems) from the committed registry.

    Absent before birth is no failure; absent beside recorded wallets
    is, exactly as a cohort directory without its manifesto already
    was. The cap is the manifesto's: no registry is that large, and
    everything past it -- names, fingerprint, listing -- stays linear
    in a bounded file.
    """
    caminho = estado / REGISTRO_CARTEIRAS
    try:
        if caminho.is_symlink():
            return {}, {}, [_problema(
                "registro", "registro",
                "the wallet registry is a symlink: refused, never "
                "followed, and nothing is suppressed by it")]
        if caminho.stat().st_size > _CAUDA_MAXIMA_BYTES:
            return {}, {}, [_problema(
                "registro", "registro",
                "the wallet registry exceeds the declared 1 MiB "
                "window: no registry is that large, and nothing is "
                "suppressed by it")]
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        if (estado / "sleeves").exists() \
                or (estado / "coorte_robo").exists():
            return {}, {}, [_problema(
                "registro", "sem_dados",
                f"wallets are recorded with no {REGISTRO_CARTEIRAS}: "
                f"which sleeves should exist, and which wallets were "
                f"retired on purpose, is unknown")]
        return {}, {}, []  # before birth, as with the cohort
    except (OSError, UnicodeDecodeError, ValueError, RecursionError):
        return {}, {}, [_problema(
            "registro", "registro",
            "the wallet registry does not parse: distrusted whole, "
            "so it expects nothing and suppresses nothing")]
    lido = _registro_malformado(dados)
    if isinstance(lido, str):
        return {}, {}, [_problema(
            "registro", "registro",
            f"the wallet registry is malformed ({lido}): distrusted "
            f"whole, so it expects nothing and suppresses nothing")]
    return (*lido, [])


def _sleeves(estado: Path, controle, agora, registradas, aposentadas):
    """(checked, problems, known wallets or None if unlistable)."""
    pasta = estado / "sleeves"
    diretorios = []
    if pasta.exists():
        if pasta.is_symlink() or not pasta.is_dir():
            return 0, [_problema("sleeves", "ilegivel",
                                 "sleeves is not a committed "
                                 "directory")], None
        try:
            diretorios = sorted(pasta.iterdir(), key=lambda p: p.name)
        except OSError as erro:
            return 0, [_problema("sleeves", "ilegivel",
                                 f"cannot list sleeves "
                                 f"({type(erro).__name__}): health is "
                                 f"unknown, which is an alert, not a "
                                 f"pass")], None
    problemas, verificadas, conhecidas, gravadas = [], 0, set(), set()
    for diretorio in diretorios:
        if not diretorio.is_dir() and not diretorio.is_symlink():
            continue  # a stray file is not a wallet
        verificadas += 1
        carteira = f"sleeve/{diretorio.name}"
        conhecidas.add(carteira)
        gravadas.add(carteira)
        if diretorio.is_symlink():
            problemas.append(_problema(
                carteira, "ilegivel",
                "the wallet directory is a symlink, not a committed "
                "record: refused, never followed"))
            continue
        problema = _carteira_de_arquivo(
            carteira, diretorio / "evolucao.csv", _ultimo_de_csv,
            controle, agora, aposentadas.get(carteira))
        if problema:
            problemas.append(problema)
    for nome, desde in registradas.items():
        carteira = f"sleeve/{nome}"
        conhecidas.add(carteira)
        if carteira in gravadas:
            continue
        oferecidos = _ciclos_perdidos(controle, desde)
        if oferecidos < CICLOS_PERDIDOS_ALERTA:
            continue  # just registered: not yet offered two cycles
        verificadas += 1
        problemas.append(_problema(
            carteira, "sem_dados",
            f"registered as expected since {desde.isoformat()} and "
            f"no directory after {oferecidos} control cycle(s): a "
            f"sleeve that never recorded, or whose directory was "
            f"deleted whole -- the record cannot tell them apart, "
            f"and both are an alert",
            ciclos_perdidos=oferecidos))
    return verificadas, problemas, conhecidas


def _coorte(estado: Path, controle, agora, aposentadas):
    """(checked, problems, known wallets or None if unknowable)."""
    pasta = estado / "coorte_robo"
    if not pasta.exists():
        return 0, [], set()  # before birth: no cohort, no failure
    if pasta.is_symlink() or not pasta.is_dir():
        return 0, [_problema("cohort", "ilegivel",
                             "coorte_robo is not a committed "
                             "directory")], None
    manifesto = pasta / "manifesto.json"
    if manifesto.is_symlink():
        return 0, [_problema("cohort/manifesto", "ilegivel",
                             "the manifesto is a symlink: refused, "
                             "never followed")], None
    try:
        if manifesto.stat().st_size > _CAUDA_MAXIMA_BYTES:
            return 0, [_problema("cohort/manifesto", "ilegivel",
                                 "the manifesto exceeds the declared "
                                 "tail window: no registry is that "
                                 "large")], None
        dados = json.loads(manifesto.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return 0, [_problema(
            "cohort/manifesto", "sem_dados",
            "the cohort directory exists with no manifesto: born "
            "wallets with no registry, or a registry removed")], None
    except (OSError, UnicodeDecodeError, ValueError, RecursionError):
        return 0, [_problema("cohort/manifesto", "ilegivel",
                             "the manifesto does not parse: which "
                             "wallets should exist is unknown")], None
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
                             "in the shape the cohort writes")], None
    problemas, verificadas, vistos, conhecidas = [], 0, set(), set()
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
        if not _nome_de_registro(nome):
            problemas.append(_problema(
                carteira, "ilegivel",
                "the manifesto name would escape the cohort "
                "directory: refused, never read"))
            continue
        conhecidas.add(carteira)
        problema = _carteira_de_arquivo(
            carteira, pasta / nome / "ciclos.jsonl",
            lambda c, n=nome: _ultimo_de_jsonl(c, n), controle, agora,
            aposentadas.get(carteira))
        if problema:
            problemas.append(problema)
    return verificadas, problemas, conhecidas


def verificar_carteiras(estado: Path, instantes_controle: list[datetime],
                        agora: datetime) -> dict:
    """Every expected and recorded wallet, read-only.

    ``nao_verificado`` is set instead of guessing when the control
    has no timestamps: the caller then claims nothing and, above
    all, closes no open wallet issue as "recovered". ``aposentadas``
    names the known retired wallets whose silence a dated entry
    answers, so a caller can say so instead of a wallet quietly
    vanishing from the count. A retirement naming no known wallet is
    a problem, unless that half of the tree could not be listed at
    all -- its own problem already has a human there, and cascading
    unknowns would only bury it.
    """
    controle = sorted(set(instantes_controle))
    if not controle:
        return {"verificadas": 0, "problemas": [], "aposentadas": [],
                "nao_verificado": "the control record has no cycle "
                                  "timestamps, so relative wallet "
                                  "silence is unverifiable this check"}
    estado = Path(estado)
    registradas, aposentadas, problemas = _ler_registro(estado)
    total = 0
    conhecidas = {}
    for prefixo, conferir in (
            ("sleeve", lambda: _sleeves(estado, controle, agora,
                                        registradas, aposentadas)),
            ("cohort", lambda: _coorte(estado, controle, agora,
                                       aposentadas))):
        quantas, achados, sabidas = conferir()
        total += quantas
        problemas.extend(achados)
        conhecidas[prefixo] = sabidas
    nomeadas = []
    for carteira, em in sorted(aposentadas.items()):
        sabidas = conhecidas[carteira.partition("/")[0]]
        if sabidas is not None and carteira not in sabidas:
            problemas.append(_problema(
                carteira, "registro",
                "a dated retirement names no known wallet -- no "
                "registry, manifesto or directory entry carries it: "
                "a typo silences nothing, and an entry cleaned out "
                "with its wallet leaves in the same dated change"))
        elif sabidas is not None:
            nomeadas.append({"carteira": carteira,
                             "aposentada_em": em.isoformat()})
    return {"verificadas": total, "problemas": problemas,
            "aposentadas": nomeadas, "nao_verificado": None}



def linha_aposentadas(aposentadas: list[dict]) -> str | None:
    """The retired wallets, one bounded inert line, or None.

    Shared by the chain log and the manual CLI so a wallet whose
    silence a dated entry answers is named as retired in both, never
    quietly dropped -- and with none retired, both print exactly
    what they printed before the registry existed. Names inert and
    the list capped as every listing here; the reason stays in the
    committed file, never rendered from the tree.
    """
    if not aposentadas:
        return None
    listadas = "; ".join(
        f"{_nome_seguro(a['carteira'])} since {a['aposentada_em']}"
        for a in aposentadas[:PROBLEMAS_LISTADOS])
    if len(aposentadas) > PROBLEMAS_LISTADOS:
        listadas += (f"; and {len(aposentadas) - PROBLEMAS_LISTADOS} "
                     f"more retired wallet(s) not listed "
                     f"(cap {PROBLEMAS_LISTADOS})")
    return (f"retired by dated registry entry, silence not judged "
            f"(record still read): {listadas}")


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
        f"was or was not recorded, not that its values are right. "
        f"Expected sleeves and dated retirements come from the "
        f"committed {REGISTRO_CARTEIRAS}: a retirement answers "
        f"silence only, so a wallet retired or switched off without "
        f"a dated entry still reads as silence here on purpose, and "
        f"a malformed registry suppresses nothing.\n\n"
        f"What to check, in order: (1) the cycle runs' logs -- a "
        f"failed wallet is named there with its cause, and a cohort "
        f"thesis stopped on version drift says so; (2) the named "
        f"wallet's committed record for corruption; (3) "
        f"{REGISTRO_CARTEIRAS} -- whether the wallet was retired or "
        f"the cohort switched off without a dated entry, or the "
        f"registry itself is what is wrong. This issue updates when "
        f"the set of failing "
        f"wallets or a wallet's state changes, writes nothing while "
        f"the same failure merely ages, and closes itself when every "
        f"wallet records again. Closing it by hand while a wallet is "
        f"still down only makes the next check open a new one.\n\n"
        f"{nao_verificada}"
        f"Paper trading only; no real money is at stake in this "
        f"alert.\n\n<!-- alerta-carteiras: "
        f"{impressao_digital(problemas)} -->\n")
