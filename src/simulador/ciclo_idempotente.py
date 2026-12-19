"""Cycle idempotency guard + crash journal (2026-12-18, queue item 1).

Reproduced defects, on a synthetic copy, before this module existed:

- A second cycle five minutes after the first charged a full hour of
  short funding again (accumulated funding US$ 0.10 -> US$ 0.20 on a
  US$ 1,000 short) and advanced the cycle counter, which is DCA's
  clock (weekly buy at cycles 1, 169, ...): every duplicate moves
  the weekly buy one cycle earlier, forever.
- A crash after ``historico.csv`` was appended but before
  ``estado.json`` was saved made the rerun buy again: 2 buys became
  4 history rows and ``trades=4`` for one cycle. A settled-funding
  correction row written in that window was worse: corrections are
  idempotent through the history, so the row survived, the cash did
  not, and the correction was never applied again.

Identity of a cycle. ``agora`` is a fresh timestamp per invocation,
so an exact-timestamp check cannot see a retry, and a UTC-hour bucket
cannot either: the live chain drifts about 61 minutes per cycle
(measured in state/: current cadence minimum 61.1 min between cycles
in every sleeve), so a duplicate of a 15:54 cycle can land at 16:05,
in the next bucket. The guard is therefore a minimum interval: a
cycle starting less than ``INTERVALO_MINIMO_MINUTOS`` after the last
recorded cycle of the same wallet is the same hourly cycle arriving
twice, and is refused loudly, touching nothing. 55 minutes sits
below every measured live interval (61.1+) and below the exact-hour
cycles the tests and a punctual scheduler produce, and far above a
retry, a manual re-dispatch or a queued backup run released early.
If the cadence ever stops being hourly, this constant must change
with it -- that is a dated decision, not a silent edit.

The last cycle time comes from the ``ultimo_ciclo_em`` marker this
guard writes into ``estado.json``, falling back to the last
evolution (then history) row, so a state written before the guard
existed is already protected on the first guarded cycle.

Crash journal. Decisions are computed in memory; before any file is
touched, the whole cycle -- decision rows (funding corrections
included), the resulting wallet, counters and prices -- is written
atomically to ``ciclo_pendente.json`` beside the state. Applying the
journal is idempotent: history rows already present (compared as a
multiset for that timestamp) are not appended again, the state is
rewritten whole, the evolution row is appended only if absent, and
the journal is deleted last. A journal found at the start of a cycle
is a crash mid-persistence: it is finished exactly once, loudly,
before anything new is decided. A corrupt journal raises -- guessing
what a half-persisted cycle did would fabricate a wallet.

P1 gate. A normal cycle decides, charges and writes exactly what it
wrote before; the only new bytes are the ``ultimo_ciclo_em`` marker
(and the transient journal, deleted on success). Equivalence is
proved in tests/test_ciclo_idempotente.py by running the pre-guard
persistence sequence and the guarded one on identical copies.
Funding still charges a fixed one hour per cycle: charging real
elapsed hours would change live fees mid-sample and stays a named
queue item for the next sample, not part of this guard.

Honest limits: a crash inside a single CSV row append can leave a
torn last line, which the multiset check cannot recognise as the row
it was; the journal then re-appends that row beside the fragment
(visible, never silent, and the state is still the journal's). The
guard is per wallet; the shadow tapes written before the theses in
``_cmd_ciclo`` used to gain a duplicate observation on a refused
cycle, and now read this same identity from the wallets
(fitas_idempotentes.py, whose honest limit is the orphan row a
crash before any wallet leaves beside the retry's own). Fictitious
money only.
"""
from __future__ import annotations

import csv
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

from simulador.estado_atomico import (MAX_ESTADO_BYTES,
                                     escrever_json_atomico, loads_finito)
from simulador.texto_recusa import recusa_do_valor

INTERVALO_MINIMO_MINUTOS = 55
NOME_JOURNAL = "ciclo_pendente.json"


def _instante(texto: str | None) -> datetime | None:
    if not texto:
        return None
    try:
        quando = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (quando if quando.tzinfo else quando.replace(tzinfo=timezone.utc))


