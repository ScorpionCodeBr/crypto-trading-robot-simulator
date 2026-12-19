"""Atomic state, backups, recovery and a verifiable journal (2026-12-17).

The live state was written with a plain `write_text`: a crash or a
killed runner mid-write leaves a truncated `estado.json`, and the next
cycle either crashes or — worse, in some future edit — starts from an
empty wallet and silently erases the sample. This module makes the
write atomic and the failure recoverable and LOUD:

- Write to a temp file in the SAME directory, fsync, `os.replace`
  (atomic on POSIX and Windows), fsync the directory. A reader sees
  the old file or the new file, never half of each.
- Before replacing, the current file is rotated into `.bak1..N` —
  but only if it still parses. Backing up a corrupt file over a good
  backup would destroy the very copy recovery needs.
- Recovery tries the main file, then backups newest-first, and
  REPORTS which one it used. If everything is corrupt it raises:
  an empty wallet invented in silence is worse than a stopped cycle.
- An exclusive lock file serialises writers on one machine (the cloud
  workflow already serialises cycles; this covers a local run racing
  a test or a second process).
- A hash-chained journal of state checkpoints (`registrar_checkpoint`
  / `replay_journal`): each line carries the previous line's hash, so
  truncation or tampering is detected, and replay returns the last
  VERIFIED checkpoint. Honest limit: this replays checkpoints, not
  trades. Exact trade replay from `historico.csv` is not possible
  today — the history records USD value and price but not quantity,
  cash after the trade, or the prices of coins that did not trade —
  and pretending otherwise would fabricate a state.

This changes no decision, size or score: it is the one slice of the
execution front wired into the live path (agente.salvar_estado /
carregar_estado), because durability is not part of the thesis being
measured. Fictitious money only.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path, PureWindowsPath

from simulador.texto_recusa import TETO_MOTIVO_RECUSA, texto_no_teto

try:                                   # POSIX lock; absent on some platforms
    import fcntl
except ImportError:                    # pragma: no cover
    fcntl = None


class EstadoIlegivel(RuntimeError):
    """Main file and every backup are unreadable. Never invent a wallet."""


def nome_de_pasta_seguro(nome) -> bool:
    """True only for a plain directory name read from a registry.

    A manifest is a file, and a file can be edited: ``../x``, an
    absolute path, either separator, a Windows drive (``C:x`` is
    relative on POSIX and drive-bound on Windows) or a NUL would
    let a registry entry point a reader outside the directory the
    registry lives in (dated queue item 13, 2026-12-18). The
    wallet alert already refused these by name; this is the same
    predicate, shared, so no reader invents a weaker one. Every
    name the cohort writes is a plain identifier, so nothing
    legitimate is refused.
    """
    return (isinstance(nome, str)
            and nome not in ("", ".", "..")
            and "/" not in nome and "\\" not in nome
            and "\x00" not in nome
            and not PureWindowsPath(nome).drive)


# A live state file is a few KB (largest measured 2026-12-18:
# 2,231 bytes; positions are bounded by the coin list, so it does
# not grow with the years). 16 MiB is thousands of times that.
# Above it, or nested past the JSON decoder's recursion, the file
# is treated as unreadable and recovery falls through to the
# backups -- before this, a deeply nested estado.json raised
# RecursionError straight through recovery and killed the cycle
# the backups existed to save (SPEED.md).
MAX_ESTADO_BYTES = 16 * 1024 * 1024


def loads_finito(texto):
    """json.loads, but NaN/Infinity/1e999 are corruption, not numbers.

    The stdlib accepts the literals NaN and Infinity and turns a
    huge exponent into inf, while every writer here dumps with
    allow_nan=False -- so a state file holding one was not written
    by this code (2026-12-18 hunt: {"caixa_usd": NaN} passed the
    required-keys check as "principal" and the good backup beside
    it was never used).  Raising ValueError puts it in the same
    unreadable bucket as a truncated file, and recovery falls
    through to the backups.
    """
    def _flutuante(bruto):
        valor = float(bruto)
        if not math.isfinite(valor):
            # The literal itself can be the hostile text (a million
            # digits before the point made a million-character
            # journal refusal, 2026-12-18); named within the refusal
            # ceiling, its size said, as the cohort tape already did.
            raise ValueError("non-finite number in JSON: "
                             + texto_no_teto(bruto, TETO_MOTIVO_RECUSA))
        return valor
    return json.loads(texto, parse_float=_flutuante,
                      parse_constant=_flutuante)


@contextmanager
def _trava(caminho: Path):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    trava = caminho.with_suffix(caminho.suffix + ".lock")
    with open(trava, "a+", encoding="utf-8") as f:
        if fcntl is not None:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


def _fsync_diretorio(diretorio: Path) -> None:
    try:
        fd = os.open(diretorio, os.O_RDONLY)
    except OSError:                    # pragma: no cover - platform dependent
        return
    try:
        os.fsync(fd)
    except OSError:                    # pragma: no cover
        pass
    finally:
        os.close(fd)


def _backup(caminho: Path, n: int) -> Path:
    return caminho.with_suffix(caminho.suffix + f".bak{n}")


def _ler_ate_o_teto(caminho: Path) -> bytes | None:
    """The file's bytes, or None past ``MAX_ESTADO_BYTES``.

    The ceiling bounds the READ, not only the stat before it (named
    queue 2026-12-18): both readers here statted, saw a few KB, and
    then read whole -- so a file that grew between the two calls was
    read uncapped, and giant bytes that happened to be a valid
    object were rotated over the good ``.bak1`` or loaded as the
    state.  One byte past the ceiling is a refusal, never a cut: a
    truncated state parsed as if whole would be worse than either.
    The stat stays in front of both callers, so a file already giant
    is refused unread, with its size named, exactly as before.
    """
    with caminho.open("rb") as f:
        dados = f.read(MAX_ESTADO_BYTES + 1)
    return None if len(dados) > MAX_ESTADO_BYTES else dados


def _escrever_bytes_atomico(alvo: Path, dados: bytes) -> None:
    """Bytes onto ``alvo`` the state's own way: temp, fsync, replace.

    The caller holds the lock.  Kept apart from the text writer
    below on purpose: that one writes text, whose newline the
    platform may translate, and a backup must be the exact bytes
    that were there, translated by nobody.
    """
    fd, temporario = tempfile.mkstemp(
        dir=alvo.parent, prefix=alvo.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(dados)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporario, alvo)
    except BaseException:
        Path(temporario).unlink(missing_ok=True)
        raise
    _fsync_diretorio(alvo.parent)


def _rotacionar_backups(caminho: Path, backups: int) -> None:
    if backups <= 0 or not caminho.exists():
        return
    try:
        if caminho.stat().st_size > MAX_ESTADO_BYTES:
            return
        # Read once, validate those bytes, back up those bytes
        # (dated queue item 13, 2026-12-18): the copy used to
        # re-read the file after validating it, so a file swapped
        # in between was backed up corrupt, and it landed with a
        # plain write_bytes -- the one non-atomic write left here,
        # a crash mid-copy tearing the backup recovery looks at
        # first.  Honest limit: the rotation as a whole is still
        # not a transaction; a crash between renames can leave a
        # gap (no .bak1, a .bak2 beside the untouched state),
        # which recovery already walks past.  No file is ever
        # half of one state and half of another.
        dados = _ler_ate_o_teto(caminho)
        if dados is None:
            return    # grew past the ceiling since the stat above
        if not isinstance(loads_finito(dados.decode("utf-8")), dict):
            return    # parses, but a state is an object
    except (ValueError, UnicodeDecodeError, OSError, RecursionError):
        return    # never rotate a corrupt file over a good backup
    for n in range(backups, 1, -1):
        if _backup(caminho, n - 1).exists():
            os.replace(_backup(caminho, n - 1), _backup(caminho, n))
    _escrever_bytes_atomico(_backup(caminho, 1), dados)


def escrever_texto_atomico(caminho: Path, texto: str,
                           backups: int = 0) -> None:
    """Atomic replace: temp file beside the target, fsync, replace."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with _trava(caminho):
        _rotacionar_backups(caminho, backups)
        fd, temporario = tempfile.mkstemp(
            dir=caminho.parent, prefix=caminho.name + ".", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(texto)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporario, caminho)
        except BaseException:
            Path(temporario).unlink(missing_ok=True)
            raise
        _fsync_diretorio(caminho.parent)


