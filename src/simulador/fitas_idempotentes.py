"""Shadow tapes: a refused cycle observes nothing twice (S17 limit).

The cycle guard (ciclo_idempotente.py, 2026-12-18) refuses the same
hourly cycle arriving twice, per wallet -- but the tapes written
BEFORE the theses in ``_cmd_ciclo`` could not see that refusal.
Reproduced before this module existed, on a synthetic state whose
wallets had all run at 15:54: a retry ten minutes later (a fresh
``agora``, as every invocation mints) was refused by every wallet
and still appended a second observation to all three pre-thesis
tapes -- ``funding_observacoes.csv`` 4 -> 8 rows,
``qualidade_sombra.csv`` 1 -> 2, ``livro_sombra.csv`` 1 -> 2. Their
only dedup was the exact timestamp, which a retry never repeats, so
coverage counted from the files (distinct instants, cycles covered)
overstated the sample by one cycle per retry. The real state was
counted read-only the same day and is clean: no orphan instant, no
pair under 55 minutes and no exact duplicate in any of the three
tapes, so nothing historical is rewritten -- ever.

Inventory of everything a repeated, crashed-and-resumed or retried
cycle can append to, and why only those three needed a fix:

- ``historico.csv`` / ``evolucao.csv`` / ``estado.json``: the 55
  minute guard plus the crash journal, idempotent by construction.
- ``funding_liquidado.csv``: merged by (source, coin, settlement);
  an existing settlement is never re-inserted or overwritten.
- ``intencoes_sombra.csv`` (per wallet, pre-trade verdicts inside):
  deterministic ``c<cycle>-<model>-<coin>`` ids, already-present ids
  skipped, and it runs only after a wallet actually traded.
- ``risco_sombra.json``: keyed by each wallet's last evolution
  instant; a refused cycle moves no evolution, so it judges nothing
  again (proved byte-identical in the reproduction above).
- The cohort's ``ciclos.jsonl``: its own cycle key plus the same 55
  minute identity rule, per thesis.
- The hash-chained checkpoint journal (estado_atomico.py) has no
  live caller; the self-assessment is rewritten whole.

Identity of an observation. NOT the tape's own clock: a floor on
the tape alone would break the samples it observes. If a cycle
crashes after the tapes and before the wallets, the retry IS that
hour's cycle, and it must record its own observation under its own
instant -- funding evidence covers a cycle only by the exact
instant in the evolution (evidencia_funding.py) and the cohort
executes only on the book recorded for its exact instant
(coorte_robo.livro_do_ciclo). Suppressing that row would break the
funding clock and starve the cohort of its book. The observation is
therefore a duplicate exactly when the cycle is: every wallet that
exists in the state -- controle, each sleeve, each cohort thesis in
the manifesto -- would refuse ``agora`` under the guard's own 55
minute rule, a pending crash journal counting as the cycle it is
about to finish. If any wallet is behind, missing or unreadable,
the tape writes: that wallet's legitimate cycle needs the row, and
doubt never suppresses an observation (fail-open, like every
shadow; a broken tape or state file here never kills the cycle).

No format change: the key is derived from what is already recorded
(the ``ultimo_ciclo_em`` marker, the evolution tail for a legacy
state, the journal, the cohort tape), so old readers and historical
tapes are untouched. Every read is a bounded tail -- the dedup
checks this replaces streamed or read the whole growing tape every
cycle.

Honest limits: a crash after the tapes and before any wallet leaves
one orphan observation beside the retry's own, visible in the file
and belonging to no wallet cycle; deleting it would rewrite a tape
to make coverage prettier, and the retry's row is the one the
samples key on. A wallet added to the code but not yet on disk is
not a reference (its first cycle is a real cycle; on a refused
retry the live path reads neither book nor quality, and funding
evidence keys on controle). An exact instant older than the bounded
tail is caught by the wallet rule in the live path, not by the tail.
Fictitious money only.
"""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from simulador.ciclo_idempotente import INTERVALO_MINIMO_MINUTOS, NOME_JOURNAL
from simulador.estado_atomico import nome_de_pasta_seguro

# ~60 cycles of the widest tape (the book, 20 rows a cycle): far more
# than a retry can be old, never years of file.
CAUDA_BYTES = 256 * 1024
_CAUDA_LINHA_BYTES = 128 * 1024


def _cauda(caminho: Path, max_bytes: int = CAUDA_BYTES) -> list[str]:
    """Last lines of a growing file, bounded; [] when there is none."""
    caminho = Path(caminho)
    if not caminho.exists() or caminho.stat().st_size == 0:
        return []
    tamanho = caminho.stat().st_size
    with caminho.open("rb") as f:
        if tamanho > max_bytes:
            f.seek(tamanho - max_bytes)
            f.readline()                 # drop the half line
        texto = f.read().decode("utf-8", errors="ignore")
    return [l for l in texto.splitlines() if l.strip()]


