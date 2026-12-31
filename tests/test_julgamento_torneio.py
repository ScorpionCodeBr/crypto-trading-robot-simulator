"""Tournament judgement collector: same-window rulers, no early winner.

Synthetic committed records only -- a ruler history is the price tape,
a sleeve history/evolution/state is the evidence. The point under test
is the discipline: rulers re-run from each birth through the live
engine, net of fees and closing costs, and no verdict before the
pre-registered floor.
"""
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from simulador.julgamento_torneio import (coletar_julgamento,
                                          contar_fechados_e_eventos,
                                          fita_de_precos, recomputar_regua)

T0 = datetime(2027, 1, 1, tzinfo=timezone.utc)
CAMPOS_H = ["quando", "moeda", "acao", "preco", "score", "motivo",
            "taxas_usd", "valor_usd", "fonte_preco"]
CAMPOS_E = ["quando", "caixa_usd", "valor_total_usd", "retorno_pct",
            "posicoes", "trades_total", "taxas_acumuladas_usd",
            "funding_acumulado_usd"]


def _csv(caminho: Path, campos, linhas):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for linha in linhas:
            w.writerow({c: linha.get(c, "") for c in campos})


def _fita(state: Path, ciclos, regua="buy_and_hold"):
    """ciclos: [(datetime, {coin: price})] as a ruler would record it."""
    linhas = [{"quando": t.isoformat(), "moeda": m, "acao": "parado",
               "preco": p, "score": 0.0, "motivo": "holding",
               "taxas_usd": 0.0, "valor_usd": 0.0, "fonte_preco": "teste"}
              for t, precos in ciclos for m, p in precos.items()]
    _csv(state / "sleeves" / regua / "historico.csv", CAMPOS_H, linhas)


def _manga(state: Path, nome, nascimento=T0, historico=(), evolucao=(),
           posicoes=None, caixa=10_000.0):
    pasta = state / "sleeves" / nome
    nascimento_row = {"quando": nascimento.isoformat(), "moeda": "",
                      "acao": "parado", "preco": 0.0, "score": 0.0,
                      "motivo": f"sleeve born: {nome}-v1, fictional US$ 10,000",
                      "taxas_usd": 0.0, "valor_usd": 0.0}
    _csv(pasta / "historico.csv", CAMPOS_H, [nascimento_row, *historico])
    _csv(pasta / "evolucao.csv", CAMPOS_E,
         [{"quando": t.isoformat(), "caixa_usd": caixa,
           "valor_total_usd": v, "retorno_pct": 0.0, "posicoes": "",
           "trades_total": 0, "taxas_acumuladas_usd": 0.0,
           "funding_acumulado_usd": 0.0} for t, v in evolucao])
    (pasta / "estado.json").write_text(json.dumps(
        {"caixa_usd": caixa, "posicoes": posicoes or {}, "ciclos": 1,
         "trades": 0}), encoding="utf-8")


def _trade(t, moeda, acao, preco=100.0, valor=400.0, taxas=0.6):
    return {"quando": t.isoformat(), "moeda": moeda, "acao": acao,
            "preco": preco, "score": 0.0, "motivo": "teste",
            "taxas_usd": taxas, "valor_usd": valor}


def test_fita_conflitante_falha_alto(tmp_path):
    _fita(tmp_path, [(T0, {"bitcoin": 100.0})])
    _fita(tmp_path, [(T0, {"bitcoin": 101.0})], regua="dca")
    with pytest.raises(ValueError, match="conflict"):
        fita_de_precos(tmp_path)


def test_regua_recomputada_pelo_motor_liquida_de_taxas_e_fechamento(tmp_path):
    fim = T0 + timedelta(days=10)
    _fita(tmp_path, [(T0, {"bitcoin": 100.0}), (fim, {"bitcoin": 110.0})])
    regua = recomputar_regua("buy_and_hold", fita_de_precos(tmp_path), T0, fim)
    # US$ 400 slice, US$ 0.60 fee inside -> 3.994 coins; at 110 that is
    # 439.34, closing fee 0.66, cash 9,600.
    assert regua["taxas_pagas_usd"] == 0.6
    assert regua["taxa_fechamento_usd"] == 0.66
    assert regua["valor_liquido_usd"] == pytest.approx(10_038.68, abs=0.01)
    assert regua["ciclos_na_janela"] == 2


def test_dca_compra_no_ciclo_1_e_169_da_janela(tmp_path):
    ciclos = [(T0 + timedelta(hours=i), {"bitcoin": 100.0})
              for i in range(200)]
    _fita(tmp_path, ciclos)
    regua = recomputar_regua("dca", fita_de_precos(tmp_path),
                             T0, T0 + timedelta(hours=199))
    # Two weekly buys of 0.4% (US$ 40), fee US$ 0.06 each.
    assert regua["taxas_pagas_usd"] == 0.12
    assert regua["posicoes"] == 1


def test_janela_comeca_no_nascimento_nao_no_inicio_da_fita(tmp_path):
    # The ruler that bought at T0 for 50 is a different ruler from the
    # one born with the thesis at T0+30d for 100: the collector must
    # never hand the thesis the earlier calendar.
    nascimento = T0 + timedelta(days=30)
    fim = nascimento + timedelta(days=5)
    _fita(tmp_path, [(T0, {"bitcoin": 50.0}),
                     (nascimento, {"bitcoin": 100.0}),
                     (fim, {"bitcoin": 100.0})])
    _manga(tmp_path, "rompimento_donchian", nascimento=nascimento,
           evolucao=[(nascimento, 10_000.0), (fim, 10_000.0)])
    tese = coletar_julgamento(tmp_path)["teses"]["rompimento_donchian"]
    bh = tese["reguas_mesma_janela"]["buy_and_hold"]
    assert bh["primeiro_ciclo"] == nascimento.isoformat()
    assert bh["valor_liquido_usd"] < 10_000.0  # flat price, fees only