def escrever_json_atomico(caminho: Path, dados: dict,
                          backups: int = 3) -> None:
    """Serialise first, validate the round-trip, then replace atomically.

    A value json cannot represent (NaN included: `allow_nan=False`)
    raises BEFORE the existing state is touched — the old file stays
    exactly as it was.
    """
    texto = json.dumps(dados, indent=2, ensure_ascii=False, allow_nan=False)
    json.loads(texto)
    escrever_texto_atomico(Path(caminho), texto, backups=backups)


def carregar_com_recuperacao(caminho: Path,
                             backups: int = 3,
                             chaves_obrigatorias: tuple = (),
                             validador=None) -> tuple[dict, str]:
    """(state, source). Source is "principal", "bakN" or "ausente".

    Missing file = a genuinely new wallet ("ausente", empty dict).
    Present but unreadable everywhere = EstadoIlegivel, loudly.

    `chaves_obrigatorias` (2026-12-18): a file that parses but is
    not a state -- `{}` or `{"lixo": 1}` -- used to pass as
    "principal", and the live caller then saw no cash and started
    a NEW wallet in silence, the exact failure this module exists
    to prevent. A candidate missing a required key is treated as
    unreadable, so recovery falls through to the backups. Callers
    whose file may legitimately be `{}` (shadow risk) pass nothing.
    `validador` (2026-12-18 seams): a callable naming why a parsed
    object is still not this caller's record, or None. The required
    keys were not enough -- ``{"caixa_usd": true, "ciclos": 10}``
    passed as "principal", the live cycle traded a US$ 1 wallet and
    rewrote it as valid, and the good backup beside it was never
    used. A named problem is unreadable here, so recovery falls
    through exactly as for a truncated file.
    """
    caminho = Path(caminho)
    if not caminho.exists() and not any(
            _backup(caminho, n).exists() for n in range(1, backups + 1)):
        return {}, "ausente"
    erros = []
    for rotulo, alvo in [("principal", caminho)] + [
            (f"bak{n}", _backup(caminho, n)) for n in range(1, backups + 1)]:
        if not alvo.exists():
            continue
        tamanho = alvo.stat().st_size
        if tamanho > MAX_ESTADO_BYTES:
            erros.append(f"{rotulo}: {tamanho} bytes, acima "
                         f"do teto declarado ({MAX_ESTADO_BYTES})")
            continue
        try:
            # Bytes, capped at the ceiling plus one: the stat above
            # is a moment ago, and a file that grew since is
            # unreadable here, so recovery falls through exactly as
            # for a truncated one.  Decoding the bytes is the old
            # read_text without newline translation, which no valid
            # JSON can tell apart (a raw CR or LF inside a string is
            # refused either way; between tokens both are space).
            brutos = _ler_ate_o_teto(alvo)
            if brutos is None:
                erros.append(f"{rotulo}: cresceu acima do teto "
                             f"declarado ({MAX_ESTADO_BYTES}) entre o "
                             "stat e a leitura")
                continue
            dados = loads_finito(brutos.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, OSError,
                RecursionError) as e:
            erros.append(f"{rotulo}: {type(e).__name__}")
            continue
        if not isinstance(dados, dict):
            erros.append(f"{rotulo}: nao e um objeto JSON")
            continue
        faltando = [c for c in chaves_obrigatorias if c not in dados]
        if faltando:
            erros.append(f"{rotulo}: sem as chaves {faltando} "
                         "(parseia, mas nao e um estado)")
            continue
        if validador is not None and (problema := validador(dados)):
            erros.append(f"{rotulo}: {problema}")
            continue
        return dados, rotulo
    raise EstadoIlegivel(
        f"estado ilegivel em {caminho} e em todos os backups "
        f"({'; '.join(erros)}); recusando inventar uma carteira vazia")


