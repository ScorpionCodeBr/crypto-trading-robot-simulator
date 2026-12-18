"""Cohort tape identity in the tape guard, and future records named
as future in the cohort and the tapes (named queue, 2026-12-18).

The two live-path slices, and the gate on both: the running samples
do not change.  A valid tape line is this wallet's by the cycle's own
question (``coorte_livro.problema_identidade_tese``), so asking it in
``fitas_idempotentes`` can only move a state the cycle already
refuses by name -- and there it moves toward doubt, which records
the observation, the direction that module already takes for a
wallet behind, missing or unreadable.  The wording slices keep the
refused/accepted set of the base formula over every offset that
matters, and an ordinary duplicate keeps its message word for word.

One thing the words had to get right, measured here rather than
assumed: the tape guard refuses only while EVERY wallet refuses, so
with one wallet ten days in the future and the rest ten minutes old,
the tape records again 45 minutes later -- not when the future
wallet frees.  A message naming only the future record's release
would have sent the reader to wait ten days for a tape that was
already writing.

Also pinned: a future cohort record used to return ``ja_gravado``,
which ``rodar_coorte`` drops -- the dishonest words were not even
visible, and a stopped wallet read as a duplicate that never
happened.  It is ``parada`` now, so it reaches ``problemas``; the
refusal, the files and every count are the base's.

Synthetic fixtures only, fictitious money, no network.
"""
import json
import shutil
from datetime import datetime, timedelta, timezone

import pytest
from _coorte_fixture import A1, gravar_livro, series

from simulador import agente, coorte_livro
from simulador.ciclo_idempotente import (INTERVALO_MINIMO_MINUTOS,
                                         mensagem_recusa_ciclo)
from simulador.config import Config
from simulador.coorte_robo import _rodar_tese, rodar_coorte
from simulador.fitas_idempotentes import _referencias, ciclo_ja_observado
from simulador.kill_switch import KillSwitch

T0 = datetime(2026, 12, 18, 15, 54, tzinfo=timezone.utc)
OFFSETS = (-525600, -1440, -61, -55, -1, -0.001, 0, 0.001, 1, 10, 54,
           54.999, 55, 55.001, 60, 61, 1440, 525600)


def _iso(momento):
    return momento.isoformat()


def _linha(chave, tese="dca", ciclo=3, **extra):
    linha = {"chave": _iso(chave), "ciclo": ciclo, "tese": tese,
             "valor_total_usd": 10_000.0, "eventos": [],
             "taxas_acumuladas_usd": 0.0, "trades_total": 0,
             "carteira_depois": {"caixa_usd": 10_000.0, "posicoes": {},
                                 "cooldowns": {}}}
    linha.update(extra)
    return linha


def _estado(base, ultimo=T0, linhas=("dca",)):
    """A live control plus one cohort ruler, both last seen at ultimo.

    ``linhas`` is the cohort tape, oldest first: a thesis name means
    a valid line of that thesis at ``ultimo``, a dict is written as
    given, a string starting with ``raw:`` is written verbatim.
    """
    base.mkdir(parents=True, exist_ok=True)
    (base / "estado.json").write_text(json.dumps(
        {"caixa_usd": 10_000.0, "ciclos": 5, "posicoes": {},
         "ultimo_ciclo_em": _iso(ultimo)}))
    (base / "evolucao.csv").write_text(
        f"quando,valor_total_usd\n{_iso(ultimo)},10000.0\n")
    pasta = base / "coorte_robo"
    (pasta / "dca").mkdir(parents=True, exist_ok=True)
    (pasta / "manifesto.json").write_text(
        json.dumps({"teses": [], "reguas": ["dca"]}))
    brutas = []
    for i, item in enumerate(linhas):
        if isinstance(item, dict):
            brutas.append(json.dumps(item))
        elif item.startswith("raw:"):
            brutas.append(item[4:])
        else:
            brutas.append(json.dumps(_linha(ultimo, item, ciclo=3 + i)))
    (pasta / "dca" / "ciclos.jsonl").write_text("\n".join(brutas) + "\n")
    return base


def _fita(base):
    return base / "livro_sombra.csv"     # absent: no exact instant


# --- 1. the tape guard asks whose tape the last line is -------------------

def test_own_last_line_is_the_reference_exactly_as_before(tmp_path):
    base = _estado(tmp_path)
    assert _referencias(base) == [T0, T0]
    assert ciclo_ja_observado(_fita(base), _iso(T0 + timedelta(minutes=10)))
    assert ciclo_ja_observado(
        _fita(base), _iso(T0 + timedelta(minutes=61))) is None