def linhas_cauda_csv(caminho: Path) -> list[dict]:
    """CSV rows of the bounded tail, under the file's own header."""
    caminho = Path(caminho)
    if not caminho.exists() or caminho.stat().st_size == 0:
        return []
    with caminho.open("rb") as f:
        cabecalho = f.readline().decode("utf-8", errors="ignore")
    linhas = _cauda(caminho)
    if linhas and linhas[0] == cabecalho.strip():
        linhas = linhas[1:]
    return list(csv.DictReader(io.StringIO(cabecalho + "\n".join(linhas))))


def instante_na_cauda(caminho: Path, agora: str) -> bool:
    return any(l.startswith(agora + ",") for l in _cauda(caminho))


def _momento(texto) -> datetime | None:
    if not texto:
        return None
    try:
        quando = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    except ValueError:
        return None
    return quando if quando.tzinfo else quando.replace(tzinfo=timezone.utc)


def _ultimo_carteira_viva(pasta: Path) -> datetime | None:
    """This wallet's last cycle, as its guard will see it.

    The pending journal counts: recovery finishes that cycle before
    the guard judges, so a retry under the floor after it is refused
    even though the state file still shows the cycle before.
    """
    candidatos = []
    journal = pasta / NOME_JOURNAL
    if journal.exists():
        dados = json.loads(journal.read_text(encoding="utf-8"))
        candidatos.append(_momento(dados.get("quando"))
                          if isinstance(dados, dict) else None)
    if (pasta / "estado.json").exists():
        from simulador.estado_atomico import carregar_com_recuperacao
        estado, _origem = carregar_com_recuperacao(
            pasta / "estado.json",
            chaves_obrigatorias=("caixa_usd", "ciclos"))
        candidatos.append(_momento(estado.get("ultimo_ciclo_em")))
        # The evolution tail always witnesses too (2026-12-18 hunt,
        # same hole as ciclo_idempotente.ultimo_ciclo_em): a state
        # recovered from backup carries the previous cycle's marker
        # while the evolution holds the lost cycle, and marker-first
        # let the tape observe that hour twice.
        for linha in reversed(_cauda(pasta / "evolucao.csv",
                                     _CAUDA_LINHA_BYTES)):
            momento = _momento(linha.split(",", 1)[0])
            if momento is not None:
                candidatos.append(momento)
                break
    conhecidos = [c for c in candidatos if c is not None]
    return max(conhecidos) if conhecidos else None


def _ultimo_tese_coorte(pasta: Path, tese: str) -> datetime | None:
    """Last complete cycle key on the thesis tape, read-only.

    A torn final line (crash mid-append) is not a cycle; the cohort's
    own reader cuts and redoes it when it runs -- this check only
    looks, and never mutates another sample's tape.

    Whose clock it is (named queue 2026-12-18): the reference line --
    the last one carrying a readable key, exactly the line this
    reader always took -- is asked the cycle's own identity question
    (``coorte_livro.problema_identidade_tese``, the one the cohort
    cycle and its report ask, never a second rule).  A line naming
    another thesis, no thesis, or a thesis that is not text is doubt,
    and doubt records the observation, like a wallet behind, missing
    or unreadable above: the cycle stops that thesis by name, so
    reading the stranger's clock suppressed a row on the word of a
    wallet that is not running, and falling through to an earlier
    own line would pretend the stopped wallet is known and in step.
    No valid state can move -- a writer's line is its own wallet's,
    and the only tapes whose reference changes are tapes the cycle
    already refuses.  Declared limit: only the reference line is
    judged, this is a bounded tail and not a tape audit; an earlier
    stranger under an own last line is the cycle's refusal to make.
    """
    from simulador.coorte_livro import problema_identidade_tese
    for linha in reversed(_cauda(pasta / "ciclos.jsonl",
                                 _CAUDA_LINHA_BYTES)):
        try:
            dados = json.loads(linha)
        except (ValueError, RecursionError):
            continue
        if isinstance(dados, dict):
            momento = _momento(dados.get("chave"))
            if momento is not None:
                return (None if problema_identidade_tese(dados, tese)
                        else momento)
    return None


def _referencias(state_dir: Path) -> list[datetime | None]:
    """Last cycle of every wallet that exists; None = will run."""
    # A sleeve directory with neither state nor journal is not a
    # wallet (2026-12-18 hunt: one empty leftover directory made a
    # None reference forever, so the wallet rule never refused a
    # retry again and only the exact instant still deduped).
    sleeves = sorted(p for p in (state_dir / "sleeves").iterdir()
                     if p.is_dir() and ((p / "estado.json").exists()
                                        or (p / NOME_JOURNAL).exists())
                     ) if (state_dir / "sleeves").is_dir() else []
    manifesto = state_dir / "coorte_robo" / "manifesto.json"
    if not ((state_dir / "estado.json").exists() or sleeves
            or manifesto.exists()):
        return []                        # no state yet: nothing to refuse
    referencias = [_ultimo_carteira_viva(state_dir)]
    referencias += [_ultimo_carteira_viva(p) for p in sleeves]
    if manifesto.exists():
        dados = json.loads(manifesto.read_text(encoding="utf-8"))
        nomes = list(dados.get("teses", [])) + list(dados.get("reguas", []))
        # A manifest name that would escape the cohort directory
        # (``../``, absolute, a separator) is never read (dated
        # queue item 13); it reads as doubt, and doubt records the
        # observation -- the safe direction this module already
        # takes for a wallet behind, missing or unreadable.
        referencias += [_ultimo_tese_coorte(state_dir / "coorte_robo" / n, n)
                        if nome_de_pasta_seguro(n) else None
                        for n in nomes]
    return referencias


