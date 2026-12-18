"""Cohort tape validation by name (DATED_QUEUE 9/16, dated 2026-12-18).

Before: boolean cash on the tape became a US$ 1 wallet and reconciled
clean, the tail reader parsed NaN, and a boolean quantity passed the
report reader. A whole corrupt line now stops that thesis by name;
only a crash-truncated final append is cut and redone. Valid tapes
load byte-identical (proven over a copy of the live state in the
round record; the shape is pinned here). Paper trading only.
"""
import json

import pytest

from simulador import coorte_livro
from simulador.relatorio_coorte import _ler_fita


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


def _fita(tmp_path, *brutas):
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text("\n".join(brutas) + "\n", encoding="utf-8")
    return caminho


def test_boolean_cash_stops_by_name_never_a_one_dollar_wallet(tmp_path):
    ruim = _linha()
    ruim["carteira_depois"]["caixa_usd"] = True
    caminho = _fita(tmp_path, json.dumps(ruim))
    with pytest.raises(coorte_livro.ErroReconciliacao, match="caixa_usd"):
        coorte_livro.ler_cauda_ciclos(caminho)
    # Complete corruption is never cut in silence like a truncated append.
    assert "true" in caminho.read_text(encoding="utf-8")


def test_nan_and_overflowing_float_refused_at_load(tmp_path):
    for bruto in ('{"chave": "2026-12-19T00:00:00+00:00", "ciclo": 1,'
                  ' "valor_total_usd": NaN}',
                  '{"chave": "2026-12-19T00:00:00+00:00", "ciclo": 1,'
                  ' "valor_total_usd": 1e999}'):
        caminho = _fita(tmp_path, bruto)
        with pytest.raises(coorte_livro.ErroReconciliacao,
                           match="non-finite"):
            coorte_livro.ler_cauda_ciclos(caminho)


def test_boolean_quantity_and_text_price_named(tmp_path):
    for pos in ({"qtd": True, "preco_medio": 10.0},
                {"qtd": 1.0, "preco_medio": "dez"}):
        ruim = _linha()
        ruim["carteira_depois"]["posicoes"] = {"bitcoin": pos}
        caminho = _fita(tmp_path, json.dumps(ruim))
        with pytest.raises(coorte_livro.ErroReconciliacao, match="bitcoin"):
            coorte_livro.ler_cauda_ciclos(caminho)
        with pytest.raises(ValueError, match="bitcoin"):
            _ler_fita(caminho, "controle")


def test_bad_key_counter_and_events_named(tmp_path):
    for muda in ({"chave": "k1"}, {"ciclo": True}, {"ciclo": 0},
                 {"eventos": {}}, {"valor_total_usd": "muito"},
                 {"carteira_depois": None}):
        caminho = _fita(tmp_path, json.dumps(_linha(**muda)))
        with pytest.raises(coorte_livro.ErroReconciliacao):
            coorte_livro.ler_cauda_ciclos(caminho)


def test_truncated_final_append_still_cut_and_redoable(tmp_path):
    caminho = _fita(tmp_path, json.dumps(_linha()), '{"chave": "2026-12')
    linhas, notas = coorte_livro.ler_cauda_ciclos(caminho)
    assert len(linhas) == 1 and notas


def test_valid_tape_loads_unchanged_and_whole_reader_names_lines(tmp_path):
    linhas_in = [_linha(), _linha(chave="2026-12-19T01:00:00+00:00",
                                  ciclo=2)]
    caminho = _fita(tmp_path, *(json.dumps(l) for l in linhas_in))
    assert coorte_livro.ler_cauda_ciclos(caminho)[0] == linhas_in
    assert coorte_livro.ler_todos_ciclos(caminho) == linhas_in
    ruim = _linha(ciclo=3)
    ruim["carteira_depois"]["caixa_usd"] = None
    caminho = _fita(tmp_path, json.dumps(linhas_in[0]), json.dumps(ruim))
    with pytest.raises(coorte_livro.ErroReconciliacao, match="line 2"):
        coorte_livro.ler_todos_ciclos(caminho)
