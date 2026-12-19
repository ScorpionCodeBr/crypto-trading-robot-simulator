"""Record rotation: the measured dry-run and the copy rehearsal.

Dated design decision 2026-12-18, written in full in
RECORD_ROTATION.md: the record is segmented, never deleted and never
summarised away.  Closed calendar months (UTC) become immutable
segment files beside the tape, under a manifest that pins each
segment's SHA-256, row count, time range and header; the hot file
keeps the current month, the previous month and always the newest
month present, so every bounded-tail consumer (the idempotent-tape
dedup, the cohort's book and cycle tails) still finds its tail in
the hot file alone.  A segment-aware reader yields exactly the rows
the unsegmented tape yielded -- byte for byte underneath -- and can
skip whole segments outside a time window using the manifest alone.

What this module deliberately does NOT contain: any way to rotate a
tape in place.  The live P1 sample is running, the live cycle and
several reports still read single paths, and wiring them to segments
is a next-sample change with its own equivalence round (the entry
tickets are named in RECORD_ROTATION.md).  So the shipped tool can
only

- ``inventario``: measure a state tree read-only (sizes, rows, time
  spans, observed growth, projections, rotation candidates);
- ``plano``: say exactly what a rotation of one tape would do, or
  refuse by name (torn final line, unparseable or out-of-order
  timestamps, blank lines, corrupt JSON);
- ``ensaiar``: perform the rotation into a fresh destination
  directory -- the source is opened read-only and never modified --
  and prove equivalence on the spot (byte reconstruction, row
  equality, window equality) before reporting success;
- ``verificar``: re-check a segmented tape against its manifest
  (hashes, counts, ranges, orphans, hot/segment overlap).

Refusals are the point, not an inconvenience: a tape whose rows are
out of order, undated or torn is a tape to understand, not to slice.
Nothing here decides, charges or trades; fictitious money only.
Standard library only, so the tool runs wherever the record sits.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

VERSAO_MANIFESTO = 1
NOME_MANIFESTO = "manifesto.json"
# The current git host rejects a single file over 100 MB; that, not
# disk space, is the hard wall a growing tape walks into.
PAREDE_BYTES = 100_000_000

# Tape policy (RECORD_ROTATION.md).  "rotaciona" tapes are append-only
# and time-ordered; everything else names why it is not a candidate.
POLITICA = {
    "historico.csv": ("rotaciona", "quando",
                      "decisions and ledger, ~22 rows a cycle"),
    "evolucao.csv": ("rotaciona", "quando",
                     "one snapshot a cycle; small, same mechanism"),
    "intencoes_sombra.csv": ("rotaciona", "quando",
                             "shadow intents, trades only"),
    "livro_sombra.csv": ("rotaciona", "quando",
                         "top of book, 20 rows a cycle; the fastest"),
    "qualidade_sombra.csv": ("rotaciona", "quando",
                             "data-quality shadow"),
    "funding_observacoes.csv": ("rotaciona", "quando",
                                "funding observations"),
    "ciclos.jsonl": ("rotaciona", "chave",
                     "robot-cohort cycle tape, one line a cycle"),
    "registro.jsonl": ("rotaciona", "quando",
                       "testnet evidence record, when it exists"),
    "funding_liquidado.csv": (
        "nunca_v1", "liquidacao_em",
        "rewritten sorted whole on every merge (mesclar_liquidado), "
        "with backfill: not an append-only tape, own design needed"),
}


class RecusaRotacao(ValueError):
    """A named refusal: the tape is not safe to slice as it stands."""


def _instante(texto) -> datetime | None:
    if not texto or not isinstance(texto, str):
        return None
    try:
        quando = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError:
        return None
    if quando.tzinfo is None:
        return None          # undated in the only sense that matters
    return quando.astimezone(timezone.utc)


def _agora_utc(agora: datetime | None) -> datetime:
    """Aware or refused: a naive instant silently read as local time
    moves a month boundary by the host's offset (hidden clients,
    2026-12-18).  None is the real clock."""
    if agora is None:
        return datetime.now(timezone.utc)
    if not isinstance(agora, datetime) or agora.tzinfo is None:
        raise RecusaRotacao("agora must be a timezone-aware instant; "
                            "naive time is refused, never guessed")
    return agora.astimezone(timezone.utc)


def _mes(quando: datetime) -> str:
    return f"{quando.year:04d}-{quando.month:02d}"


def _mes_anterior(mes: str) -> str:
    ano, numero = int(mes[:4]), int(mes[5:])
    return f"{ano - 1:04d}-12" if numero == 1 else f"{ano:04d}-{numero - 1:02d}"


def pasta_arquivo(caminho: Path) -> Path:
    """Where a tape's segments live: discoverable from the path alone."""
    caminho = Path(caminho)
    return caminho.with_name(caminho.stem + ".arquivo")


