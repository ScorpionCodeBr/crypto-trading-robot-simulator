"""Cohort line fields and the identity reason's ceiling (2026-12-18).

Named queue, two slices. (1) A line valid by
``problema_linha_coorte`` but missing ``taxas_acumuladas_usd`` or
``trades_total`` died in ``KeyError`` per thesis when the cycle built
the next line (fail-safe, no wrong money, but corruption without its
name). The audit behind the fix, every field a consumer reads from a
cohort line without ``.get``: the cycle path -- the one this question
guards -- reads ``chave``, ``ciclo``, ``valor_total_usd``,
``carteira_depois`` (and its ``caixa_usd``, already required finite by
``problema_carteira``), ``taxas_acumuladas_usd`` and ``trades_total``;
only the last two were unasked. The report's own strict reader already
requires the fields only it reads (``versao``, ``caixa_usd``,
``exposicao_long_usd``) before indexing them, the wallet alert and the
idempotent-tape guard read with ``.get`` only, replay guards fill
fields before indexing them, and the cache writer indexes a line the
cycle just built, never one read from the tape. So the cycle does not
stop a thesis over a report-only field, and no valid line moves.

(2) The thesis-identity refusal was uncapped on the cycle path: a
100,000-character thesis made a 100,040-character reason (measured;
the report already cuts its error at 200). The reason itself now fits
that same 200, both wallets still named. Paper trading only.
"""
import json
import math

import pytest

from simulador import coorte_livro


def _linha(**muda):
    linha = {"chave": "2026-12-19T00:00:00+00:00", "ciclo": 1,
             "tese": "controle", "versao": "v", "eventos": [],
             "carteira_depois": {"caixa_usd": 10_000.0, "posicoes": {},
                                 "cooldowns": {}},
             "valor_total_usd": 10_000.0, "caixa_usd": 10_000.0,
             "exposicao_long_usd": 0.0, "taxas_acumuladas_usd": 0.0,
             "trades_total": 0}
    linha.update(muda)
    return linha


@pytest.mark.parametrize("campo", ["taxas_acumuladas_usd", "trades_total"])
def test_missing_counter_stops_by_name_never_a_keyerror(tmp_path, campo):
    linha = _linha()
    del linha[campo]
    assert campo in coorte_livro.problema_linha_coorte(linha, tese="controle")
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text(json.dumps(linha) + "\n", encoding="utf-8")
    with pytest.raises(coorte_livro.ErroReconciliacao, match=campo):
        coorte_livro.ler_cauda_ciclos(caminho, tese="controle")
    with pytest.raises(coorte_livro.ErroReconciliacao, match=campo):
        coorte_livro.ler_todos_ciclos(caminho, tese="controle")
    # Whole corruption is never cut in silence like a truncated append.
    assert caminho.read_text(encoding="utf-8").strip()


@pytest.mark.parametrize("ruim", [True, "1.20", None, math.nan, math.inf,
                                  10 ** 400, [1.2]])
def test_accumulated_fees_are_a_finite_number_never_a_boolean(ruim):
    # True traded as US$ 1 of fees and text died in TypeError unnamed;
    # the same finite-number rule valor_total_usd already lives under.
    problema = coorte_livro.problema_linha_coorte(
        _linha(taxas_acumuladas_usd=ruim), tese="controle")
    assert problema and "taxas_acumuladas_usd" in problema


@pytest.mark.parametrize("ruim", [True, 1.5, 1.0, -1, "3", None, math.nan])
def test_trades_total_is_a_counter_like_ciclo(ruim):
    # True was one trade, 1.5 trades carried forward in silence, text
    # died unnamed: a non-negative integer, ciclo's own rule.
    problema = coorte_livro.problema_linha_coorte(
        _linha(trades_total=ruim), tese="controle")
    assert problema and "trades_total" in problema