def ultimo_ciclo_em(estado: dict, linhas_evolucao: list,
                    historico: list) -> datetime | None:
    """When this wallet last ran a cycle: the LATEST witness.

    Marker-first had a hole (2026-12-18 hunt): a corrupt state
    recovered from backup carries the PREVIOUS cycle's marker,
    while evolucao/historico already hold the lost cycle -- a
    retry 29 minutes after that lost cycle read 90 minutes from
    the backup marker, was not a duplicate, and charged the hour
    again.  In a normal cycle the marker equals the last
    evolution row, so the maximum changes no valid byte.
    """
    candidatos = [_instante(estado.get("ultimo_ciclo_em"))]
    for linhas in (linhas_evolucao, historico):
        for linha in reversed(linhas):
            quando = _instante(linha.get("quando"))
            if quando is not None:
                candidatos.append(quando)
                break
    conhecidos = [c for c in candidatos if c is not None]
    return max(conhecidos) if conhecidos else None


def ciclo_duplicado(agora: str, ultimo: datetime | None) -> bool:
    """True when ``agora`` is the same hourly cycle arriving twice."""
    atual = _instante(agora)
    if atual is None or ultimo is None:
        return False
    return atual - ultimo < timedelta(minutes=INTERVALO_MINIMO_MINUTOS)


def recusa_ciclo(agora: str, ultimo: datetime | None) -> str | None:
    """Why the guard refuses, as a code: ``duplicado``,
    ``registro_futuro``, or None to run.

    The predicate is ``ciclo_duplicado`` whole -- same refused and
    accepted sets, to the minute -- and the split is the one the
    messages below already make (a last cycle after this one is a
    wrong clock or an edited record, never the same hour twice).
    It exists so a return field can say which refusal happened
    without anyone parsing the alert back (named queue 2026-12-18:
    ``duplicado_ignorado: True`` was still returned for a future
    record, under words that said the opposite).
    """
    if not ciclo_duplicado(agora, ultimo):
        return None
    return "registro_futuro" if ultimo > _instante(agora) else "duplicado"


def mensagem_ciclo_futuro(agora: str, ultimo: datetime,
                          testemunha: str, ressalva: str = "") -> str | None:
    """The future-record words for one wallet, or None when it is not.

    One wording for every per-wallet interval guard, so the cohort
    (``coorte_robo``, named queue 2026-12-18) does not grow a second
    diagnosis that can drift from this one: only the witness differs
    -- the live wallet's latest of marker, evolution and history, the
    cohort thesis's last tape line -- plus any reservation the
    caller's own guard needs (an exact cohort cycle key already on
    the tape stays a named no-op, so its first accepted instant is
    the interval guard's, qualified).  Words only: the caller has
    already refused by its own predicate, and nothing here accepts,
    refuses or corrects anything.
    """
    atual = _instante(agora)
    if atual is None or ultimo <= atual:
        return None
    livre = ultimo + timedelta(minutes=INTERVALO_MINIMO_MINUTOS)
    return (f"cycle refused, not a duplicate: the last recorded "
            f"cycle {ultimo.isoformat()} is {ultimo - atual} in "
            f"the future relative to this cycle {agora} -- a "
            f"wrong clock, or a corrupted or edited record "
            f"({testemunha}); "
            f"the guard refuses every cycle of this wallet "
            f"before {livre.isoformat()}, the first instant it "
            f"accepts ({INTERVALO_MINIMO_MINUTOS} minutes after "
            f"that record){ressalva}; nothing was decided, charged "
            "or written, and nothing was corrected automatically")


def mensagem_recusa_ciclo(agora: str, ultimo: datetime) -> str:
    """Why a refused cycle was refused, in words that fit the case.

    Dated queue item 13 (2026-12-18): a last recorded cycle far in
    the future refuses every cycle until time catches up -- safe
    and loud, but it said "duplicate cycle", sending whoever reads
    the alert hunting a retry that never happened, and never naming
    the instant the wallet frees.  Only the words change here: the
    caller has already refused by ``ciclo_duplicado``, whose
    predicate, return value and untouched files are exactly the
    base's (pinned in tests/test_item13_resto_2026_12_18.py), and
    an ordinary duplicate keeps its message word for word.  Nothing
    is corrected automatically: a future witness is a wrong clock
    or an edited record, and rewriting either in silence would
    fabricate the sample's own clock mid-P1.  Whether a wallet may
    ever be freed before time catches up is a dated decision, not
    a message edit.
    """
    futuro = mensagem_ciclo_futuro(
        agora, ultimo,
        "the last cycle is the latest of the state marker, the "
        "evolution and the history, so check all three")
    if futuro is not None:
        return futuro
    return (f"duplicate cycle refused: last cycle {ultimo.isoformat()}, "
            f"this one {agora}, under the "
            f"{INTERVALO_MINIMO_MINUTOS}-minute minimum for an hourly "
            "cycle; nothing was decided, charged or written")