# --- hash-chained checkpoint journal -------------------------------------

# In-process memory of a journal THIS process already verified:
# path -> (sha256 of the exact file bytes, replay report). Every
# append used to replay the whole chain -- parse and re-hash every
# line -- so a journal's life cost the square of its checkpoints
# (dated queue item 13: 300 appends 5.2 s CPU, 600 appends 19.7 s,
# measured 2026-12-18). The refusal that replay buys cannot be
# dropped: a tampered chain must never accept a checkpoint, and
# detecting tampering anywhere means reading the bytes. What can
# go is re-deriving a verdict about bytes already verified: an
# append whose file hashes to the remembered digest IS the file
# that was verified (the same sha256 assumption the chain itself
# rests on), so its report is the replay's, byte for byte. One
# changed byte -- tamper, torn tail, another writer, a restored
# copy -- misses and replays in full, exactly as before. Honest
# limits: the memory dies with the process, so the first append
# of a fresh process still verifies the whole chain once (linear
# in the journal, and the only way a fresh process can refuse a
# tampered one); and each append still reads and hashes the file
# twice, which is linear bytes at sha256 speed, never JSON. A
# sidecar file remembering the digest across processes was
# rejected: whoever can edit the journal can edit the sidecar,
# and a tampered chain would then verify itself.
_JOURNAL_VERIFICADO: dict = {}