def test_writer_shape_and_edges_stay_valid(tmp_path):
    for linha in (_linha(), _linha(taxas_acumuladas_usd=0, trades_total=0),
                  _linha(taxas_acumuladas_usd=12.34, trades_total=7)):
        assert coorte_livro.problema_linha_coorte(
            linha, tese="controle") is None
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text(json.dumps(_linha()) + "\n", encoding="utf-8")
    assert coorte_livro.ler_cauda_ciclos(
        caminho, tese="controle")[0] == [_linha()]
    # Deliberately not stricter: fields only the report reads stay the
    # report reader's refusal, never a stopped live thesis.
    sem_relatorio = _linha()
    for campo in ("versao", "caixa_usd", "exposicao_long_usd"):
        del sem_relatorio[campo]
    assert coorte_livro.problema_linha_coorte(
        sem_relatorio, tese="controle") is None


def test_identity_reason_normal_words_are_byte_identical():
    pergunta = coorte_livro.problema_identidade_tese
    assert pergunta({"tese": "dca"}, "controle") == (
        "tese is 'dca', not this wallet ('controle')")
    assert pergunta({}, "controle") == (
        "tese is None, not this wallet ('controle')")
    assert pergunta({"tese": 123}, "controle") == (
        "tese is 123, not this wallet ('controle')")
    assert pergunta({"tese": "controle"}, "controle") is None
    longa = "t" * 70          # long, but the whole reason fits: exact
    assert pergunta({"tese": "dca"}, longa) == (
        f"tese is 'dca', not this wallet ({longa!r})")


def test_hundred_thousand_character_thesis_reason_fits_the_ceiling():
    motivo = coorte_livro.problema_identidade_tese(
        {"tese": "x" * 100_000}, "controle")
    assert len(motivo) <= 200
    assert motivo.startswith("tese is 'xxx")
    assert "100000 chars" in motivo
    assert motivo.endswith("not this wallet ('controle')")
    # Both sides hostile, and a thesis that is not text at all.
    for linha, tese in (({"tese": "x" * 100_000}, "y" * 100_000),
                        ({"tese": ["x" * 100_000]}, "controle"),
                        ({"tese": "\n" * 50_000}, "controle")):
        motivo = coorte_livro.problema_identidade_tese(linha, tese)
        assert len(motivo) <= 200 and "not this wallet" in motivo


def test_cycle_path_refusal_of_a_hostile_tape_is_bounded(tmp_path):
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text(
        json.dumps(_linha(tese="x" * 100_000)) + "\n", encoding="utf-8")
    with pytest.raises(coorte_livro.ErroReconciliacao) as erro:
        coorte_livro.ler_cauda_ciclos(caminho, tese="controle")
    texto = str(erro.value)
    assert "controle" in texto and "100000 chars" in texto
    assert len(texto) < 400     # path + the 200-character reason


def test_missing_positions_never_rebase_the_wallet_empty(tmp_path):
    # carteira_depois.posicoes is the one nested field the report
    # indexes without .get (KeyError, wallet unreadable) while the
    # cycle defaulted it to {}: a tape line without it traded on with
    # every position silently gone and the cash kept. The writer
    # always commits it; problema_carteira judges its shape, this
    # question asks that it exists. Cooldowns stay optional, exactly
    # as every consumer reads them.
    linha = _linha()
    del linha["carteira_depois"]["posicoes"]
    problema = coorte_livro.problema_linha_coorte(linha, tese="controle")
    assert problema and "posicoes" in problema
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text(json.dumps(linha) + "\n", encoding="utf-8")
    with pytest.raises(coorte_livro.ErroReconciliacao, match="posicoes"):
        coorte_livro.ler_cauda_ciclos(caminho, tese="controle")
    sem_cooldowns = _linha()
    del sem_cooldowns["carteira_depois"]["cooldowns"]
    assert coorte_livro.problema_linha_coorte(
        sem_cooldowns, tese="controle") is None