def caminho_journal(estado_path: Path) -> Path:
    return Path(estado_path).parent / NOME_JOURNAL


def gravar_journal(estado_path: Path, journal: dict) -> Path:
    alvo = caminho_journal(estado_path)
    escrever_json_atomico(alvo, journal, backups=0)
    return alvo


def _chave_linha(linha: dict, chaves: tuple) -> tuple:
    return tuple("" if linha.get(c) is None else str(linha.get(c))
                 for c in chaves)


def _linhas_que_faltam(historico_path: Path, decisoes: list,
                       conhecidas: list | None = None) -> list:
    """Decision rows not yet in the history, as a multiset difference.

    Rows are compared on their own keys, as the strings CSV stores,
    so a schema column added later (blank in old rows) does not make
    an already-written row look new.
    """
    if not decisoes:
        return []
    quando = decisoes[0].get("quando")
    if conhecidas is not None:
        # The normal path already read the history once this cycle;
        # reading the growing file again to find nothing is waste.
        existentes = [r for r in conhecidas if r.get("quando") == quando]
    elif historico_path.exists():
        with historico_path.open(encoding="utf-8", newline="") as f:
            existentes = [r for r in csv.DictReader(f)
                          if r.get("quando") == quando]
    else:
        return list(decisoes)
    if not existentes:
        return list(decisoes)
    # Same multiset difference, indexed (dated queue item 13): the
    # base rebuilt a Counter over every existing row AND rescanned
    # them for every decision -- quadratic in a hostile same-instant
    # file (n=1,000 1.3 s CPU, n=2,000 5.2 s, 2026-12-18; the live
    # instant is ~22 rows). One index per distinct decision schema,
    # rows in file order, consumption marked rather than popped, so
    # a row taken under one schema is gone under every other and the
    # row taken is always the first match the base popped. Linear
    # per distinct schema; a file inventing a new schema per row is
    # still schema-count times rows, declared, not hidden.
    faltam, consumidas, indices = [], set(), {}
    for decisao in decisoes:
        chaves = tuple(decisao.keys())
        if chaves not in indices:
            indice: dict = {}
            for i, r in enumerate(existentes):
                indice.setdefault(_chave_linha(r, chaves), deque()).append(i)
            indices[chaves] = indice
        candidatos = indices[chaves].get(_chave_linha(decisao, chaves), [])
        while candidatos and candidatos[0] in consumidas:
            candidatos.popleft()
        if candidatos:
            consumidas.add(candidatos.popleft())
        else:
            faltam.append(decisao)
    return faltam


def _fechar_linha_rasgada(caminho: Path) -> None:
    """End a torn final line before appending beside it.

    A crash inside one CSV append leaves a fragment with no
    newline; appending straight after it GLUES the re-applied row
    onto the fragment (2026-12-18 hunt: one unparseable record,
    the recovered buy lost as a row), where the docstring above
    promised the row beside the fragment.  One newline, only when
    the file does not end in one; a settled file is untouched.
    """
    caminho = Path(caminho)
    if not caminho.exists() or caminho.stat().st_size == 0:
        return
    with caminho.open("rb") as f:
        f.seek(-1, 2)
        if f.read(1) == b"\n":
            return
    with caminho.open("ab") as f:
        f.write(b"\n")


def aplicar_journal(journal: dict, estado_path: Path,
                    historico_path: Path, evolucao_path: Path,
                    config, historico_antes: list | None = None,
                    evolucao_antes: list | None = None) -> dict:
    """Persist one journaled cycle, idempotently; return its evolution.

    Safe to run any number of times: history rows already present are
    skipped, the state is rewritten whole from the journal, and the
    evolution row is appended only when its timestamp is absent.
    """
    from simulador.agente import (registrar_evolucao, registrar_historico,
                                  salvar_estado)
    from simulador.portfolio import Carteira

    carteira = Carteira(config)
    dados = journal["carteira"]
    carteira.caixa_usd = dados["caixa_usd"]
    carteira.posicoes = dados["posicoes"]
    carteira.funding_acumulado_usd = dados["funding_acumulado_usd"]
    carteira.cooldowns = dados["cooldowns"]

    faltam = _linhas_que_faltam(historico_path, journal["decisoes"],
                                historico_antes)
    if faltam:
        _fechar_linha_rasgada(historico_path)
    for decisao in faltam:
        registrar_historico(historico_path, decisao)
    salvar_estado(estado_path, carteira, journal["ciclo"],
                  trades_total=journal["trades_total"],
                  ultimo_ciclo_em=journal["quando"])
    linhas_evolucao = evolucao_antes
    if linhas_evolucao is None and evolucao_path.exists():
        with evolucao_path.open(encoding="utf-8", newline="") as f:
            linhas_evolucao = list(csv.DictReader(f))
    if linhas_evolucao:
        for linha in linhas_evolucao:
            if linha.get("quando") == journal["quando"]:
                return {"quando": journal["quando"],
                        "retorno_pct": float(linha.get("retorno_pct") or 0),
                        "taxas_acumuladas_usd": float(
                            linha.get("taxas_acumuladas_usd") or 0),
                        "ja_registrada": True}
    _fechar_linha_rasgada(evolucao_path)
    return registrar_evolucao(
        evolucao_path, journal["quando"], carteira, journal["precos"],
        journal["capital_inicial"], journal["taxas_acumuladas"],
        trades_total=journal["trades_total"])