def _hash_linha(anterior: str, corpo: dict) -> str:
    canonico = json.dumps(corpo, sort_keys=True, ensure_ascii=False,
                          allow_nan=False)
    return hashlib.sha256((anterior + canonico).encode("utf-8")).hexdigest()


def registrar_checkpoint(journal: Path, estado: dict, quando: str) -> dict:
    """Append one verified checkpoint. Returns the line written.

    The chain is verified BEFORE appending (2026-12-18). Before,
    a crash mid-append left a truncated final line and every later
    append raised JSONDecodeError -- the journal was dead forever,
    exactly when it was needed -- while a TAMPERED chain accepted
    new checkpoints without a word. Now: an unparseable final line
    (the crash case, and only that) is dropped and the append
    continues from the last verified checkpoint; a broken or
    tampered chain anywhere raises EstadoIlegivel, loudly, and
    nothing is appended over it. Writers are serialised by the
    same lock as the atomic state.
    """
    journal = Path(journal)
    journal.parent.mkdir(parents=True, exist_ok=True)
    with _trava(journal):
        anterior, seq = "0" * 64, 0
        chave = os.path.abspath(journal)
        brutos = journal.read_bytes() if journal.exists() else b""
        brutas = [l for l in brutos.split(b"\n") if l.strip()]
        resumo = hashlib.sha256(brutos)
        if brutas:
            lembrado = _JOURNAL_VERIFICADO.get(chave)
            try:
                if lembrado is not None and lembrado[0] == \
                        resumo.hexdigest():
                    # The exact bytes this process verified: the
                    # replay's verdict, without re-deriving it.
                    relatorio = dict(lembrado[1])
                else:
                    _estado, relatorio = replay_journal(journal)
            except EstadoIlegivel:
                if len(brutas) > 1:
                    raise
                # One unparseable line and nothing verified: the
                # first append itself crashed. Start over, loudly
                # enough that the dropped bytes are not a secret.
                try:
                    loads_finito(brutas[0].decode("utf-8"))
                except (ValueError, UnicodeDecodeError, RecursionError):
                    journal.write_bytes(b"")
                    resumo = hashlib.sha256()
                    brutas, relatorio = [], {"checkpoints_verificados": 0,
                                             "problema": ""}
                else:
                    raise
            if relatorio["problema"]:
                verificadas = relatorio["checkpoints_verificados"]
                if not (verificadas == len(brutas) - 1
                        and "truncada" in relatorio["problema"]):
                    raise EstadoIlegivel(
                        f"journal {journal} nao verificavel "
                        f"({relatorio['problema']}); recusando anexar "
                        "sobre uma cadeia quebrada/adulterada")
                # Crash mid-append: keep the verified prefix only,
                # byte for byte (the torn tail may not even decode).
                prefixo = b"\n".join(brutas[:verificadas]) + b"\n"
                journal.write_bytes(prefixo)
                resumo = hashlib.sha256(prefixo)
                brutas = brutas[:verificadas]
            if brutas:
                ultima = loads_finito(brutas[-1].decode("utf-8"))
                anterior, seq = ultima["hash"], ultima["seq"]
        corpo = {"seq": seq + 1, "quando": quando, "estado": estado}
        linha = {**corpo, "anterior": anterior,
                 "hash": _hash_linha(anterior, corpo)}
        texto = json.dumps(linha, ensure_ascii=False,
                           allow_nan=False) + "\n"
        with open(journal, "a", encoding="utf-8") as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        # The verified prefix plus this checkpoint, intact. Text
        # mode translates the one newline to the platform's; if
        # that prediction were ever wrong the next append's digest
        # simply misses and replays in full -- never a wrong answer.
        resumo.update(texto.replace("\n", os.linesep).encode("utf-8"))
        _JOURNAL_VERIFICADO[chave] = (
            resumo.hexdigest(),
            {"checkpoints_verificados": len(brutas) + 1,
             "linhas_totais": len(brutas) + 1,
             "problema": "", "integro": True})
        return linha