def test_sem_veredito_antes_do_piso_mesmo_ganhando(tmp_path):
    fim = T0 + timedelta(days=5)
    _fita(tmp_path, [(T0, {"bitcoin": 100.0}), (fim, {"bitcoin": 50.0})])
    _manga(tmp_path, "rompimento_donchian",
           evolucao=[(T0, 10_000.0), (fim, 10_500.0)])
    tese = coletar_julgamento(tmp_path)["teses"]["rompimento_donchian"]
    assert tese["piso_atingido"] is False
    assert tese["veredito"] == "sem_veredito"
    assert tese["pernas"]["bate_buy_and_hold"] is True  # diagnostic only


def _manga_apos_o_piso(tmp_path, valor_final, valor_meio=10_000.0):
    fim = T0 + timedelta(days=31)
    _fita(tmp_path, [(T0, {"bitcoin": 100.0}), (fim, {"bitcoin": 90.0})])
    historico = []
    for i in range(15):  # Donchian floor: 15 closed positions
        t = T0 + timedelta(days=1, hours=2 * i)
        historico.append(_trade(t, f"moeda{i}", "compra"))
        historico.append(_trade(t + timedelta(hours=1), f"moeda{i}",
                                "venda", valor=399.4))
    _manga(tmp_path, "rompimento_donchian", historico=historico,
           evolucao=[(T0, 10_000.0), (T0 + timedelta(days=15), valor_meio),
                     (fim, valor_final)])
    return coletar_julgamento(tmp_path)["teses"]["rompimento_donchian"]


def test_elegivel_apos_o_piso_e_nunca_vencedora(tmp_path):
    tese = _manga_apos_o_piso(tmp_path, 10_200.0)
    assert tese["piso_atingido"] is True and tese["fechados"] == 15
    assert tese["veredito"] == "elegivel_para_consideracao"
    assert "venced" not in tese["veredito"]


def test_drawdown_acima_do_teto_reprova_apos_o_piso(tmp_path):
    tese = _manga_apos_o_piso(tmp_path, 10_200.0, valor_meio=7_500.0)
    assert tese["drawdown_max_pct"] == 25.0  # cap is 20%
    assert tese["veredito"] == "nao_elegivel_apos_o_piso"


def test_perder_para_uma_regua_reprova_apos_o_piso(tmp_path):
    tese = _manga_apos_o_piso(tmp_path, 9_000.0)
    assert tese["veredito"] == "nao_elegivel_apos_o_piso"


def test_trim_nao_e_trade_fechado_e_flip_e_uma_corrida():
    historico = [
        _trade(T0, "bitcoin", "compra", valor=1_000.0, taxas=1.5),
        # Trim: sells about a quarter, a real position remains.
        _trade(T0 + timedelta(hours=1), "bitcoin", "venda",
               valor=249.62, taxas=0.38),
    ]
    assert contar_fechados_e_eventos(historico, "paridade_risco")["fechados"] == 0
    caixa = [_trade(T0 + timedelta(hours=i), "bitcoin", acao)
             for i, acao in enumerate(
                 ["compra", "compra", "compra", "venda", "venda", "compra"])]
    # Basket bought over 3 cycles is one flip, sold over 2 is another.
    assert contar_fechados_e_eventos(caixa, "caixa_inteligente")["eventos"] == 3


def test_nao_nascida_e_nascimento_fora_da_fita(tmp_path):
    fim = T0 + timedelta(days=5)
    _fita(tmp_path, [(T0 + timedelta(hours=1), {"bitcoin": 100.0}),
                     (fim, {"bitcoin": 100.0})])
    _manga(tmp_path, "rsi_reversao",  # born at T0, tape starts later
           evolucao=[(T0, 10_000.0), (fim, 10_000.0)])
    resultado = coletar_julgamento(tmp_path)
    assert resultado["teses"]["cruzamento_medias"]["veredito"] == "nao_nascida"
    tese = resultado["teses"]["rsi_reversao"]
    assert tese["veredito"] == "indisponivel" and tese["bloqueios"]
    assert resultado["teses_julgadas"] == 10
    assert resultado["teses"]["dual_momentum_risco"]["veredito"] == "nao_nascida"
    assert "acaso" in resultado["aviso_comparacoes_multiplas"]


def test_fechamento_da_tese_descontado_e_sem_preco_e_none(tmp_path):
    fim = T0 + timedelta(days=5)
    _fita(tmp_path, [(T0, {"bitcoin": 100.0}), (fim, {"bitcoin": 100.0})])
    _manga(tmp_path, "tendencia_trailing",
           evolucao=[(T0, 10_000.0), (fim, 10_000.0)],
           posicoes={"bitcoin": {"qtd": 4.0, "preco_medio": 100.0}},
           caixa=9_600.0)
    _manga(tmp_path, "dca_queda",
           evolucao=[(T0, 10_000.0), (fim, 10_000.0)],
           posicoes={"moeda_sem_fita": {"qtd": 1.0, "preco_medio": 10.0}})
    teses = coletar_julgamento(tmp_path)["teses"]
    assert teses["tendencia_trailing"]["taxa_fechamento_usd"] == 0.6
    assert teses["tendencia_trailing"]["valor_liquido_usd"] == 9_999.4
    assert teses["dca_queda"]["valor_liquido_usd"] is None
    assert teses["dca_queda"]["veredito"] == "indisponivel"
