"""Adversarial round 2026-12-18 (front E): hidden accounting defects.

Every test here failed before its fix; the numbers in the comments
are the executed evidence, not illustrations. Paper trading only.
"""
import csv
import json
from datetime import datetime, timedelta, timezone

import pytest

from simulador.config import Config
from simulador.estado_atomico import (EstadoIlegivel,
                                       carregar_com_recuperacao,
                                       escrever_json_atomico,
                                       registrar_checkpoint,
                                       replay_journal)
from simulador.governador import avaliar_governador
from simulador.portfolio import Carteira
from simulador.reconciliacao_estado import reconciliar_modelo

C = Config()
AGORA = datetime(2027, 1, 10, tzinfo=timezone.utc)


def test_stop_taxa_deduzida_e_a_registrada_ao_centavo():
    # Gross US$ 130.00: unrounded fee 0.195, recorded 0.20 -- the
    # saved cash (129.81) disagreed with the history (129.80).
    k = Carteira(C); k.caixa_usd = 0.0
    k.posicoes = {"bitcoin": {"qtd": 1.3, "preco_medio": 120.0}}
    stop = k.verificar_stop({"bitcoin": 100.0}, ciclo=1)[0]
    assert stop["taxa_usd"] == 0.20
    assert k.caixa_usd == 129.80 == stop["valor_usd"]


def test_fechar_short_ao_centavo_e_qtd_sem_arredondar():
    k = Carteira(C)
    assert k.abrir_short("bitcoin", 99_991.0, 30)
    # 6-decimal quantity invented/destroyed ~US$ 0.03-0.05 here.
    assert abs(abs(k.posicoes["bitcoin"]["qtd"]) * 99_991.0
               - (k.caixa_usd - 10_000.0)) < 1e-9
    k2 = Carteira(C); k2.caixa_usd = 10_000.0
    k2.posicoes = {"bitcoin": {"qtd": -7.0333, "preco_medio": 100.0}}
    k2.fechar_short("bitcoin", 100.0)
    assert k2.trades[-1].taxa_usd == 0.70
    assert round(10_000.0 - k2.caixa_usd, 2) == k2.trades[-1].valor_usd


def test_preco_que_nao_e_mercado_nunca_negocia():
    k = Carteira(C); k.caixa_usd = 500.0
    k.posicoes = {"bitcoin": {"qtd": 1.0, "preco_medio": 100.0}}
    assert k.verificar_stop({"bitcoin": 0.0}) == []      # was: sold for 0
    assert k.posicoes and k.caixa_usd == 500.0
    assert not Carteira(C).comprar("bitcoin", float("nan"), 80)
    assert not Carteira(C).abrir_short("bitcoin", 0.0, 30)   # was: crash
    assert not Carteira(C).abrir_short("bitcoin", -100.0, 30)
    k.cooldowns = {"bitcoin": 10}
    assert k.cooldown_restante("bitcoin", 5) == 0         # was: 8 of 3


def test_journal_sobrevive_a_cauda_truncada_e_recusa_adulterado(tmp_path):
    j = tmp_path / "j.jsonl"
    registrar_checkpoint(j, {"caixa": 1}, "t1")
    with j.open("a") as f:
        f.write('{"seq":2,"quan')                          # crash mid-append
    registrar_checkpoint(j, {"caixa": 2}, "t2")            # was: dead forever
    estado, rel = replay_journal(j)
    assert estado == {"caixa": 2} and rel["integro"]
    linha = json.loads(j.read_text().splitlines()[0])
    linha["estado"] = {"caixa": 999_999}
    j.write_text(json.dumps(linha) + "\n"
                 + j.read_text().splitlines()[1] + "\n")
    with pytest.raises(EstadoIlegivel):
        registrar_checkpoint(j, {"caixa": 3}, "t3")


def test_estado_que_parseia_mas_nao_e_estado_cai_para_backup(tmp_path):
    p = tmp_path / "estado.json"
    escrever_json_atomico(p, {"caixa_usd": 5.0, "ciclos": 3})
    escrever_json_atomico(p, {"caixa_usd": 6.0, "ciclos": 4})
    p.write_text('{"lixo": 1}')   # caller saw no cash: NEW wallet, silently
    dados, origem = carregar_com_recuperacao(
        p, chaves_obrigatorias=("caixa_usd", "ciclos"))
    assert origem == "bak1" and dados["caixa_usd"] == 5.0


def _modelo(tmp_path, linhas, estado):
    (tmp_path / "historico.csv").write_text(
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"
        + "\n".join(linhas) + "\n")
    (tmp_path / "estado.json").write_text(json.dumps(estado))
    return reconciliar_modelo("x", tmp_path)


def test_venda_fantasma_e_short_sem_abertura_nao_passam(tmp_path):
    # Was ok=True: a negative remainder counted as "dust" and open
    # shorts were skipped without asking who opened them (the live
    # take_profit sleeve: 3 shorts, zero opening rows).
    m = _modelo(tmp_path,
                ["2027-01-01T00:00:00+00:00,bitcoin,venda,100,0,score fell,0.6,399.4"],
                {"caixa_usd": 10_399.4, "ciclos": 1, "trades": 1,
                 "posicoes": {"ethereum": {"qtd": -2, "preco_medio": 50}}})
    assert not m["ok"] and not m["caixa_reproduzivel"]
    texto = " ".join(m["divergencias"])
    assert "sem posicao reproduzida" in texto
    assert "sem nenhuma abertura" in texto


