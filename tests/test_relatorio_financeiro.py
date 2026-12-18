"""Tests of the financial report — with fictitious data, no internet."""
from simulador.relatorio_financeiro import resumir_financeiro


def test_resumo_com_ganho_e_taxas():
    historico = [
        {"acao": "compra", "taxas_usd": "10.0"},
        {"acao": "compra", "taxas_usd": "10.0"},
        {"acao": "parado", "taxas_usd": "0.0"},
    ]
    evolucao = [
        {"quando": "2026-12-06T00:00:00+00:00", "valor_total_usd": "10000.0", "retorno_pct": "0.0"},
        {"quando": "2026-12-06T01:00:00+00:00", "valor_total_usd": "10200.0", "retorno_pct": "2.0"},
    ]
    r = resumir_financeiro(historico, evolucao)
    assert r["ciclos"] == 2
    assert r["compras"] == 2
    assert r["taxas_totais_usd"] == 20.0
    assert r["ganho_perda_usd"] == 200.0
    assert r["retorno_pct"] == 2.0


def test_resumo_sem_dados_nao_quebra():
    r = resumir_financeiro([], [])
    assert r["ciclos"] == 0
    assert r["valor_final_usd"] == 10_000.0
    assert r["ganho_perda_usd"] == 0.0
