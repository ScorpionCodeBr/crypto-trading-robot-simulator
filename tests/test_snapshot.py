"""Gate P0.1: recorded snapshots make headline numbers re-runnable."""
import json

import pytest

from simulador.backtest import rodar_comparacao
from simulador.data import SeriePrecos, carregar_snapshot, salvar_snapshot


def _series():
    return [
        SeriePrecos("bitcoin", [100.0 + i for i in range(40)],
                    fonte="binance"),
        SeriePrecos("ethereum", [50.0 + i * 0.5 for i in range(40)],
                    fonte="binance"),
    ]


def test_snapshot_roundtrip_preserva_precos_e_fonte(tmp_path):
    caminho = tmp_path / "snap.json"
    salvar_snapshot(_series(), caminho, "2026-12-15T18:00:00+00:00")
    carregadas = carregar_snapshot(caminho)
    assert [(s.moeda, s.fonte, s.precos) for s in carregadas] == [
        (s.moeda, s.fonte, s.precos) for s in _series()]
    # Closed closes only: no live price sneaks into a recorded series.
    assert all(s.preco_atual is None for s in carregadas)


def test_snapshot_reproduz_o_mesmo_backtest(tmp_path):
    caminho = tmp_path / "snap.json"
    salvar_snapshot(_series(), caminho, "2026-12-15T18:00:00+00:00")
    antes = rodar_comparacao(_series())
    depois = rodar_comparacao(carregar_snapshot(caminho))
    for nome in ("tese", "buy_and_hold", "dca"):
        assert depois[nome]["retorno_pct"] == antes[nome]["retorno_pct"]
        assert depois[nome]["valor_final"] == antes[nome]["valor_final"]


def test_snapshot_recusa_medicao_malformada(tmp_path):
    with pytest.raises(ValueError):
        salvar_snapshot([], tmp_path / "x.json", "2026-12-15")
    with pytest.raises(ValueError):  # different lengths
        salvar_snapshot(
            [SeriePrecos("a", [1.0, 2.0], fonte="binance"),
             SeriePrecos("b", [1.0], fonte="binance")],
            tmp_path / "x.json", "2026-12-15")
    with pytest.raises(ValueError):  # non-positive price
        salvar_snapshot([SeriePrecos("a", [1.0, 0.0], fonte="binance")],
                        tmp_path / "x.json", "2026-12-15")

    caminho = tmp_path / "ruim.json"
    caminho.write_text(json.dumps({"series": [
        {"moeda": "a", "fonte": "binance", "precos": [1.0, -2.0]}]}))
    with pytest.raises(ValueError):
        carregar_snapshot(caminho)
    caminho.write_text(json.dumps({"series": [
        {"moeda": "a", "precos": [1.0, 2.0]}]}))  # no source recorded
    with pytest.raises(ValueError):
        carregar_snapshot(caminho)
    caminho.write_text(json.dumps({"series": [
        {"moeda": "a", "fonte": "binance", "precos": [1.0, 2.0]},
        {"moeda": "a", "fonte": "binance", "precos": [3.0, 4.0]}]}))
    with pytest.raises(ValueError):  # duplicate coin
        carregar_snapshot(caminho)
