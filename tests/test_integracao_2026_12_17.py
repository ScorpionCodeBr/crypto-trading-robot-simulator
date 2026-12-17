"""Integration glue of 2026-12-17: state reconciliation, beta/stress.

The five parallel fronts each proved their own slice; these tests
cover what only existed once they were merged and the ruler criteria
were read against the merged code (S17 history-vs-state, S18 beta and
correlated stress). Synthetic records only.
"""
import csv
import json
from pathlib import Path

from simulador.data import SeriePrecos
from simulador.reconciliacao_estado import reconciliar_estado
from simulador.risco_sombra import beta_e_estresse

CAMPOS_H = ["quando", "moeda", "acao", "preco", "score", "motivo",
            "taxas_usd", "valor_usd", "fonte_preco"]


def _modelo(state: Path, historico, posicoes, trades, taxas_evolucao):
    state.mkdir(parents=True, exist_ok=True)
    with (state / "historico.csv").open("w", newline="",
                                        encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_H)
        w.writeheader()
        for linha in historico:
            w.writerow({c: linha.get(c, "") for c in CAMPOS_H})
    (state / "evolucao.csv").write_text(
        "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
        "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n"
        f"2027-01-02T00:00:00+00:00,9600,10000,0,,{trades},"
        f"{taxas_evolucao},0\n", encoding="utf-8")
    (state / "estado.json").write_text(json.dumps(
        {"caixa_usd": 9_600.0, "posicoes": posicoes, "ciclos": 2,
         "trades": trades}), encoding="utf-8")


def _compra():
    return {"quando": "2027-01-01T00:00:00+00:00", "moeda": "bitcoin",
            "acao": "compra", "preco": 100.0, "score": 0.0,
            "motivo": "teste", "taxas_usd": 0.6, "valor_usd": 400.0}


def test_estado_que_bate_com_o_historico_passa(tmp_path):
    _modelo(tmp_path, [_compra()],
            {"bitcoin": {"qtd": 3.994, "preco_medio": 100.0}}, 1, 0.6)
    resultado = reconciliar_estado(tmp_path)
    assert resultado["ok"]
    assert len(resultado["modelos"]["controle"]["sha256_estado"]) == 64


def test_divergencias_sao_nomeadas_com_os_dois_numeros(tmp_path):
    _modelo(tmp_path, [_compra()],
            {"bitcoin": {"qtd": 9.0, "preco_medio": 100.0}}, 7, 99.0)
    modelo = reconciliar_estado(tmp_path)["modelos"]["controle"]
    assert not modelo["ok"]
    texto = " ".join(modelo["divergencias"])
    assert "quantidade diverge" in texto and "trades divergem" in texto
    assert "taxas divergem" in texto


def test_legado_rotulado_e_short_nunca_aprovado_em_silencio(tmp_path):
    _modelo(tmp_path, [], {"bitcoin": {"qtd": 1.0, "preco_medio": 100.0}},
            0, 0.0)
    sleeve = tmp_path / "sleeves" / "com_short"
    _modelo(sleeve, [_compra()],
            {"bitcoin": {"qtd": 3.994, "preco_medio": 100.0},
             "ethereum": {"qtd": -2.0, "preco_medio": 50.0}}, 1, 0.6)
    modelos = reconciliar_estado(tmp_path)["modelos"]
    assert any("legado" in r for r in modelos["controle"]["rotulos"])
    assert modelos["com_short"]["shorts_nao_reproduzidos"] == ["ethereum"]


def test_beta_dois_e_estresse_com_stops_atravessados():
    btc = [100, 110, 99, 108.9, 98.01, 107.811, 97.0299]
    alt = [100, 120, 96, 115.2, 92.16, 110.592, 88.4736]  # 2x moves
    r = beta_e_estresse(
        [SeriePrecos("bitcoin", btc), SeriePrecos("alt", alt)],
        {"alt": 4_000.0, "nova": 1_000.0}, caixa_usd=5_000.0)
    assert r["betas"] == {"bitcoin": 1.0, "alt": 2.0}
    # -30% reference: alt -60% (1,600 left), unknown coin shocked at
    # beta 1 and named (700), cash 5,000 -> 7,300. Stops save nothing.
    assert r["cenarios"]["choque_-30pct"]["valor_usd"] == 7_300.0
    assert r["sem_beta_chocadas_a_1"] == ["nova"]
    assert r["evidencia_p1"] is False


def test_beta_sem_historico_e_none_nunca_um_inventado():
    r = beta_e_estresse([SeriePrecos("bitcoin", [100.0] * 10),
                         SeriePrecos("alt", [100.0, 101.0])],
                        {"alt": 1_000.0}, caixa_usd=9_000.0)
    assert r["betas"]["alt"] is None


def test_sombra_registra_sem_bloquear_nada(tmp_path):
    from simulador.sombra_ciclo import (registrar_qualidade_sombra,
                                        registrar_risco_sombra)
    limpa = SeriePrecos("bitcoin", [100.0 + i for i in range(40)],
                        preco_atual=140.0)
    ruim = SeriePrecos("alt", [100.0] * 39 + [float("nan")],
                       preco_atual=100.0)
    r = registrar_qualidade_sombra([limpa, ruim], tmp_path / "q.csv",
                                   "2027-01-01T00:00:00+00:00")
    assert r["modo"] == "sombra" and r["recusadas_ou_quarentena"] >= 1
    texto = (tmp_path / "q.csv").read_text()
    assert "alt" in texto and "bloqueia nada" in texto
    assert ",True," not in texto  # shadow blocked nothing

    _modelo(tmp_path, [], {}, 0, 0.0)
    (tmp_path / "evolucao.csv").write_text(
        "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
        "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n"
        "2027-01-01T00:00:00+00:00,10000,10000,0,,0,0,0\n"
        "2027-01-01T12:00:00+00:00,8000,8000,-20,,0,0,0\n",
        encoding="utf-8")
    antes = (tmp_path / "estado.json").read_bytes()
    r = registrar_risco_sombra(tmp_path, "2027-01-01T12:00:00+00:00")
    assert any(e["tipo"] == "sombra_kill_switch" for e in r["eventos_novos"])
    assert (tmp_path / "estado.json").read_bytes() == antes  # wallet intact
    # Same cycle again: skipped, no duplicate event.
    assert registrar_risco_sombra(
        tmp_path, "2027-01-01T12:00:00+00:00")["eventos_novos"] == []
