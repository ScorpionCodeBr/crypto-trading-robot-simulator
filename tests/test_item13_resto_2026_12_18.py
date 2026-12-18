"""Dated queue item 13, safe residue only (2026-12-18, 19:42 round).

Two offline slices, synthetic and labelled, fictitious money only:

- ``.bak1`` was the one non-atomic write left in the atomic state:
  ``write_bytes`` straight onto the backup, of bytes re-read after
  the file had been validated.  A crash mid-copy left a torn backup
  exactly where recovery looks first, and a file swapped between
  validation and copy was backed up corrupt.  Now the validated
  bytes themselves land by temp file, fsync and replace, like the
  state.  A valid file backs up byte for byte as before.
- A last recorded cycle far in the future refuses every cycle until
  time catches up -- safe and loud, but it said "duplicate cycle",
  which sends whoever reads the alert hunting a retry that never
  happened.  Only the words change: the predicate, the return value
  and the untouched files are pinned below against the base formula.

The rest of item 13 is deliberately NOT built here: merging
different files of one wallet is a tested policy, a flock timeout
turns a cycle that would wait into a cycle that fails, and pinning
needs verified SHAs.  Those stay open decisions, not repairs.
"""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from simulador import estado_atomico
from simulador.ciclo_idempotente import INTERVALO_MINIMO_MINUTOS, ciclo_duplicado
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.estado_atomico import (carregar_com_recuperacao,
                                      escrever_json_atomico)
from simulador.main import _rodar_uma_tese

AGORA = "2026-12-18T15:54:00+00:00"
SERIES = [SeriePrecos("bitcoin", [100.0] * 40)]


# --- .bak1: atomic, and of the bytes that were validated ----------------

