"""Financial report reconciliation (2026-12-18).

The defect, reproduced from the live control wallet that day: the
report printed "Cycles recorded: 330 | Decisions: 5101" over parts
(buys 3, sells 3, shorts 5, idle 3,794) summing to 3,805 -- the
other 1,296 history rows are funding and funding-correction ledger
entries -- while the history held 331 decision cycles and the wallet
counter said 331, and US$ 10,849.92 of gross cash in a US$ 10,000
wallet was shown with nothing saying part of it is short sale
proceeds owed back.  The self-assessment had fixed exactly this;
the financial report now reuses its logic.  Synthetic rows only, no
network, fictitious money.
"""
import json

import pytest

from simulador.relatorio_financeiro import (
    gerar_relatorio_financeiro, resumir_financeiro)

T1 = "2026-12-06T05:55:52+00:00"
T2 = "2026-12-06T10:47:18+00:00"
T3 = "2026-12-06T11:18:04+00:00"


def _historia():
    # T1 ran before any evolution row existed; funding and its
    # correction share T2/T3 and must not invent cycles or decisions.
    return [
        {"quando": T1, "moeda": "bitcoin", "acao": "parado",
         "preco": "100.0", "taxas_usd": "0.0"},
        {"quando": T2, "moeda": "bitcoin", "acao": "short",
         "preco": "100.0", "taxas_usd": "0.8"},
        {"quando": T2, "moeda": "ethereum", "acao": "compra",
         "preco": "10.0", "taxas_usd": "0.6"},
        {"quando": T2, "moeda": "bitcoin", "acao": "funding",
         "preco": "100.0", "taxas_usd": "0.0"},
        {"quando": T3, "moeda": "bitcoin", "acao": "parado",
         "preco": "110.0", "taxas_usd": "0.0"},
        {"quando": T3, "moeda": "bitcoin", "acao": "funding_correcao",
         "preco": "90.0", "taxas_usd": "0.0"},
    ]


def _evolucao():
    return [
        {"quando": T2, "caixa_usd": "10798.6", "valor_total_usd": "9998.6",
         "retorno_pct": "-0.01", "posicoes": "bitcoin;ethereum",
         "taxas_acumuladas_usd": "1.4"},
        {"quando": T3, "caixa_usd": "10798.6", "valor_total_usd": "9918.6",
         "retorno_pct": "-0.81", "posicoes": "bitcoin;ethereum",
         "taxas_acumuladas_usd": "1.4"},
    ]


def _estado():
    # Short 8 bitcoin sold at 100: US$ 800 of the gross cash is sale
    # proceeds; at the last cycle price (110, not the correction's
    # 90) buying it back is owed US$ 880.
    return {"ciclos": 3, "caixa_usd": 10798.6,
            "posicoes": {"bitcoin": {"qtd": -8.0, "preco_medio": 100.0},
                         "ethereum": {"qtd": 40.0, "preco_medio": 10.0}}}


def test_decisoes_nao_sao_linhas_do_livro_e_as_partes_somam():
    r = resumir_financeiro(_historia(), _evolucao(), estado=_estado())
    assert r["decisoes"] == 4  # was len(history) == 6
    assert (r["compras"] + r["vendas"] + r["shorts"] + r["parado"]
            == r["decisoes"])
    assert r["linhas_livro"] == 2
    assert r["livro_detalhe"] == {"funding": 1, "funding_correcao": 1}
    assert "decisions + ledger = 6 history rows" in r["linha_livro"]


def test_ciclos_reconciliados_com_instante_nomeado():
    r = resumir_financeiro(_historia(), _evolucao(), estado=_estado())
    assert r["ciclos"] == 3  # was len(evolution) == 2
    assert r["ciclos_historico"] == 3 and r["linhas_evolucao"] == 2
    assert T1 in r["linha_ciclos"]
    assert "no evolution row" in r["linha_ciclos"]


def test_contador_acima_das_linhas_e_nomeado_nunca_ajustado():
    estado = dict(_estado(), ciclos=8)
    r = resumir_financeiro(_historia(), _evolucao(), estado=estado)
    assert r["ciclos"] == 3
    assert "counter says 8" in r["linha_ciclos"]
    assert "5 cycle(s) with no rows in either file" in r["linha_ciclos"]


def test_caixa_livre_separado_do_devido_de_short():
    r = resumir_financeiro(_historia(), _evolucao(), estado=_estado())
    assert r["caixa_bruto_usd"] == 10798.6
    assert r["caixa_livre_usd"] == pytest.approx(10798.6 - 880.0)
    assert "owed to buy back 1 open short" in r["linha_caixa"]
    assert "US$ 880.00" in r["linha_caixa"]  # cycle price, not correction


def test_sem_estado_caixa_nao_verificado_e_short_aberto_marca():
    r = resumir_financeiro(_historia(), _evolucao())
    assert r["caixa_livre_usd"] is None
    assert "cannot be separated" in r["linha_caixa"]
    # Legacy open short with no opening/funding row still marks P&L.
    limpa = [d for d in _historia() if d["acao"] in ("parado", "compra")]
    r2 = resumir_financeiro(limpa, _evolucao(), estado=_estado())
    assert r2["pnl_short_provisorio"] is True


