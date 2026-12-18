"""Hidden clients of 0.7.5 (2026-12-18), three personas on a clean
clone: manual-only non-technical, rigorous technician, hurried user.

What they actually tripped on, outside every dated/frozen item (the
cohort tape validation and the dead-man's switch were left exactly
as registered in DATED_QUEUE.md):

- the four read-only module commands had no --version, while every
  `simulador.main` subcommand has one;
- a mistyped --state was a calm exit 0 ("still not born", an empty
  tournament verdict, a divergence list) instead of the named
  refusal the panel already gives;
- the tournament printed "0 ciclos, None a None", the cohort text
  report printed its health as a raw Python dict, and a real DEX
  pair with no creation time printed "Pair age: None days";
- `--days abc` leaked the internal function name _dias_positivos;
- a mistyped --historico in the manual self-assessment exited 0 in
  silence while overwriting state/autoavaliacao.md with an
  empty-history assessment;
- a history CSV with a wrong header read as a calm wallet with zero
  decisions and US$ 0.00 of fees beside hundreds of evolution
  cycles, no warning anywhere;
- --saida pointing at a directory ended in a raw traceback.

Presentation and manual-command refusals only: no decision, fee,
live P1 state or cohort sample is touched, and the live cycle's own
CSV reader and self-assessment degrade exactly as before.
Fictitious money; no model has proven anything.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from simulador import __version__, julgamento_torneio, painel
from simulador import main as main_mod
from simulador import reconciliacao_estado, relatorio_coorte
from simulador.dex import ParDEX
from simulador.relatorio_financeiro import gerar_relatorio_financeiro

MODULOS = (painel, relatorio_coorte, julgamento_torneio,
           reconciliacao_estado)


@pytest.mark.parametrize("modulo", MODULOS, ids=lambda m: m.__name__)
def test_comandos_de_leitura_tem_version(modulo, capsys):
    with pytest.raises(SystemExit) as saida:
        modulo.main(["--version"])
    assert saida.value.code == 0
    assert capsys.readouterr().out.strip() == (
        f"crypto-trading-robot-simulator {__version__}")


@pytest.mark.parametrize(
    "modulo", (relatorio_coorte, julgamento_torneio,
               reconciliacao_estado), ids=lambda m: m.__name__)
def test_state_inexistente_recusado_por_nome_nao_e_amostra_nao_nascida(
        modulo, tmp_path):
    with pytest.raises(SystemExit) as saida:
        modulo.main(["--state", str(tmp_path / "nao-existe")])
    assert "não existe" in str(saida.value)
    assert "nenhum número foi inventado" in str(saida.value)


def test_state_vazio_existente_continua_nao_nascido_sem_none(tmp_path):
    # An existing empty state dir is a sample that has not been born,
    # never a refusal -- and never "None a None" for its tape.
    texto = julgamento_torneio.formatar(
        julgamento_torneio.coletar_julgamento(tmp_path))
    assert "nenhum ciclo ainda" in texto
    assert "None" not in texto
    coorte = relatorio_coorte.texto(relatorio_coorte.relatorio(tmp_path))
    assert "Ainda não nasceu" in coorte


def test_saude_da_coorte_em_palavras_nao_dict_cru():
    linha = relatorio_coorte._linha_saude
    vazia = {c: [] for c in ("sem_ciclos", "ilegiveis", "atrasadas",
                             "replay_divergente",
                             "criterios_diferentes_do_codigo",
                             "problemas")}
    assert linha(vazia) == (
        "todas as carteiras no mesmo ciclo e replay conferindo")
    doente = dict(vazia, atrasadas=["dca"], ilegiveis=["controle"],
                  problemas=["controle: fita truncada"])
    texto = linha(doente)
    assert "atrás do último ciclo: dca" in texto
    assert "ilegíveis: controle" in texto
    assert "fita truncada" in texto
    assert "{" not in texto and "'" not in texto


def test_dex_idade_desconhecida_em_palavras(monkeypatch, capsys):
    par = ParDEX(chain="base", dex="aero", par="SOL/USDC",
                 preco_usd=57.25, liquidez_usd=215370.0,
                 volume_24h=2285785.0, market_cap=22508952.0,
                 idade_par_dias=None)
    monkeypatch.setattr(main_mod, "buscar_pares_por_busca",
                        lambda busca, limite=5: [par])
    main_mod._cmd_dex(SimpleNamespace(token=None, busca="SOL", limite=5))
    saida = capsys.readouterr().out
    assert "Pair age: unknown" in saida
    assert "None days" not in saida


def test_days_nao_numerico_sem_nome_interno():
    import argparse
    with pytest.raises(argparse.ArgumentTypeError) as erro:
        main_mod._dias_positivos("abc")
    assert "whole number of days" in str(erro.value)
    assert main_mod._dias_positivos("90") == 90


def test_autoavaliacao_manual_recusa_caminho_errado_sem_sobrescrever(
        tmp_path):
    saida = tmp_path / "autoavaliacao.md"
    saida.write_text("registro bom anterior\n", encoding="utf-8")
    evolucao = tmp_path / "evolucao.csv"
    evolucao.write_text("quando,valor_total_usd\n", encoding="utf-8")
    with pytest.raises(SystemExit) as erro:
        main_mod._cmd_autoavaliacao(SimpleNamespace(
            historico=str(tmp_path / "nao-existe.csv"),
            evolucao=str(evolucao), saida=str(saida)))
    assert "left untouched" in str(erro.value)
    assert saida.read_text(encoding="utf-8") == "registro bom anterior\n"


def test_financeiro_cabecalho_errado_recusado_por_nome(tmp_path):
    historico = tmp_path / "historico.csv"
    historico.write_text("lixo,sem,cabecalho\n1,2,3\n", encoding="utf-8")
    evolucao = tmp_path / "evolucao.csv"
    evolucao.write_text(
        "quando,caixa_usd,valor_total_usd\n"
        "2026-12-18T20:00:00+00:00,10000,10000\n", encoding="utf-8")
    with pytest.raises(ValueError, match="header lacks quando, acao"):
        gerar_relatorio_financeiro(historico, evolucao,
                                   tmp_path / "fin.html")
    assert not (tmp_path / "fin.html").exists()
    # The live cycle's reader, called without columns, is untouched.
    from simulador.relatorio_financeiro import _ler_csv
    assert _ler_csv(historico) == [
        {"lixo": "1", "sem": "2", "cabecalho": "3"}]


def test_saida_pasta_recusa_nomeada_sem_traceback(tmp_path):
    historico = tmp_path / "historico.csv"
    historico.write_text("quando,moeda,acao,taxas_usd\n", encoding="utf-8")
    evolucao = tmp_path / "evolucao.csv"
    evolucao.write_text("quando,valor_total_usd\n", encoding="utf-8")
    with pytest.raises(SystemExit) as erro:
        main_mod._cmd_relatorio_financeiro(SimpleNamespace(
            historico=str(historico), evolucao=str(evolucao),
            saida=str(tmp_path)))
    assert "not a folder" in str(erro.value)
    with pytest.raises(SystemExit) as erro:
        main_mod._cmd_relatorio(SimpleNamespace(
            coins="bitcoin", days=90, demo=True, walk_forward=False,
            saida=str(tmp_path)))
    assert "not a folder" in str(erro.value)