# --- Streaming records, with their exact bytes -------------------------------

def _registros_csv(caminho: Path):
    """(fields, raw bytes) per CSV record, header first, streaming.

    Raw bytes are the file's own -- line endings, quoting, a quoted
    field spanning physical lines -- so segments plus hot file can
    reconstruct the original byte for byte, which is the equivalence
    the whole design stands on.
    """
    pendentes: list[bytes] = []

    def linhas(arquivo):
        for bruta in arquivo:
            pendentes.append(bruta)
            yield bruta.decode("utf-8")

    with Path(caminho).open("rb") as arquivo:
        leitor = csv.reader(linhas(arquivo))
        consumidas = 0
        try:
            for registro in leitor:
                n = leitor.line_num - consumidas
                consumidas = leitor.line_num
                bruto = b"".join(pendentes[:n])
                del pendentes[:n]
                yield registro, bruto
        except (csv.Error, UnicodeDecodeError) as erro:
            raise RecusaRotacao(
                f"{caminho}: unreadable as CSV ({erro}); rotation "
                "refuses a tape it cannot parse exactly") from None


def _registros_jsonl(caminho: Path):
    with Path(caminho).open("rb") as arquivo:
        for numero, bruta in enumerate(arquivo, start=1):
            if not bruta.strip():
                yield None, bruta, numero
                continue
            try:
                dados = json.loads(bruta.decode("utf-8"))
            except (ValueError, UnicodeDecodeError, RecursionError):
                raise RecusaRotacao(
                    f"{caminho}: line {numero} is not whole JSON "
                    "(torn append or corruption); the tape's own "
                    "reader must settle it before any rotation") \
                    from None
            if not isinstance(dados, dict):
                raise RecusaRotacao(
                    f"{caminho}: line {numero} is JSON but not an "
                    "object; rotation does not guess its timestamp")
            yield dados, bruta, numero


def _formato(caminho: Path) -> str:
    sufixo = Path(caminho).suffix.lower()
    if sufixo in (".csv", ".jsonl"):
        return sufixo[1:]
    raise RecusaRotacao(f"{caminho}: only .csv and .jsonl tapes rotate")


def _campo_tempo(caminho: Path) -> str:
    politica = POLITICA.get(Path(caminho).name)
    return politica[1] if politica else "quando"


def _ler_fita(caminho: Path, campo: str | None = None) -> dict:
    """One tape, fully examined: header, (instant, raw bytes, row) list.

    Raises RecusaRotacao on anything unsafe to slice.  Used by the
    plan and the rehearsal -- never by a cycle -- so holding one
    tape's raw records in memory is declared, linear and fine for a
    maintenance tool (the inventory below streams instead).
    """
    caminho = Path(caminho)
    campo = campo or _campo_tempo(caminho)
    formato = _formato(caminho)
    if not caminho.is_file() or caminho.stat().st_size == 0:
        raise RecusaRotacao(f"{caminho}: no tape to rotate")
    with caminho.open("rb") as f:
        f.seek(-1, 2)
        if f.read(1) != b"\n":
            raise RecusaRotacao(
                f"{caminho}: the final line has no newline -- a torn "
                "append or a writer mid-cycle; rotation waits for a "
                "settled tape, it never slices a half-written row")
    cabecalho, cabecalho_bruto, linhas = None, b"", []
    if formato == "csv":
        for indice, (registro, bruto) in enumerate(_registros_csv(caminho)):
            if indice == 0:
                cabecalho, cabecalho_bruto = registro, bruto
                if len(set(cabecalho)) != len(cabecalho) \
                        or not all(cabecalho):
                    raise RecusaRotacao(
                        f"{caminho}: header {cabecalho} repeats or "
                        "blanks a column; rows read as dicts would "
                        "silently drop one of them")
                if campo not in cabecalho:
                    raise RecusaRotacao(
                        f"{caminho}: header {cabecalho} has no "
                        f"{campo!r} column to segment by")
                continue
            if not registro:
                raise RecusaRotacao(
                    f"{caminho}: blank line at record {indice}; "
                    "rotation refuses rather than guessing which "
                    "segment a blank belongs to")
            if len(registro) != len(cabecalho):
                raise RecusaRotacao(
                    f"{caminho}: record {indice} has {len(registro)} "
                    f"fields under a {len(cabecalho)}-field header; "
                    "a misaligned tape is understood first")
            linha = dict(zip(cabecalho, registro, strict=True))
            linhas.append((linha.get(campo), bruto, linha))
    else:
        for dados, bruto, numero in _registros_jsonl(caminho):
            if dados is None:
                raise RecusaRotacao(
                    f"{caminho}: blank line {numero}; rotation "
                    "refuses rather than guessing")
            linhas.append((dados.get(campo), bruto, dados))
    registros, anterior = [], None
    for indice, (texto, bruto, linha) in enumerate(linhas, start=1):
        quando = _instante(texto)
        if quando is None:
            raise RecusaRotacao(
                f"{caminho}: row {indice} has no timezone-aware "
                f"{campo} ({texto!r}); an undated row cannot be "
                "assigned a month honestly")
        if anterior is not None and quando < anterior:
            raise RecusaRotacao(
                f"{caminho}: row {indice} ({texto}) is older than "
                "the row before it; out-of-order tapes break both "
                "segment assignment and window skipping, so this "
                "one is understood first, sliced never")
        anterior = quando
        registros.append((quando, bruto, linha))
    return {"formato": formato, "campo_tempo": campo,
            "cabecalho": cabecalho, "cabecalho_bruto": cabecalho_bruto,
            "registros": registros}