def test_crash_mid_backup_copy_never_leaves_a_torn_bak1(tmp_path,
                                                         monkeypatch):
    alvo = tmp_path / "estado.json"
    antigo = b'{"caixa_usd": 10000.0, "ciclos": 8, "nota": "inteiro"}'
    alvo.write_bytes(antigo)
    real = Path.write_bytes

    def rasgado(self, dados):
        # The base copied with write_bytes: half the bytes, then die.
        real(self, dados[:len(dados) // 2])
        raise OSError("simulated crash mid-backup-copy")

    monkeypatch.setattr(Path, "write_bytes", rasgado)
    try:
        escrever_json_atomico(alvo, {"caixa_usd": 9990.0, "ciclos": 9})
    except OSError:
        pass
    monkeypatch.undo()
    bak1 = tmp_path / "estado.json.bak1"
    assert not bak1.exists() or bak1.read_bytes() == antigo
    # The state is the old one or the new one, never half of either.
    assert json.loads(alvo.read_text())["ciclos"] in (8, 9)


def test_file_swapped_after_validation_is_not_backed_up_corrupt(
        tmp_path, monkeypatch):
    alvo = tmp_path / "estado.json"
    alvo.write_bytes(b'{"caixa_usd": 10000.0, "ciclos": 8}')
    real = Path.read_bytes

    def trocado(self):
        # Whatever the copy re-reads is no longer what was validated.
        return b'{"caixa_usd": CORRUPT' if self == alvo else real(self)

    monkeypatch.setattr(Path, "read_bytes", trocado)
    escrever_json_atomico(alvo, {"caixa_usd": 9990.0, "ciclos": 9})
    monkeypatch.undo()
    bak1 = tmp_path / "estado.json.bak1"
    assert not bak1.exists() or json.loads(bak1.read_text())["ciclos"] == 8


def test_failed_backup_replace_leaves_state_and_no_temp(tmp_path,
                                                         monkeypatch):
    alvo = tmp_path / "estado.json"
    antigo = b'{"caixa_usd": 10000.0, "ciclos": 8}'
    alvo.write_bytes(antigo)
    (tmp_path / "estado.json.bak1").write_bytes(b'{"ciclos": 7}')
    real = os.replace

    def falha_no_bak1(origem, destino):
        if str(destino).endswith(".bak1") and str(origem).endswith(".tmp"):
            raise OSError("simulated disk failure")
        return real(origem, destino)

    monkeypatch.setattr(estado_atomico.os, "replace", falha_no_bak1)
    with pytest.raises(OSError):
        escrever_json_atomico(alvo, {"caixa_usd": 9990.0, "ciclos": 9})
    monkeypatch.undo()
    assert alvo.read_bytes() == antigo          # loud, state untouched
    assert not (tmp_path / "estado.json.bak1").exists()   # rotated, not torn
    assert (tmp_path / "estado.json.bak2").read_bytes() == b'{"ciclos": 7}'
    assert not list(tmp_path.glob("*.tmp"))


@pytest.mark.parametrize("antigo", [
    b'{"caixa_usd": 1.5, "ciclos": 8}',
    '{"caixa_usd": 1.5, "ciclos": 8, "nota": "çãé — fictício"}'.encode(),
    b'{\r\n  "caixa_usd": 1.5,\r\n  "ciclos": 8\r\n}\r\n',
    b'  {"ciclos": 8, "posicoes": {"bitcoin": {"qtd": 0.1}}}   \n\n',
    b'{"ciclos": 8, "grande": ' + b'1' * 400 + b'}',
])
def test_valid_backup_is_byte_identical_and_rotation_unchanged(tmp_path,
                                                               antigo):
    alvo = tmp_path / "estado.json"
    alvo.write_bytes(antigo)
    (tmp_path / "estado.json.bak1").write_bytes(b'{"ciclos": 7}')
    (tmp_path / "estado.json.bak2").write_bytes(b'{"ciclos": 6}')
    novo = {"caixa_usd": 9990.0, "ciclos": 9}
    escrever_json_atomico(alvo, novo)
    # Exactly the bytes that were there -- never a re-serialisation.
    assert (tmp_path / "estado.json.bak1").read_bytes() == antigo
    assert (tmp_path / "estado.json.bak2").read_bytes() == b'{"ciclos": 7}'
    assert (tmp_path / "estado.json.bak3").read_bytes() == b'{"ciclos": 6}'
    assert alvo.read_text() == json.dumps(novo, indent=2,
                                          ensure_ascii=False,
                                          allow_nan=False)
    assert not list(tmp_path.glob("*.tmp"))


@pytest.mark.parametrize("invalido", [
    b'{"caixa_usd": ', b'[1, 2]', b'{"caixa_usd": NaN}', b'"texto"',
    b'{"ciclos": 8}\xff',
])
def test_unreadable_current_still_never_rotates_over_a_good_backup(
        tmp_path, invalido):
    alvo = tmp_path / "estado.json"
    alvo.write_bytes(invalido)
    (tmp_path / "estado.json.bak1").write_bytes(b'{"ciclos": 7}')
    escrever_json_atomico(alvo, {"caixa_usd": 9990.0, "ciclos": 9})
    assert (tmp_path / "estado.json.bak1").read_bytes() == b'{"ciclos": 7}'
    assert not (tmp_path / "estado.json.bak2").exists()


def test_no_backups_and_absent_file_unchanged(tmp_path):
    alvo = tmp_path / "estado.json"
    escrever_json_atomico(alvo, {"ciclos": 1})
    assert not list(tmp_path.glob("*.bak*"))
    escrever_json_atomico(alvo, {"ciclos": 2}, backups=0)
    assert not list(tmp_path.glob("*.bak*"))
    escrever_json_atomico(alvo, {"ciclos": 3}, backups=1)
    assert json.loads((tmp_path / "estado.json.bak1").read_text()) == {
        "ciclos": 2}
    assert not (tmp_path / "estado.json.bak2").exists()


def test_recovery_reads_the_atomic_backup(tmp_path):
    alvo = tmp_path / "estado.json"
    escrever_json_atomico(alvo, {"caixa_usd": 10000.0, "ciclos": 8})
    escrever_json_atomico(alvo, {"caixa_usd": 9990.0, "ciclos": 9})
    alvo.write_bytes(b'{"caixa_usd": ')          # crash elsewhere, later
    dados, origem = carregar_com_recuperacao(
        alvo, chaves_obrigatorias=("caixa_usd", "ciclos"))
    assert (dados["ciclos"], origem) == (8, "bak1")


# --- a future last cycle: same refusal, honest words -------------------

def _run(base, agora):
    return _rodar_uma_tese(SERIES, Config(), base / "estado.json",
                           base / "historico.csv", base / "evolucao.csv",
                           "dca", {}, agora)


def _seed(base, marcador):
    base.mkdir(parents=True, exist_ok=True)
    (base / "estado.json").write_text(json.dumps(
        {"caixa_usd": 10000.0, "ciclos": 10, "trades": 0, "posicoes": {},
         "funding_acumulado_usd": 0.0, "cooldowns": {},
         "ultimo_ciclo_em": marcador}))


def test_future_marker_says_future_not_duplicate_and_touches_nothing(
        tmp_path, capsys):
    futuro = "2027-12-18T15:54:00+00:00"
    _seed(tmp_path, futuro)
    antes = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    r = _run(tmp_path, AGORA)
    saida = capsys.readouterr().out
    # The refusal itself is the base's.  The field was the named
    # queue's own later slice (2026-12-18): a future record no longer
    # returns duplicado_ignorado True under words saying the opposite
    # -- ciclo_recusado is "skipped", recusa says why.  Every consumer
    # was read first; none in production decides from the old field.
    assert r == {"quando": AGORA, "duplicado_ignorado": False,
                 "ciclo_recusado": True, "recusa": "registro_futuro",
                 "ultimo_ciclo_em": futuro, "variante": "dca"}
    assert {p.name: p.read_bytes()
            for p in tmp_path.iterdir()} == antes
    assert "in the future" in saida and "not a duplicate" in saida
    assert "duplicate cycle refused" not in saida
    # When it frees: the marker plus the minimum interval, named --
    # "until time catches up" alone would free it 55 minutes early
    # in the reader's head.
    assert "2027-12-18T16:49:00+00:00" in saida
    assert "nothing was decided, charged or written" in saida
    assert "automatically" in saida     # no silent self-correction


def test_ordinary_duplicate_message_is_the_base_word_for_word(tmp_path,
                                                               capsys):
    _seed(tmp_path, AGORA)
    r = _run(tmp_path, "2026-12-18T15:59:00+00:00")
    assert r["duplicado_ignorado"] is True
    assert capsys.readouterr().out == (
        f"ALERT: [dca] duplicate cycle refused: last cycle {AGORA}, "
        "this one 2026-12-18T15:59:00+00:00, under the "
        f"{INTERVALO_MINIMO_MINUTOS}-minute minimum for an hourly "
        "cycle; nothing was decided, charged or written\n")


def test_refused_and_accepted_sets_are_the_base_formula():
    from simulador.ciclo_idempotente import mensagem_recusa_ciclo

    ultimo = datetime(2026, 12, 18, 15, 54, tzinfo=timezone.utc)
    # Minutes from the last cycle, across every boundary that matters:
    # a year early, the marker itself, just under, exactly, the hour.
    for minutos in (-525600, -1440, -61, -55, -1, -0.001, 0, 1, 54,
                    54.999, 55, 55.001, 60, 61, 1440, 525600):
        agora = (ultimo + timedelta(minutes=minutos)).isoformat()
        # The base predicate, restated: nothing accepted or refused
        # one cycle more or less by the new words.
        assert ciclo_duplicado(agora, ultimo) is (
            minutos < INTERVALO_MINIMO_MINUTOS), minutos
        if minutos < INTERVALO_MINIMO_MINUTOS:
            mensagem = mensagem_recusa_ciclo(agora, ultimo)
            assert ("in the future" in mensagem) is (minutos < 0), minutos
            assert ("duplicate cycle refused" in mensagem) is (
                minutos >= 0), minutos
    assert ciclo_duplicado(AGORA, None) is False
    assert ciclo_duplicado("not an instant", ultimo) is False


def test_future_witness_is_not_called_only_a_marker():
    from simulador.ciclo_idempotente import mensagem_recusa_ciclo

    # ultimo_ciclo_em is the LATEST witness -- marker, evolution or
    # history -- so a future evolution row must not send the reader
    # to estado.json alone.
    ultimo = datetime(2027, 1, 1, tzinfo=timezone.utc)
    mensagem = mensagem_recusa_ciclo(AGORA, ultimo)
    assert "marker" in mensagem and "evolution" in mensagem
    assert "history" in mensagem