def test_taxas_divergentes_sao_nomeadas_dos_dois_lados():
    evolucao = _evolucao()
    evolucao[-1]["taxas_acumuladas_usd"] = "9.99"
    r = resumir_financeiro(_historia(), evolucao, estado=_estado())
    assert r["taxas_totais_usd"] == 1.4
    assert "do not reconcile" in r["linha_taxas"]
    assert "US$ 1.40" in r["linha_taxas"] and "US$ 9.99" in r["linha_taxas"]


@pytest.mark.parametrize("campo,valor", [
    ("valor_total_usd", "inf"), ("valor_total_usd", "nan"),
    ("caixa_usd", "-inf"), ("retorno_pct", "muito"),
    ("taxas_acumuladas_usd", "-1.0"),
])
def test_evolucao_absurda_recusada_por_nome(campo, valor):
    evolucao = _evolucao()
    evolucao[-1][campo] = valor
    with pytest.raises(ValueError) as e:
        resumir_financeiro(_historia(), evolucao, estado=_estado())
    texto = str(e.value)
    assert "refuses" in texto and "inf" not in texto.replace(
        "finite", "").replace("infinity", "")


@pytest.mark.parametrize("valor", ["inf", "nan", "gratis", "-0.5"])
def test_taxa_absurda_recusada_por_nome(valor):
    historia = _historia()
    historia[1]["taxas_usd"] = valor
    with pytest.raises(ValueError, match="refuses the history"):
        resumir_financeiro(historia, _evolucao(), estado=_estado())


def test_ultima_linha_sem_valor_nao_inventa_valor_final():
    evolucao = _evolucao()
    evolucao[-1]["valor_total_usd"] = ""
    with pytest.raises(ValueError, match="will not be invented"):
        resumir_financeiro(_historia(), evolucao)


def test_html_reconciliado_sem_jargao_cru(tmp_path):
    (tmp_path / "historico.csv").write_text(
        "quando,moeda,acao,preco,taxas_usd\n" + "".join(
            f"{d['quando']},{d['moeda']},{d['acao']},{d['preco']},"
            f"{d['taxas_usd']}\n" for d in _historia()), encoding="utf-8")
    (tmp_path / "evolucao.csv").write_text(
        "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
        "taxas_acumuladas_usd\n" + "".join(
            f"{e['quando']},{e['caixa_usd']},{e['valor_total_usd']},"
            f"{e['retorno_pct']},{e['posicoes']},"
            f"{e['taxas_acumuladas_usd']}\n" for e in _evolucao()),
        encoding="utf-8")
    (tmp_path / "estado.json").write_text(
        json.dumps(_estado()), encoding="utf-8")
    texto = gerar_relatorio_financeiro(
        tmp_path / "historico.csv", tmp_path / "evolucao.csv",
        tmp_path / "fin.html").read_text(encoding="utf-8")
    assert "Decisions: 4" in texto and "Ledger rows, not decisions: 2" in texto
    assert T1 in texto and "Cash (gross)" in texto
    assert "free cash US$ 9,918.60" in texto
    for jargao in ("=False", "=True", "None", "US$ nan", ">nan<", ">inf<", "US$ inf", "-0.00%"):
        assert jargao not in texto


def test_arquivos_ausentes_e_estado_corrompido_nomeados_sem_levantar(tmp_path):
    texto = gerar_relatorio_financeiro(
        tmp_path / "historico.csv", tmp_path / "evolucao.csv",
        tmp_path / "fin.html").read_text(encoding="utf-8")
    assert "No history file was found" in texto
    assert "No evolution file was found" in texto
    assert "does not exist" in texto
    (tmp_path / "estado.json").write_text("{isto nao e json", encoding="utf-8")
    texto = gerar_relatorio_financeiro(
        tmp_path / "historico.csv", tmp_path / "evolucao.csv",
        tmp_path / "fin2.html").read_text(encoding="utf-8")
    assert "could not be read (corrupt?)" in texto


def test_csv_corrompido_recusado_por_nome(tmp_path):
    (tmp_path / "historico.csv").write_bytes(b"quando,acao\n\xff\xfe\x00x\n")
    with pytest.raises(ValueError, match="looks corrupt"):
        gerar_relatorio_financeiro(
            tmp_path / "historico.csv", tmp_path / "evolucao.csv",
            tmp_path / "fin.html")


def test_retorno_que_estoura_e_capital_absurdo_recusados():
    with pytest.raises(ValueError, match="not a finite number"):
        resumir_financeiro([], _evolucao(), capital_inicial=1e-308)
    for capital in (0, -1.0, float("inf"), float("nan"), True):
        with pytest.raises(ValueError, match="initial capital"):
            resumir_financeiro([], [], capital_inicial=capital)