# --- The plan (dry-run) --------------------------------------------------------

def planejar(caminho: Path, agora: datetime | None = None,
             campo: str | None = None) -> dict:
    """Exactly what rotating this tape now would do.  Writes nothing.

    Rotatable: a calendar month (UTC) older than the previous month,
    and never the newest month present -- the hot file always keeps
    the current month, the previous month and the tape's own tail,
    even for a tape that stopped months ago.
    """
    caminho = Path(caminho)
    agora = _agora_utc(agora)
    return _plano_de(caminho, _ler_fita(caminho, campo), agora)


def _plano_de(caminho: Path, fita: dict, agora: datetime) -> dict:
    registros = fita["registros"]
    teto = _mes_anterior(_mes(agora))        # months >= this stay hot
    meses: dict[str, list] = {}
    for registro in registros:
        meses.setdefault(_mes(registro[0]), []).append(registro)
    mais_novo = max(meses) if meses else None
    segmentos, quentes = [], []
    for mes in sorted(meses):
        proprios = meses[mes]
        resumo = {"mes": mes, "linhas": len(proprios),
                  "bytes": sum(len(r[1]) for r in proprios),
                  "primeiro": proprios[0][0].isoformat(),
                  "ultimo": proprios[-1][0].isoformat()}
        if mes < teto and mes != mais_novo:
            segmentos.append(resumo)
        else:
            quentes.append(resumo)
    return {"arquivo": str(caminho), "formato": fita["formato"],
            "campo_tempo": fita["campo_tempo"],
            "bytes": caminho.stat().st_size, "linhas": len(registros),
            "agora": agora.isoformat(),
            "regra": ("months older than the previous calendar month "
                      f"({teto}) rotate; the newest month present "
                      "never does"),
            "segmentos": segmentos, "fica_quente": quentes,
            "rotacionaria_linhas": sum(s["linhas"] for s in segmentos),
            "rotacionaria_bytes": sum(s["bytes"] for s in segmentos)}


# --- The rehearsal: rotate a copy, prove equivalence ---------------------------