@pytest.mark.parametrize("ultima", [
    "controle",                                  # another thesis's tape
    {"chave": _iso(T0), "ciclo": 4},             # no thesis at all
    {"chave": _iso(T0), "ciclo": 4, "tese": None},
    {"chave": _iso(T0), "ciclo": 4, "tese": 3},
    {"chave": _iso(T0), "ciclo": 4, "tese": ["dca"]},
    {"chave": _iso(T0), "ciclo": 4, "tese": "DCA"},
])
def test_a_last_line_that_is_not_this_wallet_is_doubt(tmp_path, ultima):
    # Own line first, the stranger last, both at T0: the base read
    # the stranger's clock and suppressed the observation of a cycle
    # whose cohort wallet the cycle itself stops by name. Doubt
    # records -- never the earlier own line, which would pretend a
    # wallet the cycle refuses is known and in step.
    base = _estado(tmp_path, linhas=("dca", ultima))
    assert _referencias(base) == [T0, None]
    assert ciclo_ja_observado(
        _fita(base), _iso(T0 + timedelta(minutes=10))) is None


def test_the_cycle_already_refuses_that_tape_by_name(tmp_path):
    # Why no valid state can move: the only tapes whose reference
    # changes are tapes the cohort cycle stops on, by name.
    base = _estado(tmp_path, linhas=("dca", "controle"))
    with pytest.raises(coorte_livro.ErroReconciliacao,
                       match="not this wallet"):
        coorte_livro.ler_cauda_ciclos(
            base / "coorte_robo" / "dca" / "ciclos.jsonl", tese="dca")


def test_torn_and_keyless_tails_keep_the_base_reading(tmp_path):
    # A crash mid-append is not a cycle, and a line with no readable
    # key was never the reference: both still fall through to the
    # own line under them, and this check never cuts the file.
    for i, cauda in enumerate(('raw:{"chave": "2026-12-18T15:5',
                               "raw:[1, 2, 3]",
                               {"ciclo": 4, "tese": "controle"},
                               {"chave": "not an instant",
                                "tese": "controle"})):
        base = _estado(tmp_path / str(i), linhas=("dca", cauda))
        assert _referencias(base) == [T0, T0], cauda
    # A torn line over a stranger is still doubt, not the stranger.
    base = _estado(tmp_path / "x",
                   linhas=("controle", 'raw:{"chave": "2026'))
    assert _referencias(base) == [T0, None]


def test_only_the_reference_line_is_judged_declared(tmp_path):
    # Declared limit, pinned so nobody inflates it: this is a bounded
    # last-line reference, not a tape audit. An earlier stranger
    # under an own last line is the cycle's refusal to make, and at
    # +10 minutes every wallet refuses this cycle either way.
    base = _estado(tmp_path, linhas=("controle", "dca"))
    assert _referencias(base) == [T0, T0]
    with pytest.raises(coorte_livro.ErroReconciliacao):
        coorte_livro.ler_cauda_ciclos(
            base / "coorte_robo" / "dca" / "ciclos.jsonl", tese="dca")


# --- 2. a future record on the tapes: same set, honest words -------------

def test_tape_refused_and_accepted_sets_are_the_base_formula(tmp_path):
    base = _estado(tmp_path)
    for minutos in OFFSETS:
        agora = _iso(T0 + timedelta(minutes=minutos))
        mensagem = ciclo_ja_observado(_fita(base), agora)
        assert bool(mensagem) is (minutos < INTERVALO_MINIMO_MINUTOS), minutos
        if mensagem:
            assert ("in the future" in mensagem) is (minutos < 0), minutos
            assert ("duas vezes" in mensagem) is (minutos >= 0), minutos


def test_ordinary_tape_duplicate_is_the_base_word_for_word(tmp_path):
    base = _estado(tmp_path)
    agora = _iso(T0 + timedelta(minutes=10))
    assert ciclo_ja_observado(_fita(base), agora) == (
        f"ciclo recusado pelas carteiras (ultimo {_iso(T0)}, este "
        f"{agora}, abaixo do minimo de {INTERVALO_MINIMO_MINUTOS} "
        "minutos): a fita nao observa o mesmo ciclo duas vezes")
    # The exact instant already on the tape is honest as it stands,
    # future references or not: that row IS recorded.
    _fita(base).write_text(f"quando,moeda\n{agora},bitcoin\n")
    assert ciclo_ja_observado(_fita(base), agora) == (
        "ciclo ja registrado nesta fita; nada duplicado")


def test_mixed_future_tape_names_when_the_tape_really_writes_again(tmp_path):
    # Control ten minutes old, cohort ten days in the future. The
    # base said "the same cycle twice". The truth has two instants:
    # the future wallet frees in ten days, this tape in 45 minutes.
    futuro = T0 + timedelta(days=10)
    base = _estado(tmp_path, ultimo=T0 - timedelta(minutes=10),
                   linhas=(_linha(futuro),))
    mensagem = ciclo_ja_observado(_fita(base), _iso(T0))
    assert "not simply a duplicate" in mensagem
    assert _iso(futuro) in mensagem and "in the future" in mensagem
    assert _iso(futuro + timedelta(minutes=55)) in mensagem
    assert _iso(T0 + timedelta(minutes=45)) in mensagem
    assert "duas vezes" not in mensagem
    assert "corrected automatically" in mensagem
    # And the named instant is the predicate's, to the minute.
    assert ciclo_ja_observado(
        _fita(base), _iso(T0 + timedelta(minutes=44.999)))
    assert ciclo_ja_observado(
        _fita(base), _iso(T0 + timedelta(minutes=45))) is None


