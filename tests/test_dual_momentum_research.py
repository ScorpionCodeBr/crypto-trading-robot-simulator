import importlib.util
from pathlib import Path

from simulador.data import SeriePrecos, salvar_snapshot


RAIZ = Path(__file__).resolve().parents[1]
CAMINHO = RAIZ / "scripts" / "run_dual_momentum_research.py"
SPEC = importlib.util.spec_from_file_location(
    "run_dual_momentum_research", CAMINHO)
research = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(research)


def test_pesquisa_historica_rotula_amostra_como_exploratoria_e_atrasada(
        tmp_path, monkeypatch):
    monkeypatch.setattr(research, "ROOT", tmp_path)
    bitcoin = [100.0 * (1.006 ** i) for i in range(121)]
    ethereum = [50.0 * (1.004 ** i) for i in range(121)]
    solana = [
        20.0 * (1.005 ** i) * (1 + 0.002 * ((i % 5) - 2))
        for i in range(121)
    ]
    series = [
        SeriePrecos("bitcoin", bitcoin, fonte="sintetico"),
        SeriePrecos("ethereum", ethereum, fonte="sintetico"),
        SeriePrecos("solana", solana, fonte="sintetico"),
    ]
    salvar_snapshot(series, tmp_path / "snapshot.json",
                    "2026-12-31T00:00:00+00:00",
                    janela="fixture-sintetica")

    r = research.avaliar_snapshot("snapshot.json")
    assert r["rotulo"].startswith("EXPLORATORY DEVELOPMENT SAMPLE")
    assert r["sha256"]
    assert r["fechamentos_diarios"] == 121
    assert r["ativos"] == 3
    assert set(r["custos"]) == {"custos_1x", "custos_2x", "custos_5x"}
    assert all(
        bloco["tese"]["execucao_atrasada"] is True
        and bloco["buy_and_hold"]["execucao_atrasada"] is True
        and bloco["dca"]["execucao_atrasada"] is True
        for bloco in r["custos"].values())
    assert set(r["criterios_exploratorios_1x"]) == {
        "retorno_positivo", "supera_buy_and_hold", "supera_dca",
        "drawdown_abaixo_20_pct", "sharpe_acima_0_5",
        "walk_forward_teste_nao_mais_10pp_abaixo_treino",
    }
    assert "not an untouched holdout" in r["rotulo"]
