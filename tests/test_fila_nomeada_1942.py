"""Named code queue items 1 and 2 (DATED_QUEUE.md, 2026-12-18).

1. Thesis identity in the cohort report reader. The cycle and the
   wallet alert have asked whose tape this is since 0.7.10; the
   report did not, so a swapped tape was displayed -- with numbers,
   a verdict path and a place in the total -- until the next cycle
   refused it by name. The report now asks the SAME question the
   cycle asks (``coorte_livro.problema_identidade_tese``, the one
   function ``problema_linha_coorte`` itself calls), never a second
   rule that could drift: a line naming another thesis, no thesis,
   or a thesis that is not text makes that one wallet unreadable by
   name, beside a standing report, never a traceback.

2. Missed-cycle counting in the wallet alert by bisect. The base
   scanned every control instant per wallet (33 wallets x 43,800
   hourly instants = 70 ms CPU measured in the round that named
   this); the control list is already sorted and deduplicated by
   ``verificar_carteiras``, so one bisect per wallet erases the
   product term. This is an equivalent optimization only: the oracle
   below is the base implementation copied verbatim, compared
   exhaustively over the edges (empty, equal, before, after,
   duplicates in a sorted list) and over every small sorted list.

All synthetic and labelled, offline, fictitious money only. No
network, no key, no live state written (the live-tree check reads a
copy and only claims no identity problem, not general health).
"""
import itertools
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from simulador import coorte_livro, relatorio_coorte
from simulador.alerta_carteiras import verificar_carteiras

A1 = "2026-12-19T00:00:00+00:00"
A2 = "2026-12-19T01:00:00+00:00"


def _linha(tese, chave=A1, valor=10_000.0):
    return {"chave": chave, "ciclo": 1, "tese": tese,
            "versao": "sintetica-fila-nomeada", "livro": "ok",
            "eventos": [], "valor_total_usd": valor,
            "caixa_usd": valor, "exposicao_long_usd": 0.0,
            "taxas_acumuladas_usd": 0.0, "trades_total": 0, "valoracao": {},
            "carteira_depois": {"caixa_usd": valor, "posicoes": {},
                                "cooldowns": {}}}


def _coorte(tmp_path, fitas):
    pasta = tmp_path / "state" / "coorte_robo"
    pasta.mkdir(parents=True)
    (pasta / "manifesto.json").write_text(json.dumps({
        "nascimento": A1, "rotulo": "SINTETICO FILA NOMEADA",
        "teses": ["controle"], "reguas": ["buy_and_hold", "dca"],
        "capital_por_carteira_usd": 10_000.0}), encoding="utf-8")
    for nome, linhas in fitas.items():
        (pasta / nome).mkdir(parents=True, exist_ok=True)
        (pasta / nome / "ciclos.jsonl").write_text(
            "".join(json.dumps(l) + "\n" for l in linhas),
            encoding="utf-8")
    return tmp_path / "state"


def _saudavel(tmp_path, **muda):
    fitas = {nome: [_linha(nome)]
             for nome in ("controle", "buy_and_hold", "dca")}
    fitas.update(muda)
    return _coorte(tmp_path, fitas)


# --- 1. whose tape is this, in the report too -------------------------------

def test_swapped_tape_refused_by_name_report_keeps_standing(tmp_path,
                                                            capsys):
    # The whole tape of another wallet in this wallet's folder, with
    # a value that must never reach the numbers. On the base this
    # read as controle, US$ 99,999 and all.
    estado = _saudavel(tmp_path, controle=[_linha("dca", valor=99_999.0)])
    r = relatorio_coorte.relatorio(estado)
    assert r["saude"]["ilegiveis"] == ["controle"]
    assert "controle" not in r["teses"]
    assert set(r["teses"]) == {"buy_and_hold", "dca"}
    problema = " | ".join(r["saude"]["problemas"])
    assert "controle" in problema and "'dca'" in problema
    assert "not this wallet" in problema
    assert "99999" not in json.dumps(r)
    # The unreadable wallet's place in the total is the labelled
    # initial-capital placeholder, exactly like any corrupt tape.
    assert r["valor_total_usd"] == 30_000.0
    # A non-technical reader gets the named refusal, no traceback.
    relatorio_coorte.main(["--state", str(estado)])
    saida = capsys.readouterr().out
    assert "ilegíveis: controle" in saida
    assert "Traceback" not in saida


def test_missing_or_non_text_thesis_is_not_this_wallet_either(tmp_path):
    sem = _linha("controle")
    del sem["tese"]
    for i, ruim in enumerate((sem, _linha(None), _linha(["controle"]),
                              _linha(3))):
        estado = _saudavel(tmp_path / str(i), controle=[ruim])
        r = relatorio_coorte.relatorio(estado)
        assert r["saude"]["ilegiveis"] == ["controle"], ruim["chave"]
        assert "not this wallet" in " | ".join(r["saude"]["problemas"])


def test_one_foreign_line_late_in_the_tape_names_its_line(tmp_path):
    estado = _saudavel(tmp_path, controle=[
        _linha("controle"), _linha("dca", chave=A2, valor=99_999.0)])
    r = relatorio_coorte.relatorio(estado)
    assert r["saude"]["ilegiveis"] == ["controle"]
    assert "linha 2" in " | ".join(r["saude"]["problemas"])
    assert "99999" not in json.dumps(r)