def test_all_wallets_in_the_future_still_refuse_until_the_first_frees(
        tmp_path):
    futuro = T0 + timedelta(days=1)
    base = _estado(tmp_path, ultimo=futuro)
    mensagem = ciclo_ja_observado(_fita(base), _iso(T0))
    assert "in the future" in mensagem
    assert _iso(futuro + timedelta(minutes=55)) in mensagem
    assert ciclo_ja_observado(
        _fita(base), _iso(futuro + timedelta(minutes=54.999)))
    assert ciclo_ja_observado(
        _fita(base), _iso(futuro + timedelta(minutes=55))) is None


# --- 3. a future cohort record: same set, visible, honest ----------------

def _tese(base, agora):
    pasta = base / "coorte_robo" / "dca"
    return _rodar_tese(
        "dca", series(), Config(), agora, None, None, pasta, {},
        KillSwitch(path=base / "coorte_robo" / "KILL"),
        agente.VARIANTES["dca"]["versao"])


def test_cohort_refused_and_accepted_sets_are_the_base_formula(tmp_path):
    molde = _estado(tmp_path / "molde")
    for i, minutos in enumerate(OFFSETS):
        base = tmp_path / str(i)
        shutil.copytree(molde, base)
        antes = (base / "coorte_robo" / "dca" / "ciclos.jsonl").read_bytes()
        r = _tese(base, _iso(T0 + timedelta(minutes=minutos)))
        recusado = minutos < INTERVALO_MINIMO_MINUTOS
        assert (r["estado"] != "gravado") is recusado, (minutos, r)
        if recusado:
            assert (base / "coorte_robo" / "dca"
                    / "ciclos.jsonl").read_bytes() == antes, minutos
            if minutos < 0:
                assert r["estado"] == "parada", (minutos, r)
                assert "in the future" in r["motivo"]
                assert "duplicado" not in r["motivo"]
                assert _iso(T0 + timedelta(minutes=55)) in r["motivo"]
            else:
                assert r["estado"] == "ja_gravado", (minutos, r)


def test_cohort_ordinary_duplicate_and_exact_key_are_the_base(tmp_path):
    base = _estado(tmp_path)
    assert _tese(base, _iso(T0 + timedelta(minutes=5))) == {
        "tese": "dca", "estado": "ja_gravado",
        "motivo": ("ciclo duplicado: 5.0 min desde o ultimo, abaixo "
                   f"do minimo de {INTERVALO_MINIMO_MINUTOS} do guarda "
                   "vivo; nada reexecutado")}
    assert _tese(base, _iso(T0)) == {
        "tese": "dca", "estado": "ja_gravado",
        "motivo": "chave do ciclo ja na fita; nada reexecutado"}


def test_future_cohort_wallet_reaches_problemas_not_silence(tmp_path):
    ss = series()
    gravar_livro(tmp_path, ss, A1)
    assert rodar_coorte(ss, Config(), A1, None, None,
                        tmp_path)["gravadas"] == 14
    antes = {p: p.read_bytes()
             for p in (tmp_path / "coorte_robo").rglob("ciclos.jsonl")}
    # An ordinary duplicate is still quiet: no problem invented.
    dup = rodar_coorte(ss, Config(), "2026-12-19T00:05:00+00:00",
                       None, None, tmp_path)
    assert dup["gravadas"] == 0 and dup["problemas"] == []
    # A day before the tape: the base dropped this as ja_gravado.
    r = rodar_coorte(ss, Config(), "2026-12-18T00:00:00+00:00",
                     None, None, tmp_path)
    assert r["gravadas"] == 0 and r["fills"] == 0 and r["recusas"] == 0
    assert len(r["problemas"]) == 14
    assert all(p["estado"] == "parada" and "in the future" in p["motivo"]
               and "2026-12-19T00:55:00+00:00" in p["motivo"]
               for p in r["problemas"])
    assert {p: p.read_bytes() for p in antes} == antes


def test_live_cycle_future_words_are_the_base_word_for_word():
    # The shared helper must not move one byte of the P1 message.
    assert mensagem_recusa_ciclo(
        "2026-12-18T15:54:00+00:00",
        datetime(2027, 12, 18, 15, 54, tzinfo=timezone.utc)) == (
        "cycle refused, not a duplicate: the last recorded cycle "
        "2027-12-18T15:54:00+00:00 is 365 days, 0:00:00 in the future "
        "relative to this cycle 2026-12-18T15:54:00+00:00 -- a wrong "
        "clock, or a corrupted or edited record (the last cycle is "
        "the latest of the state marker, the evolution and the "
        "history, so check all three); the guard refuses every cycle "
        "of this wallet before 2027-12-18T16:49:00+00:00, the first "
        "instant it accepts (55 minutes after that record); nothing "
        "was decided, charged or written, and nothing was corrected "
        "automatically")