def test_caixa_e_short_reproduzidos_ao_centavo(tmp_path):
    linhas = [
        "2027-01-01T00:00:00+00:00,bitcoin,short,100,0,short opened,0.8,800.0",
        "2027-01-01T01:00:00+00:00,bitcoin,funding,100,0,x; source: okx,0.0,0.08",
        # take-profit records |profit|, not the buy-back (712.71)
        "2027-01-01T02:00:00+00:00,bitcoin,venda,89,0,take-profit: gain on the short,0.71,87.29",
        "2027-01-01T03:00:00+00:00,ethereum,compra,100,0,score,0.6,400.0",
    ]
    caixa = 10_000 + 799.2 + 0.08 - round(7.992 * 89 + 0.71, 2) - 400.0
    m = _modelo(tmp_path, linhas,
                {"caixa_usd": round(caixa, 2), "ciclos": 4, "trades": 3,
                 "posicoes": {"ethereum": {"qtd": 3.994, "preco_medio": 100}}})
    assert m["ok"] and m["caixa_reproduzivel"] and m["caixa_residuo_usd"] == 0.0


def test_correcao_de_funding_nao_cobra_short_ja_fechado():
    from simulador.funding_liquidado import calcular_correcoes
    hist = [
        {"quando": "2026-12-31T00:00:00+00:00", "moeda": "bitcoin",
         "acao": "short", "preco": "100", "motivo": "short opened",
         "valor_usd": "800", "taxas_usd": "0.8"},
        {"quando": "2027-01-01T23:00:00+00:00", "moeda": "bitcoin",
         "acao": "funding", "preco": "100",
         "motivo": "Funding not calculated", "valor_usd": "0",
         "taxas_usd": "0"},
        {"quando": "2027-01-01T23:00:00+00:00", "moeda": "bitcoin",
         "acao": "venda", "preco": "100", "motivo": "short closed: score",
         "valor_usd": "5", "taxas_usd": "0.8"},
        {"quando": "2027-01-03T00:00:00+00:00", "moeda": "bitcoin",
         "acao": "funding", "preco": "100", "motivo": "x; source: okx",
         "valor_usd": "0.1", "taxas_usd": "0"}]
    liq = [{"liquidacao_em": "2027-01-02T00:00:00+00:00",
            "moeda": "bitcoin", "fonte": "okx", "taxa_8h": "0.001"}]
    dec, _ = calcular_correcoes(hist, {}, liq, "2027-01-04T00:00:00+00:00")
    assert dec == []          # was: US$ +0.7992 for a closed short


def test_observacao_lixo_nao_cobre_o_relogio_e_arquivo_vazio_tem_cabecalho(tmp_path):
    from simulador.evidencia_funding import coletar_evidencia_funding
    from simulador.funding_liquidado import registrar_observacoes
    ciclo = "2027-01-01T00:00:00+00:00"
    (tmp_path / "evolucao.csv").write_text(f"quando,valor_total_usd\n{ciclo},10000\n")
    (tmp_path / "historico.csv").write_text("quando,moeda,acao,motivo\n")
    with (tmp_path / "funding_observacoes.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["quando", "moeda", "taxa_8h", "fonte", "status"])
        for m in ("bitcoin", "ethereum", "binancecoin", "solana"):
            w.writerow([ciclo, m, "lixo", "", "ok"])
    assert coletar_evidencia_funding(tmp_path)["ciclos_na_sequencia"] == 0
    vazio = tmp_path / "obs.csv"; vazio.write_text("")
    registrar_observacoes(vazio, ciclo, {"bitcoin": 0.0001}, {"bitcoin": "okx"})
    assert vazio.read_text().splitlines()[0].startswith("quando,moeda")


def test_sombras_idempotentes_e_risco_recupera_backup(tmp_path):
    from simulador.data import SeriePrecos
    from simulador.sombra_ciclo import (registrar_qualidade_sombra,
                                        registrar_risco_sombra)
    s = [SeriePrecos("bitcoin", [100.0 + i for i in range(40)], preco_atual=140.0)]
    registrar_qualidade_sombra(s, tmp_path / "q.csv", "2027-01-01T00:00:00+00:00")
    r = registrar_qualidade_sombra(s, tmp_path / "q.csv", "2027-01-01T00:00:00+00:00")
    assert r.get("duplicado_ignorado")
    assert len((tmp_path / "q.csv").read_text().splitlines()) == 2
    (tmp_path / "evolucao.csv").write_text(
        "quando,valor_total_usd\n2027-01-01T00:00:00+00:00,10000\n")
    (tmp_path / "risco_sombra.json").write_text('{"controle": {"ultimo')
    (tmp_path / "risco_sombra.json.bak1").write_text("{}")
    assert registrar_risco_sombra(tmp_path, "2027-01-01T00:00:00+00:00")["modelos"] >= 1


def test_governador_limiar_sem_arredondar_e_nan_pausa():
    pontos = [(AGORA - timedelta(hours=1), 10_000.0)]
    r = avaliar_governador(pontos, 8_999.6, AGORA, C)   # -10.004%
    assert r["pausar_compras"] and r["drawdown_24h_pct"] == -10.0
    r = avaliar_governador(pontos, float("nan"), AGORA, C)
    assert r["pausar_compras"] and r["alertas"] and r["drawdown_24h_pct"] is None