def test_a_swapped_ruler_is_refused_the_same_way(tmp_path):
    estado = _saudavel(tmp_path, dca=[_linha("buy_and_hold",
                                             valor=99_999.0)])
    r = relatorio_coorte.relatorio(estado)
    assert r["saude"]["ilegiveis"] == ["dca"]
    assert "99999" not in json.dumps(r)


def test_correct_tapes_keep_their_exact_reading(tmp_path):
    r = relatorio_coorte.relatorio(_saudavel(tmp_path))
    assert r["saude"]["ilegiveis"] == [] and r["saude"]["problemas"] == []
    assert set(r["teses"]) == {"controle", "buy_and_hold", "dca"}
    assert r["valor_total_usd"] == 30_000.0
    json.dumps(r, allow_nan=False)


def test_one_identity_question_cycle_and_report_alike():
    # Not a second rule: the cycle's line question and the report
    # reader call the same function, and its wording is the wording
    # the cycle has refused with since 0.7.10, byte for byte.
    pergunta = coorte_livro.problema_identidade_tese
    assert pergunta({"tese": "dca"}, "controle") == (
        "tese is 'dca', not this wallet ('controle')")
    assert pergunta({"tese": "controle"}, "controle") is None
    assert pergunta({}, "controle") == (
        "tese is None, not this wallet ('controle')")
    linha = _linha("dca")
    assert coorte_livro.problema_linha_coorte(linha, tese="controle") \
        == pergunta(linha, "controle")
    # Unscoped, the cycle reader asks nothing -- unchanged.
    assert coorte_livro.problema_linha_coorte(linha) is None


def test_live_cohort_copy_has_no_identity_problem(tmp_path):
    origem = Path(__file__).resolve().parent.parent / "state"
    if not (origem / "coorte_robo" / "manifesto.json").exists():
        pytest.skip("no committed cohort tree in this checkout")
    copia = tmp_path / "state"
    shutil.copytree(origem, copia)
    antes = {p: p.read_bytes() for p in copia.rglob("ciclos.jsonl")}
    r = relatorio_coorte.relatorio(copia)
    assert "not this wallet" not in " | ".join(r["saude"]["problemas"])
    assert {p: p.read_bytes() for p in copia.rglob("ciclos.jsonl")} == antes


# --- 2. bisect, proven equivalent to the scan it replaces ------------------

def _oraculo(controle, instante):
    """The base implementation, verbatim: scan and count."""
    return sum(1 for c in controle if c > instante)


def _instantes(*horas):
    base = datetime(2026, 12, 19, tzinfo=timezone.utc)
    return [base + timedelta(hours=h) for h in horas]


def test_bisect_count_identical_to_the_scan_on_every_edge():
    from simulador.alerta_carteiras import _ciclos_perdidos
    # Empty, single, equal, before all, after all, between, and
    # duplicates (verificar_carteiras deduplicates, but the count
    # itself owes the oracle the same answer on a sorted list that
    # carries them: strictly greater, never >=).
    casos = [[], _instantes(0), _instantes(0, 1, 2),
             _instantes(0, 1, 1, 1, 2), _instantes(5, 5, 5)]
    sondas = _instantes(-1, 0, 1, 2, 5, 6) + [
        datetime(2026, 12, 19, 0, 30, tzinfo=timezone.utc)]
    for controle in casos:
        for instante in sondas:
            assert _ciclos_perdidos(controle, instante) \
                == _oraculo(controle, instante), (controle, instante)


def test_bisect_count_identical_exhaustively_on_small_lists():
    from simulador.alerta_carteiras import _ciclos_perdidos
    horas = range(5)
    sondas = _instantes(-1, 0, 1, 2, 3, 4, 5)
    comparacoes = 0
    for tamanho in range(6):
        # Every sorted list with duplicates over five instants.
        for combinacao in itertools.combinations_with_replacement(
                horas, tamanho):
            controle = _instantes(*combinacao)
            for instante in sondas:
                assert _ciclos_perdidos(controle, instante) \
                    == _oraculo(controle, instante)
                comparacoes += 1
    assert comparacoes > 1_000


def test_wallet_alert_unchanged_on_unsorted_duplicated_control(tmp_path):
    # The precondition the bisect needs is the caller's own, already
    # in force: verificar_carteiras sorts and deduplicates, so a
    # shuffled control with repeats judges exactly as the clean one.
    estado = tmp_path / "state"
    pasta = estado / "sleeves" / "dca"
    pasta.mkdir(parents=True)
    (estado / "registro_carteiras.json").write_text(
        '{"sleeves": [], "aposentadas": []}', encoding="utf-8")
    (pasta / "evolucao.csv").write_text(
        "quando,valor_total_usd\n2026-12-19T00:00:00+00:00,10000\n",
        encoding="utf-8")
    agora = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
    limpo = _instantes(0, 1, 2, 3, 4, 5, 6)
    baguncado = [limpo[i] for i in (6, 0, 3, 3, 1, 5, 2, 4, 6, 0)]
    assert verificar_carteiras(estado, baguncado, agora) \
        == verificar_carteiras(estado, limpo, agora)
    resultado = verificar_carteiras(estado, limpo, agora)
    assert resultado["problemas"][0]["ciclos_perdidos"] == 6
    assert resultado["problemas"][0]["status"] == "morto"