def ensaiar(caminho: Path, destino: Path,
            agora: datetime | None = None,
            campo: str | None = None) -> dict:
    """Rotate ``caminho`` INTO a fresh ``destino``; source untouched.

    The destination must not exist yet and must not contain or sit
    inside the source: this tool has no in-place mode, on purpose
    (module docstring).  Success is reported only after the
    segmented copy reconstructs the source byte for byte and reads
    back row for row, whole and windowed.
    """
    caminho, destino = Path(caminho), Path(destino)
    origem, alvo = caminho.resolve(), destino.resolve()
    if alvo == origem or alvo in origem.parents or origem in alvo.parents \
            or alvo.parent == origem.parent and alvo.name == origem.name:
        raise RecusaRotacao(
            "the rehearsal destination overlaps the source tape; "
            "this tool rotates copies only, never a live record")
    if destino.exists() and not destino.is_dir():
        raise RecusaRotacao(
            f"{destino}: destination exists and is not a directory")
    if destino.exists() and any(destino.iterdir()):
        raise RecusaRotacao(
            f"{destino}: destination is not empty; a rehearsal "
            "never overwrites whatever already lives there")
    agora = _agora_utc(agora)
    fita = _ler_fita(caminho, campo)
    plano = _plano_de(caminho, fita, agora)
    meses_segmento = {s["mes"] for s in plano["segmentos"]}
    destino.mkdir(parents=True, exist_ok=True)
    quente = destino / caminho.name
    arquivo = pasta_arquivo(quente)
    extensao = caminho.suffix
    por_mes: dict[str, list] = {}
    quentes = []
    for registro in fita["registros"]:
        mes = _mes(registro[0])
        (por_mes.setdefault(mes, []) if mes in meses_segmento
         else quentes).append(registro)
    segmentos = []
    if por_mes:
        arquivo.mkdir()
    for mes in sorted(por_mes):
        proprios = por_mes[mes]
        conteudo = fita["cabecalho_bruto"] + b"".join(
            r[1] for r in proprios)
        nome = f"{mes}{extensao}"
        (arquivo / nome).write_bytes(conteudo)
        segmentos.append({
            "arquivo": nome, "mes": mes, "linhas": len(proprios),
            "bytes": len(conteudo),
            "sha256": hashlib.sha256(conteudo).hexdigest(),
            "primeiro": proprios[0][0].isoformat(),
            "ultimo": proprios[-1][0].isoformat(),
            "cabecalho": fita["cabecalho"]})
    quente.write_bytes(fita["cabecalho_bruto"]
                       + b"".join(r[1] for r in quentes))
    if segmentos:
        (arquivo / NOME_MANIFESTO).write_text(json.dumps({
            "versao": VERSAO_MANIFESTO, "fita": caminho.name,
            "formato": fita["formato"], "campo_tempo": fita["campo_tempo"],
            "segmentos": segmentos,
            "nota": ("segments are immutable and pinned by hash; "
                     "the hot file is whatever the tape is now and "
                     "is deliberately not pinned here")},
            ensure_ascii=False, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    prova = _provar_equivalencia(caminho, quente, fita)
    return {"plano": plano, "destino": str(destino),
            "quente": str(quente),
            "quente_bytes": quente.stat().st_size,
            "segmentos": segmentos, "equivalencia": prova,
            "fonte_intacta": True}


def _corpo(caminho: Path, formato: str) -> bytes:
    bruto = Path(caminho).read_bytes()
    if formato == "jsonl" or not bruto:
        return bruto
    # Drop the header record (which may span lines only in theory;
    # measured, not assumed: the first record's own raw bytes).
    for _registro, cabecalho in _registros_csv(caminho):
        return bruto[len(cabecalho):]
    return b""


def _provar_equivalencia(original: Path, quente: Path, fita: dict) -> dict:
    formato = fita["formato"]
    arquivo = pasta_arquivo(quente)
    manifesto = _ler_manifesto(quente)
    reconstruido = fita["cabecalho_bruto"] if formato == "csv" else b""
    for segmento in (manifesto or {}).get("segmentos", []):
        reconstruido += _corpo(arquivo / segmento["arquivo"], formato)
    reconstruido += _corpo(quente, formato)
    bytes_iguais = reconstruido == Path(original).read_bytes()
    linhas = ler_segmentado(quente)
    esperadas = [r[2] for r in fita["registros"]]
    if formato == "csv":     # reader fills the header union; here one
        esperadas = [{c: linha.get(c, "") for c in fita["cabecalho"]}
                     for linha in esperadas]
    janelas = []
    if fita["registros"]:
        meio = fita["registros"][len(fita["registros"]) // 2][0]
        for desde, ate in ((meio, None), (None, meio)):
            lidas, stats = ler_segmentado(quente, desde=desde, ate=ate,
                                          com_stats=True)
            certas = [linha for (quando, _b, _l), linha
                      in zip(fita["registros"], esperadas, strict=True)
                      if (desde is None or quando >= desde)
                      and (ate is None or quando <= ate)]
            janelas.append({"desde": desde.isoformat() if desde else None,
                            "ate": ate.isoformat() if ate else None,
                            "linhas": len(lidas),
                            "iguais": lidas == certas, **stats})
    prova = {"bytes_identicos": bytes_iguais,
             "linhas_identicas": linhas == esperadas,
             "linhas": len(linhas), "janelas": janelas}
    if not bytes_iguais or linhas != esperadas \
            or not all(j["iguais"] for j in janelas):
        raise RecusaRotacao(
            f"equivalence FAILED for {original}: {prova}; the copy "
            "in the destination is evidence, not a record -- do not "
            "use it")
    return prova


# --- The segment-aware reader ---------------------------------------------------

def _ler_manifesto(quente: Path) -> dict | None:
    caminho = pasta_arquivo(quente) / NOME_MANIFESTO
    if not caminho.exists():
        return None
    try:
        manifesto = json.loads(caminho.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError) as erro:
        raise RecusaRotacao(
            f"{caminho}: unreadable manifest ({erro}); a segmented "
            "tape without its manifest is not read by guessing") \
            from None
    if not isinstance(manifesto, dict) \
            or manifesto.get("versao") != VERSAO_MANIFESTO \
            or not isinstance(manifesto.get("segmentos"), list) \
            or manifesto.get("formato") not in ("csv", "jsonl") \
            or not isinstance(manifesto.get("campo_tempo"), str):
        raise RecusaRotacao(f"{caminho}: manifest shape not recognised")
    # Every entry, before any path is joined (hidden clients,
    # 2026-12-18: an absolute or ../ segment name read files outside
    # the archive, and a string entry crashed raw).  A manifest is
    # third-party data the moment a tape is copied; it names plain
    # files beside itself, or it is refused by name.
    for segmento in manifesto["segmentos"]:
        nome = segmento.get("arquivo") if isinstance(segmento, dict) \
            else None
        cabecalho = segmento.get("cabecalho") \
            if isinstance(segmento, dict) else None
        if not isinstance(segmento, dict) \
                or not isinstance(nome, str) or not nome \
                or Path(nome).name != nome or nome in (".", "..") \
                or not isinstance(segmento.get("mes"), str) \
                or len(segmento["mes"]) != 7 \
                or not isinstance(segmento.get("linhas"), int) \
                or isinstance(segmento.get("linhas"), bool) \
                or segmento["linhas"] < 0 \
                or _instante(segmento.get("primeiro")) is None \
                or _instante(segmento.get("ultimo")) is None \
                or not isinstance(segmento.get("sha256"), str) \
                or not (cabecalho is None or (isinstance(cabecalho, list)
                        and all(isinstance(c, str) for c in cabecalho))):
            raise RecusaRotacao(
                f"{caminho}: segment entry not recognised "
                f"({str(segmento)[:120]!r}); a manifest names plain "
                "segment files beside itself, with month, counts, "
                "range and hash, or nothing is read from it")
    nomes = [s["arquivo"] for s in manifesto["segmentos"]]
    meses = [s["mes"] for s in manifesto["segmentos"]]
    if len(set(nomes)) != len(nomes) or meses != sorted(set(meses)):
        # 2026-12-18 hunt: a duplicated manifest entry read its
        # segment twice, doubling a month of the record in silence
        # (verificar flagged it; the reader never looked).
        raise RecusaRotacao(
            f"{caminho}: segment files/months not unique and "
            f"ascending ({meses}); a duplicated entry would read a "
            "month twice, so nothing is read from it")
    return manifesto


def ler_segmentado(quente: Path, desde: datetime | None = None,
                   ate: datetime | None = None, *,
                   campo: str | None = None, com_stats: bool = False):
    """Rows of a tape, segmented or not, in tape order.

    With no archive beside it this is the plain tape.  With one,
    segments outside [desde, ate] are skipped from the manifest's
    ranges alone -- never opened -- and CSV rows carry the union of
    every header (segments keep the header of their day; a column
    added later reads blank on old rows, exactly what the live
    schema migration writes).  Bounds are inclusive instants.
    """
    quente = Path(quente)
    for limite in (desde, ate):
        if limite is not None and (not isinstance(limite, datetime)
                                   or limite.tzinfo is None):
            raise RecusaRotacao("window bounds must be timezone-aware "
                                "instants; naive time is refused")
    if desde is not None and ate is not None and desde > ate:
        raise RecusaRotacao(f"empty window: desde {desde.isoformat()} "
                            f"is after ate {ate.isoformat()}; swapped "
                            "bounds are named, not an empty record")
    manifesto = _ler_manifesto(quente)
    formato = (manifesto or {}).get("formato") or _formato(quente)
    campo = campo or (manifesto or {}).get("campo_tempo") \
        or _campo_tempo(quente)
    arquivo = pasta_arquivo(quente)
    partes, pulados = [], 0
    for segmento in (manifesto or {}).get("segmentos", []):
        primeiro, ultimo = (_instante(segmento.get("primeiro")),
                            _instante(segmento.get("ultimo")))
        if (desde is not None and ultimo is not None and ultimo < desde) \
                or (ate is not None and primeiro is not None
                    and primeiro > ate):
            pulados += 1
            continue
        partes.append((arquivo / segmento["arquivo"],
                       segmento["sha256"]))
    if quente.exists():
        partes.append((quente, None))
    # Set beside the ordered list: membership in the list alone was
    # quadratic in the header (20,001 columns, one row: ~10 s on a
    # loaded VM, hidden clients 2026-12-18); same order, same rows.
    uniao: list[str] = []
    vistas: set[str] = set()
    for segmento in (manifesto or {}).get("segmentos", []):
        for coluna in segmento.get("cabecalho") or []:
            if coluna not in vistas:
                vistas.add(coluna)
                uniao.append(coluna)
    linhas, lidos = [], 0
    for parte, sha in partes:
        if not parte.exists():
            raise RecusaRotacao(
                f"{parte}: named by the manifest, missing on disk; "
                "the record is incomplete and says so")
        if sha is not None:
            # 2026-12-18 hunt: the reader trusted the manifest's
            # ranges but never its hashes, so a tampered immutable
            # segment (cash 100 -> 999999) read back as the record.
            # Linear hashing of exactly the segments read; skipped
            # segments stay unopened, the hot file stays unpinned.
            digest = hashlib.sha256()
            with parte.open("rb") as _f:
                for _bloco in iter(lambda: _f.read(1024 * 1024), b""):
                    digest.update(_bloco)
            if digest.hexdigest() != sha:
                raise RecusaRotacao(
                    f"{parte}: SHA-256 differs from the manifest -- "
                    "an immutable segment changed, which is tampering "
                    "or rot; the reader refuses it, never serves it")
        lidos += 1
        if formato == "csv":
            cabecalho = None
            for registro, _bruto in _registros_csv(parte):
                if cabecalho is None:
                    cabecalho = registro
                    if len(set(cabecalho)) != len(cabecalho):
                        raise RecusaRotacao(
                            f"{parte}: header repeats a column; rows "
                            "read as dicts would silently drop one")
                    for coluna in cabecalho:
                        if coluna not in vistas:
                            vistas.add(coluna)
                            uniao.append(coluna)
                    continue
                if registro:
                    if len(registro) != len(cabecalho):
                        raise RecusaRotacao(
                            f"{parte}: a record has {len(registro)} "
                            f"fields under a {len(cabecalho)}-field "
                            "header; the reader refuses rather than "
                            "silently truncating or blanking fields")
                    linhas.append(dict(zip(cabecalho, registro, strict=True)))
        else:
            for dados, _bruto, _n in _registros_jsonl(parte):
                if dados is not None:
                    linhas.append(dados)
    if formato == "csv":
        linhas = [{c: linha.get(c, "") for c in uniao} for linha in linhas]
    if desde is not None or ate is not None:
        filtradas = []
        for linha in linhas:
            quando = _instante(linha.get(campo))
            if quando is None:
                raise RecusaRotacao(
                    f"{quente}: a row with no timezone-aware {campo} "
                    "cannot be placed in a window honestly")
            if (desde is None or quando >= desde) \
                    and (ate is None or quando <= ate):
                filtradas.append(linha)
        linhas = filtradas
    if com_stats:
        return linhas, {"arquivos_lidos": lidos,
                        "segmentos_pulados": pulados}
    return linhas


def verificar(quente: Path) -> dict:
    """A segmented tape against its manifest: every discrepancy named."""
    quente = Path(quente)
    if not quente.is_file():
        raise RecusaRotacao(
            f"{quente}: no tape there; a mistyped path is refused, "
            "never reported as a clean unsegmented record")
    manifesto = _ler_manifesto(quente)
    if manifesto is None:
        return {"arquivo": str(quente), "segmentado": False,
                "problemas": [], "nota": "no archive beside the tape"}
    arquivo = pasta_arquivo(quente)
    problemas, vistos, meses = [], set(), []
    for segmento in manifesto["segmentos"]:
        nome = segmento.get("arquivo", "")
        vistos.add(nome)
        meses.append(segmento.get("mes"))
        caminho = arquivo / nome
        if not caminho.exists():
            problemas.append(f"{nome}: missing")
            continue
        bruto = caminho.read_bytes()
        if hashlib.sha256(bruto).hexdigest() != segmento.get("sha256"):
            problemas.append(
                f"{nome}: SHA-256 differs from the manifest -- an "
                "immutable segment changed, which is tampering or "
                "rot, never maintenance")
            continue
        try:
            fita = _ler_fita(caminho, manifesto["campo_tempo"])
        except RecusaRotacao as erro:
            problemas.append(str(erro))
            continue
        registros = fita["registros"]
        if len(registros) != segmento.get("linhas"):
            problemas.append(f"{nome}: {len(registros)} rows, manifest "
                             f"says {segmento.get('linhas')}")
        if registros and (registros[0][0].isoformat() != segmento.get("primeiro")
                          or registros[-1][0].isoformat() != segmento.get("ultimo")):
            problemas.append(f"{nome}: time range differs from the manifest")
        if any(_mes(r[0]) != segmento.get("mes") for r in registros):
            problemas.append(f"{nome}: holds rows outside its month")
    if meses != sorted(set(meses)):
        problemas.append(f"segment months not unique and ascending: {meses}")
    for caminho in sorted(arquivo.iterdir()):
        if caminho.name != NOME_MANIFESTO and caminho.name not in vistos:
            problemas.append(f"{caminho.name}: on disk, absent from the "
                             "manifest (orphan -- a partial rotation?)")
    if quente.exists() and quente.stat().st_size and meses:
        try:
            quentes = _ler_fita(quente, manifesto["campo_tempo"])["registros"]
            if quentes and _mes(quentes[0][0]) <= max(meses):
                problemas.append(
                    "the hot file still holds a segmented month "
                    f"({_mes(quentes[0][0])} <= {max(meses)}): a partial "
                    "rotation left rows in both places")
        except RecusaRotacao as erro:
            problemas.append(f"hot file: {erro}")
    return {"arquivo": str(quente), "segmentado": True,
            "segmentos": len(manifesto["segmentos"]),
            "linhas_segmentadas": sum(s.get("linhas", 0)
                                      for s in manifesto["segmentos"]),
            "problemas": problemas, "integro": not problemas}


# --- The read-only inventory ------------------------------------------------------

def _medir(caminho: Path, agora: datetime) -> dict:
    """One file measured streaming; corruption counted, never hidden."""
    caminho = Path(caminho)
    politica, campo, porque = POLITICA.get(
        caminho.name, ("desconhecida", "quando",
                       "not in the tape policy: classified by a human "
                       "decision before it ever rotates"))
    medida = {"arquivo": str(caminho), "bytes": caminho.stat().st_size,
              "politica": politica, "porque": porque, "linhas": 0,
              "sem_instante_valido": 0, "inversoes": 0,
              "primeiro": None, "ultimo": None, "erro": None}
    primeiro = ultimo = anterior = None
    meses: dict[str, int] = {}
    try:
        def textos_csv():
            cabecalho = None
            for registro, _b in _registros_csv(caminho):
                if cabecalho is None:
                    cabecalho = registro
                    continue
                if registro:
                    yield dict(zip(cabecalho, registro, strict=True)).get(campo)
        textos = (textos_csv() if caminho.suffix == ".csv" else
                  (d.get(campo) for d, _b, _n in _registros_jsonl(caminho)
                   if d is not None))
        # Streamed, truly (hidden clients, 2026-12-18: this used to
        # materialise every timestamp first -- 22.4 MB traced peak
        # for 300,000 rows under a docstring that said streaming).
        # Counters stay local until the tape reads whole, so a
        # corrupt tape still reports the error with zero counts,
        # exactly as before.
        contadas = sem_instante = inversoes = 0
        for texto in textos:
            contadas += 1
            quando = _instante(texto)
            if quando is None:
                sem_instante += 1
                continue
            if anterior is not None and quando < anterior:
                inversoes += 1
            anterior = quando
            primeiro = primeiro or quando
            ultimo = quando
            meses[_mes(quando)] = meses.get(_mes(quando), 0) + 1
    except RecusaRotacao as erro:
        medida["erro"] = str(erro)
        return medida
    medida.update(linhas=contadas, sem_instante_valido=sem_instante,
                  inversoes=inversoes)
    if primeiro and ultimo:
        dias = max((ultimo - primeiro).total_seconds() / 86400, 0.0)
        medida.update(primeiro=primeiro.isoformat(),
                      ultimo=ultimo.isoformat(),
                      dias_observados=round(dias, 2), meses=meses)
        # Observed growth only, labelled: a short span or a scheduler
        # dropping cycles makes this a floor with noise, not a rate
        # of nature.  Under a day, no projection is printed at all.
        if dias >= 1:
            por_dia = medida["bytes"] / dias
            medida["bytes_por_dia_observados"] = round(por_dia)
            medida["projecao_1_ano_bytes"] = round(
                medida["bytes"] + por_dia * 365)
            medida["projecao_5_anos_bytes"] = round(
                medida["bytes"] + por_dia * 365 * 5)
            if por_dia > 0 and medida["bytes"] < PAREDE_BYTES:
                faltam = (PAREDE_BYTES - medida["bytes"]) / por_dia
                medida["parede_100mb_em"] = (
                    (agora + timedelta(days=faltam)).date().isoformat()
                    if faltam <= 36500 else "beyond 100 years at this rate")
        teto = _mes_anterior(_mes(agora))
        mais_novo = max(meses)
        medida["linhas_rotacionaveis_agora"] = (
            sum(n for mes, n in meses.items()
                if mes < teto and mes != mais_novo)
            if politica == "rotaciona" else 0)
    return medida


def inventario(state_dir: Path = Path("state"),
               agora: datetime | None = None) -> dict:
    """The whole record measured, read-only, candidates named."""
    state_dir = Path(state_dir)
    if not state_dir.is_dir():
        raise RecusaRotacao(
            f"{state_dir}: no state directory there; a mistyped path "
            "is refused, never an empty record reported clean")
    agora = _agora_utc(agora)
    fitas = [_medir(c, agora) for c in sorted(state_dir.rglob("*"))
             if c.is_file() and c.suffix in (".csv", ".jsonl")
             and ".arquivo" not in c.parts]
    outros = [{"arquivo": str(c), "bytes": c.stat().st_size}
              for c in sorted(state_dir.rglob("*"))
              if c.is_file() and c.suffix not in (".csv", ".jsonl")]
    por_nome: dict[str, dict] = {}
    for fita in fitas:
        nome = Path(fita["arquivo"]).name
        grupo = por_nome.setdefault(nome, {
            "arquivos": 0, "bytes": 0, "linhas": 0,
            "politica": fita["politica"], "maior_bytes": 0,
            "projecao_5_anos_bytes": 0})
        grupo["arquivos"] += 1
        grupo["bytes"] += fita["bytes"]
        grupo["linhas"] += fita["linhas"]
        grupo["maior_bytes"] = max(grupo["maior_bytes"], fita["bytes"])
        grupo["projecao_5_anos_bytes"] += fita.get(
            "projecao_5_anos_bytes", fita["bytes"])
    return {"state": str(state_dir), "agora": agora.isoformat(),
            "fitas": fitas, "por_nome": por_nome, "outros": outros,
            "bytes_total": sum(f["bytes"] for f in fitas)
            + sum(o["bytes"] for o in outros),
            "nota": ("projections are observed growth over the span "
                     "shown per tape -- a floor with noise while the "
                     "scheduler drops cycles, never a promise; tapes "
                     "under a day old get no projection. Read-only: "
                     "nothing was written")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Record rotation dry-run: measure, plan, rehearse "
                    "on a copy, verify. There is no in-place mode "
                    "(RECORD_ROTATION.md). Fictitious money only.")
    sub = ap.add_subparsers(dest="comando", required=True)
    inv = sub.add_parser("inventario", help="measure a state tree, read-only")
    inv.add_argument("--state", default="state")
    for nome, ajuda in (("plano", "what rotating one tape would do"),
                        ("verificar", "a segmented tape vs its manifest")):
        p = sub.add_parser(nome, help=ajuda)
        p.add_argument("--arquivo", required=True)
    ens = sub.add_parser("ensaiar",
                         help="rotate a copy into a fresh directory "
                              "and prove equivalence")
    ens.add_argument("--arquivo", required=True)
    ens.add_argument("--destino", required=True)
    args = ap.parse_args(argv)
    try:
        if args.comando == "inventario":
            resultado = inventario(Path(args.state))
        elif args.comando == "plano":
            resultado = planejar(Path(args.arquivo))
        elif args.comando == "verificar":
            resultado = verificar(Path(args.arquivo))
        else:
            resultado = ensaiar(Path(args.arquivo), Path(args.destino))
    except (RecusaRotacao, OSError) as erro:
        print(f"REFUSED: {erro}", file=sys.stderr)
        return 2
    print(json.dumps(resultado, ensure_ascii=False, indent=1))
    return 1 if resultado.get("problemas") else 0


if __name__ == "__main__":
    raise SystemExit(main())
