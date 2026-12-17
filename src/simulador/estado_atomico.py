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
        json.loads(caminho.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError, OSError):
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
                             backups: int = 3) -> tuple[dict, str]:
    """(state, source). Source is "principal", "bakN" or "ausente".

    Missing file = a genuinely new wallet ("ausente", empty dict).
    Present but unreadable everywhere = EstadoIlegivel, loudly.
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
        try:
            dados = json.loads(alvo.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError, OSError) as e:
            erros.append(f"{rotulo}: {type(e).__name__}")
            continue
        if not isinstance(dados, dict):
            erros.append(f"{rotulo}: nao e um objeto JSON")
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
    """Append one verified checkpoint. Returns the line written."""
    journal = Path(journal)
    journal.parent.mkdir(parents=True, exist_ok=True)
    linhas = _ler_linhas(journal)
    anterior = linhas[-1]["hash"] if linhas else "0" * 64
    corpo = {"seq": len(linhas) + 1, "quando": quando, "estado": estado}
    linha = {**corpo, "anterior": anterior,
             "hash": _hash_linha(anterior, corpo)}
    with open(journal, "a", encoding="utf-8") as f:
        f.write(json.dumps(linha, ensure_ascii=False, allow_nan=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return linha


def _ler_linhas(journal: Path) -> list[dict]:
    if not Path(journal).exists():
        return []
    linhas = []
    for bruta in Path(journal).read_text(encoding="utf-8").splitlines():
        if bruta.strip():
            linhas.append(json.loads(bruta))
    return linhas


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