def recusa_observacao(caminho_fita: Path, agora: str, *,
                      instante_exato: bool = True) -> dict | None:
    """``{"recusa": code, "motivo": words}``, or None to record it.

    The code is ``duplicado`` or ``registro_futuro``, decided by the
    same branch that picks the words, so a caller can put the refusal
    in a field without parsing the message back (named queue
    2026-12-18: the shadow tape returned ``duplicado_ignorado: True``
    for a future record whose own ``motivo`` said "not simply a
    duplicate").  A mixed tree -- every wallet refusing, the latest
    record ahead of this cycle -- is ``registro_futuro``, which is
    what its words already said; the exact instant already on the
    tape is a duplicate whatever the wallets say, because that row
    IS recorded.  Predicate, messages and fail-open doubt are
    unchanged; ``ciclo_ja_observado`` below is the old string door.

    Duplicate = the exact instant already on the tape's tail, or a
    cycle every existing wallet would refuse. ``instante_exato``
    off leaves the exact instant to a per-row dedup, for a tape
    whose rows a crash mid-append can leave half written and a
    same-instant call should complete, never skip whole. Any doubt
    -- a wallet behind, missing or unreadable, an unparseable
    instant -- records the observation: the shadow exists to
    observe the sample, and a suppressed row can break a clock the
    duplicate never could.
    """
    try:
        if instante_exato and instante_na_cauda(caminho_fita, agora):
            return {"recusa": "duplicado",
                    "motivo": "ciclo ja registrado nesta fita; "
                              "nada duplicado"}
        atual = _momento(agora)
        referencias = _referencias(Path(caminho_fita).parent)
        if atual is None or not referencias or any(
                r is None for r in referencias):
            return None
        piso = timedelta(minutes=INTERVALO_MINIMO_MINUTOS)
        if all(atual - r < piso for r in referencias):
            ultimo = max(referencias)
            if ultimo > atual:
                # A future record is not the same cycle twice (named
                # queue 2026-12-18, the tape half of the cycle's own
                # honest words). Two instants, because this guard
                # refuses only while EVERY wallet refuses: the wallet
                # holding the future record frees 55 minutes after
                # it, but the tape writes again as soon as the first
                # wallet stops refusing -- measured, a control ten
                # minutes old beside a cohort tape ten days ahead
                # records again 45 minutes later, not in ten days.
                # Words only: the predicate above is the base's, and
                # an ordinary duplicate keeps its message below.
                return {"recusa": "registro_futuro", "motivo": (
                    f"observation suppressed, not simply a duplicate: "
                    f"every existing wallet would refuse this cycle "
                    f"{agora}, and the latest recorded cycle "
                    f"{ultimo.isoformat()} is {ultimo - atual} in the "
                    "future -- a wrong clock, or a corrupted or "
                    "edited record (the references are each live "
                    "wallet's latest witness -- pending journal, "
                    "state marker, evolution -- and each cohort "
                    "thesis's last tape line, so check them); a "
                    "wallet holding that record refuses every cycle "
                    f"before {(ultimo + piso).isoformat()}, but this "
                    f"tape records again from "
                    f"{(min(referencias) + piso).isoformat()} if the "
                    "records do not change, when the first wallet "
                    "stops refusing and its legitimate cycle needs "
                    "the row (an exact instant already on this tape "
                    "is still recorded only once); nothing was "
                    "corrected automatically")}
            return {"recusa": "duplicado", "motivo": (
                    f"ciclo recusado pelas carteiras (ultimo "
                    f"{ultimo.isoformat()}, este {agora}, "
                    f"abaixo do minimo de {INTERVALO_MINIMO_MINUTOS} "
                    "minutos): a fita nao observa o mesmo ciclo duas vezes")}
    except Exception:  # noqa: BLE001 -- doubt records, never suppresses
        return None
    return None


def ciclo_ja_observado(caminho_fita: Path, agora: str, *,
                       instante_exato: bool = True) -> str | None:
    """Why this observation is refused, in words, or None.

    The string door, for the callers that only print or skip on it
    (the funding tape returns nothing at all): the same predicate
    and the same words as ``recusa_observacao``, never a second rule.
    """
    recusa = recusa_observacao(caminho_fita, agora,
                               instante_exato=instante_exato)
    return recusa["motivo"] if recusa else None
