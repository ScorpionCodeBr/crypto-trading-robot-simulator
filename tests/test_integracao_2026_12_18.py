"""Integration wirings of the 2026-12-18 round (fictitious money only).

Shadow guard judged per model (R03), state must carry its keys, and
the panel labels a position whose opening the history never recorded.
"""
import json

import pytest

from simulador.agente import carregar_estado
from simulador.estado_atomico import EstadoIlegivel
from simulador.intencao import IntencaoOrdem, validade_de
from simulador.intencoes_sombra import veredito_guarda
from simulador.painel import resumir_modelo

AGORA = "2026-12-18T12:00:00+00:00"


def _compra(modelo, valor):
    return IntencaoOrdem(
        id_cliente=f"c1-{modelo}-litecoin", moeda="litecoin",
        lado="comprar", valor_usd=valor, preco_referencia=100.0,
        tipo="long", motivo="teste", modelo=modelo,
        reduzir_apenas=False, emitida_em=AGORA,
        valida_ate=validade_de(AGORA))


def test_fita_sombra_usa_o_teto_do_modelo_nao_o_global():
    # The tape's real case: US$ 800 is the regime candidate's
    # registered 8% slice (legal) and double the control's 4% cap.
    kw = dict(agora=AGORA, caixa_inicio_usd=10_000.0,
              posicao_antes_usd=0.0, valor_atual_usd=10_000.0)
    assert veredito_guarda(
        _compra("controle_saida_regime_candidato", 800.0), **kw) == "ok"
    assert "per_coin_cap" in veredito_guarda(_compra("controle", 800.0), **kw)


def test_estado_que_parseia_mas_nao_e_estado_nunca_vira_carteira_nova(tmp_path):
    caminho = tmp_path / "estado.json"
    caminho.write_text("{}", encoding="utf-8")
    with pytest.raises(EstadoIlegivel):
        carregar_estado(caminho)
    caminho.write_text(json.dumps(
        {"caixa_usd": 9000.0, "ciclos": 3, "posicoes": {}}),
        encoding="utf-8")
    assert carregar_estado(caminho)["ciclos"] == 3


def test_painel_rotula_posicao_sem_abertura_mesmo_com_trades_depois(tmp_path):
    (tmp_path / "estado.json").write_text(json.dumps({
        "caixa_usd": 10_800.0, "ciclos": 10, "trades": 5,
        "posicoes": {"bitcoin": {"qtd": -0.01, "tipo": "short"},
                     "litecoin": {"qtd": 4.0, "tipo": "long"}}}),
        encoding="utf-8")
    (tmp_path / "evolucao.csv").write_text(
        "quando,valor_total_usd,taxas_acumuladas_usd\n"
        "2026-12-18T12:00:00+00:00,10100.0,3.12\n", encoding="utf-8")
    (tmp_path / "historico.csv").write_text(
        "quando,moeda,acao,preco\n"
        "2026-12-18T11:00:00+00:00,litecoin,compra,100.0\n"
        "2026-12-18T12:00:00+00:00,bitcoin,parado,90000.0\n",
        encoding="utf-8")
    resumo = resumir_modelo("sintetico", tmp_path)
    assert any("sem linha de abertura" in a and "bitcoin" in a
               and "litecoin" not in a for a in resumo["avisos"])
