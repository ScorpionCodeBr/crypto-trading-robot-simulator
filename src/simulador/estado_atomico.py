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
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

try:                                   # POSIX lock; absent on some platforms
    import fcntl
except ImportError:                    # pragma: no cover
    fcntl = None


class EstadoIlegivel(RuntimeError):
    """Main file and every backup are unreadable. Never invent a wallet."""


# A live state file is a few KB (largest measured 2026-12-18:
# 2,231 bytes; positions are bounded by the coin list, so it does
# not grow with the years). 16 MiB is thousands of times that.
# Above it, or nested past the JSON decoder's recursion, the file
# is treated as unreadable and recovery falls through to the
# backups -- before this, a deeply nested estado.json raised
# RecursionError straight through recovery and killed the cycle
# the backups existed to save (SPEED.md).
MAX_ESTADO_BYTES = 16 * 1024 * 1024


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


def _rotacionar_backups(caminho: Path, backups: int) -> None:
    if backups <= 0 or not caminho.exists():
        return
    try:
        if caminho.stat().st_size > MAX_ESTADO_BYTES:
            return
        json.loads(caminho.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError, OSError, RecursionError):
        return    # never rotate a corrupt file over a good backup
    for n in range(backups, 1, -1):
        if _backup(caminho, n - 1).exists():
            os.replace(_backup(caminho, n - 1), _backup(caminho, n))
    _backup(caminho, 1).write_bytes(caminho.read_bytes())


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
                             chaves_obrigatorias: tuple = ()) -> tuple[dict, str]:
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
        if alvo.stat().st_size > MAX_ESTADO_BYTES:
            erros.append(f"{rotulo}: {alvo.stat().st_size} bytes, acima "
                         f"do teto declarado ({MAX_ESTADO_BYTES})")
            continue
        try:
            dados = json.loads(alvo.read_text(encoding="utf-8"))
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
        return dados, rotulo
    raise EstadoIlegivel(
        f"estado ilegivel em {caminho} e em todos os backups "
        f"({'; '.join(erros)}); recusando inventar uma carteira vazia")


# --- hash-chained checkpoint journal -------------------------------------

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
        if journal.exists() and journal.read_text(
                encoding="utf-8").strip():
            brutas = [l for l in journal.read_text(
                encoding="utf-8").splitlines() if l.strip()]
            try:
                _estado, relatorio = replay_journal(journal)
            except EstadoIlegivel:
                if len(brutas) > 1:
                    raise
                # One unparseable line and nothing verified: the
                # first append itself crashed. Start over, loudly
                # enough that the dropped bytes are not a secret.
                try:
                    json.loads(brutas[0])
                except ValueError:
                    journal.write_text("", encoding="utf-8")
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
                # Crash mid-append: keep the verified prefix only.
                journal.write_text(
                    "\n".join(brutas[:verificadas]) + "\n",
                    encoding="utf-8")
                brutas = brutas[:verificadas]
            if brutas:
                ultima = json.loads(brutas[-1])
                anterior, seq = ultima["hash"], ultima["seq"]
        corpo = {"seq": seq + 1, "quando": quando, "estado": estado}
        linha = {**corpo, "anterior": anterior,
                 "hash": _hash_linha(anterior, corpo)}
        with open(journal, "a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False,
                               allow_nan=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        return linha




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
    brutas = [l for l in journal.read_text(encoding="utf-8").splitlines()
              if l.strip()]
    for i, bruta in enumerate(brutas, start=1):
        try:
            linha = json.loads(bruta)
            corpo = {"seq": linha["seq"], "quando": linha["quando"],
                     "estado": linha["estado"]}
        except (ValueError, KeyError, TypeError) as e:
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