def _linhas_journal(journal: Path) -> list[bytes]:
    """Non-blank raw lines; [] when absent.  Bytes, never decoded
    whole, so one torn line cannot kill the verified prefix."""
    journal = Path(journal)
    if not journal.exists():
        return []
    return [l for l in journal.read_bytes().split(b"\n") if l.strip()]


def replay_journal(journal: Path) -> tuple[dict, dict]:
    """(state of the last verified checkpoint, report).

    Verification walks the chain from the start and stops at the first
    broken/truncated line: everything after a break is untrusted, even
    if it parses. A truncated final line (crash mid-append) therefore
    costs one checkpoint, never the state.
    """
    journal = Path(journal)
    if not journal.exists():
        raise EstadoIlegivel(f"journal ausente: {journal}")
    anterior, estado, verificadas, problema = "0" * 64, None, 0, ""
    brutas = _linhas_journal(journal)
    for i, bruta in enumerate(brutas, start=1):
        try:
            # Decode per line: a crash mid-append can tear a
            # multi-byte character (ensure_ascii=False), and
            # decoding the whole file first raised UnicodeDecodeError
            # straight through recovery -- journal dead forever in
            # exactly the crash case this module exists for.
            linha = loads_finito(bruta.decode("utf-8"))
            corpo = {"seq": linha["seq"], "quando": linha["quando"],
                     "estado": linha["estado"]}
        except (ValueError, UnicodeDecodeError, KeyError, TypeError,
                RecursionError) as e:
            problema = f"linha {i} truncada/ilegivel ({type(e).__name__})"
            break
        if linha.get("seq") != i or linha.get("anterior") != anterior:
            problema = f"linha {i}: cadeia quebrada (seq/anterior)"
            break
        if linha.get("hash") != _hash_linha(anterior, corpo):
            problema = f"linha {i}: hash nao confere (adulterada ou corrompida)"
            break
        anterior, estado, verificadas = linha["hash"], linha["estado"], i
    if estado is None:
        raise EstadoIlegivel(f"journal sem checkpoint verificavel: "
                             f"{problema or 'vazio'}")
    return estado, {"checkpoints_verificados": verificadas,
                    "linhas_totais": len(brutas),
                    "problema": problema,
                    "integro": not problema}
