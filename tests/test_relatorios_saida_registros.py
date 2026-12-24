"""Reports never write over a record of the sample (2026-12-24).

Proven on a copy of the live state before this fix: both
``autoavaliacao --saida state/sleeves/buy_and_hold/estado.json`` and
``relatorio-financeiro --saida`` on the same path replaced a sleeve
wallet's state with report text at exit 0.  The exact-path guard only
fenced the files each report reads itself; a sleeve state, the
wallet registry and the cohort tapes are records of the sample even
when a given report did not read them (the health panel fenced the
whole area in 0.7.17).  Fictitious data only, no internet.
"""
from pathlib import Path

import pytest

from simulador.autoavaliacao import gerar_autoavaliacao
from simulador.relatorio_financeiro import gerar_relatorio_financeiro

_HIST = (
    "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"
    "2026-12-06T00:00:00Z,cardano,compra,1.0,80.0,ok,14.8,1600.0\n"
)
_EVOL = (
    "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
    "trades_total,taxas_acumuladas_usd\n"
    "2026-12-06T00:00:00Z,8400.0,9985.2,-0.15,cardano,1,14.8\n"
)


def _estado(tmp_path: Path) -> Path:
    state = tmp_path / "state"
    (state / "sleeves" / "buy_and_hold").mkdir(parents=True)
    (state / "coorte_robo" / "controle").mkdir(parents=True)
    (state / "historico.csv").write_text(_HIST, encoding="utf-8")
    (state / "evolucao.csv").write_text(_EVOL, encoding="utf-8")
    (state / "estado.json").write_text('{"caixa_usd": 8400.0}',
                                       encoding="utf-8")
    (state / "registro_carteiras.json").write_text("[]",
                                                   encoding="utf-8")
    (state / "sleeves" / "buy_and_hold" / "estado.json").write_text(
        '{"caixa_usd": 2000.0}', encoding="utf-8")
    (state / "coorte_robo" / "controle" / "fita.csv").write_text(
        "quando,valor\n", encoding="utf-8")
    return state


_ALVOS = (
    "sleeves/buy_and_hold/estado.json",
    "sleeves/buy_and_hold/novo.md",
    "coorte_robo/controle/fita.csv",
    "coorte_robo/novo.html",
    "registro_carteiras.json",
)


@pytest.mark.parametrize("alvo", _ALVOS)
def test_autoavaliacao_recusa_saida_sobre_registro_da_amostra(
        tmp_path: Path, alvo: str):
    state = _estado(tmp_path)
    destino = state / alvo
    antes = destino.read_bytes() if destino.exists() else None
    with pytest.raises(ValueError, match="never a record of the sample"):
        gerar_autoavaliacao(state / "historico.csv",
                            state / "evolucao.csv", destino)
    depois = destino.read_bytes() if destino.exists() else None
    assert depois == antes


@pytest.mark.parametrize("alvo", _ALVOS)
def test_financeiro_recusa_saida_sobre_registro_da_amostra(
        tmp_path: Path, alvo: str):
    state = _estado(tmp_path)
    destino = state / alvo
    antes = destino.read_bytes() if destino.exists() else None
    with pytest.raises(ValueError, match="never a record of the sample"):
        gerar_relatorio_financeiro(state / "historico.csv",
                                   state / "evolucao.csv", destino)
    depois = destino.read_bytes() if destino.exists() else None
    assert depois == antes


def test_autoavaliacao_no_proprio_diretorio_de_estado_segue_valendo(
        tmp_path: Path):
    # The live cycle writes state/autoavaliacao.md on every cycle:
    # a report directly under the state dir is not a record.
    state = _estado(tmp_path)
    saida = gerar_autoavaliacao(state / "historico.csv",
                                state / "evolucao.csv",
                                state / "autoavaliacao.md")
    assert saida.exists()
    assert (state / "sleeves" / "buy_and_hold" / "estado.json"
            ).read_text(encoding="utf-8") == '{"caixa_usd": 2000.0}'


def test_financeiro_fora_dos_registros_segue_valendo(tmp_path: Path):
    state = _estado(tmp_path)
    saida = gerar_relatorio_financeiro(
        state / "historico.csv", state / "evolucao.csv",
        tmp_path / "results" / "relatorio.html")
    assert saida.exists()
    assert (state / "registro_carteiras.json").read_text(
        encoding="utf-8") == "[]"