def recuperar_ciclo_pendente(estado_path: Path, historico_path: Path,
                             evolucao_path: Path, config) -> dict | None:
    """Finish a crashed cycle exactly once; None when there is none."""
    alvo = caminho_journal(estado_path)
    if not alvo.exists():
        return None
    if alvo.stat().st_size > MAX_ESTADO_BYTES:
        raise RuntimeError(
            f"{alvo} is {alvo.stat().st_size} bytes, above the declared "
            f"cap ({MAX_ESTADO_BYTES}); a cycle journal is a few KB, "
            "refusing to load it")
    # Finite and whole BEFORE any file is touched (2026-12-18 hunt):
    # a journal holding NaN parsed fine, appended its nan rows to
    # historico.csv, and only then raised in the atomic state write
    # -- history poisoned, state never written, every retry the
    # same.  A missing key did the same partial dance.
    try:
        journal = loads_finito(alvo.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError) as erro:
        raise RuntimeError(
            f"{alvo} is not a readable cycle journal ({erro}); "
            "refusing to guess what a half-persisted cycle did") from None
    exigidas = ("quando", "ciclo", "decisoes", "carteira",
                "trades_total", "taxas_acumuladas", "precos",
                "capital_inicial")
    if not isinstance(journal, dict) or any(
            c not in journal for c in exigidas) or not isinstance(
            journal.get("decisoes"), list) or not isinstance(
            journal.get("carteira"), dict) or any(
            c not in journal["carteira"] for c in
            ("caixa_usd", "posicoes", "funding_acumulado_usd",
             "cooldowns")):
        raise RuntimeError(
            f"{alvo} is not a cycle journal; refusing to guess what a "
            "half-persisted cycle did")
    # Types too, before any file is touched (2026-12-18 seams):
    # presence and finiteness let a text cash append its history rows
    # and only then crash the save, a boolean cash commit a US$ 1
    # wallet, and ``ciclo: "11"`` commit a state the next cycle
    # tripped on. The wallet asks the live load's own question.
    from simulador.agente import problema_carteira
    from simulador.portfolio import numero_finito, preco_valido

    def _inteiro(valor):
        return (not isinstance(valor, bool) and isinstance(valor, int)
                and valor >= 0)

    problema = problema_carteira(journal["carteira"])
    if problema is None and _instante(journal["quando"]) is None:
        # Bounded like every refusal in the family (2026-12-18): a
        # giant quando was repr'd whole into the journal refusal.
        problema = recusa_do_valor("quando is not an instant (",
                                   journal["quando"])
    if problema is None and not (_inteiro(journal["ciclo"])
                                 and _inteiro(journal["trades_total"])):
        problema = "ciclo/trades_total is not a non-negative integer"
    if problema is None and not (numero_finito(journal["taxas_acumuladas"])
                                 and journal["taxas_acumuladas"] >= 0
                                 and preco_valido(journal["capital_inicial"])):
        problema = "accumulated fees or initial capital is not money"
    if problema is None and not (isinstance(journal["precos"], dict)
                                 and all(preco_valido(p) for p in
                                         journal["precos"].values())):
        problema = "precos is not an object of positive finite prices"
    if problema is None and not all(
            isinstance(d, dict) and all(
                v is None or isinstance(v, str) or numero_finito(v)
                for v in d.values())
            for d in journal["decisoes"]):
        problema = "a decision row is not a record of text and numbers"
    if problema:
        raise RuntimeError(
            f"{alvo} is not a cycle journal ({problema}); refusing to "
            "guess what a half-persisted cycle did, and no file was "
            "touched")
    aplicar_journal(journal, estado_path, historico_path, evolucao_path,
                    config)
    alvo.unlink()
    return journal
