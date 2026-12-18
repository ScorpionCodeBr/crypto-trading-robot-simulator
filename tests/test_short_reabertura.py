"""Short reopening, offline/shadow (SHORT_REOPENING.md, 2026-12-18).

The clock completing opens nothing; evidence recomputed plus a dated
decision plus the floor open a SHADOW design only. Synthetic times
after the registered floor, synthetic prices, no network, no file
written, the live config never mutated.
"""
import math
from dataclasses import replace
from pathlib import Path

import pytest

from simulador.config import DEFAULT_CONFIG, Config
from simulador.execucao_simulada import CondicoesMercado
from simulador.kill_switch import KillSwitch
from simulador.short_reabertura import (
    ESCOPO_REABERTURA, DecisaoReaberturaShort, avaliar_reabertura,
    checar_abertura_short_sombra, checar_fechamento_short_sombra,
    ensaiar_short_sombra, funding_intervalo_real,
    manifesto_nascimento_take_profit, stop_short_atingido)

INICIO = "2026-12-16T21:00:00+00:00"
ULTIMO = "2026-12-23T21:00:00+00:00"          # the registered floor
AGORA = "2026-12-23T21:30:00+00:00"


def evidencia(**mudancas):
    base = {"elegivel_7_dias": True, "dias_consecutivos": 7,
            "ciclos_na_sequencia": 169, "sequencia_inicio": INICIO,
            "ultimo_ciclo": ULTIMO, "elegivel_em": ULTIMO,
            "sequencia_horas": 168.0, "funding_verificado_alterado": False}
    return base | mudancas


def decisao(**mudancas):
    base = DecisaoReaberturaShort(
        decidida_em="2026-12-23T21:15:00+00:00",
        escopo=ESCOPO_REABERTURA, amostra_id="short-amostra-nova-v1",
        teses=("take_profit",), fonte_funding="okx",
        registro="synthetic dated record for this test")
    return replace(base, **mudancas) if mudancas else base


def abertura(**mudancas):
    args = dict(modelo="take_profit", moeda="bitcoin", valor_usd=800.0,
                preco_decisao_usd=100.0, preco_mid_usd=100.0,
                evidencia=evidencia(), decisao=decisao(), agora=AGORA,
                taxa_funding_8h=0.0001, fonte_funding="okx",
                caixa_usd=10_000.0)
    return checar_abertura_short_sombra(**(args | mudancas))


# --- the gate: clock, decision, floor ---------------------------------

def test_relogio_completo_sem_decisao_nao_abre_nada():
    veredito = avaliar_reabertura(evidencia(), None, agora=AGORA)
    assert not veredito.ok and "sem_decisao_datada" in veredito.codigos


def test_evidencia_e_decisao_validas_autorizam_a_sombra():
    assert avaliar_reabertura(evidencia(), decisao(), agora=AGORA).ok


def test_antes_do_piso_recusa_mesmo_com_tudo_forjado_a_favor():
    cedo = "2026-12-23T20:59:00+00:00"
    veredito = avaliar_reabertura(
        evidencia(ultimo_ciclo=cedo), decisao(decidida_em=cedo),
        agora=cedo)
    assert not veredito.ok and "antes_do_piso" in veredito.codigos


@pytest.mark.parametrize("mudancas,codigo", [
    ({"elegivel_7_dias": False}, "relogio_incompleto"),
    ({"elegivel_7_dias": "sim"}, "relogio_incompleto"),
    ({"dias_consecutivos": 30}, "dias_inconsistentes"),
    ({"dias_consecutivos": True}, "dias_inconsistentes"),
    ({"sequencia_horas": 999.0}, "horas_inconsistentes"),
    ({"sequencia_horas": math.nan}, "horas_inconsistentes"),
    ({"ciclos_na_sequencia": 2}, "ciclos_insuficientes"),
    ({"elegivel_em": "2026-12-20T21:00:00+00:00"},
     "elegibilidade_inconsistente"),
    ({"ultimo_ciclo": "2026-12-24T21:00:00+00:00",
      "dias_consecutivos": 8, "sequencia_horas": 192.0,
      "ciclos_na_sequencia": 193}, "evidencia_do_futuro"),
    ({"sequencia_inicio": "2026-12-16T21:00:00"},  # naive
     "evidencia_sem_tempos"),
])
def test_evidencia_forjada_ou_assertada_falha_fechada(mudancas, codigo):
    veredito = avaliar_reabertura(evidencia(**mudancas), decisao(),
                                  agora=AGORA)
    assert not veredito.ok and codigo in veredito.codigos


def test_bool_sozinho_e_sequencia_curta_e_velha_recusam():
    assert not avaliar_reabertura({"elegivel_7_dias": True}, decisao(),
                                  agora=AGORA).ok
    assert not avaliar_reabertura(None, decisao(), agora=AGORA).ok
    curta = evidencia(ultimo_ciclo="2026-12-23T20:00:00+00:00",
                      dias_consecutivos=6, sequencia_horas=167.0,
                      ciclos_na_sequencia=168, elegivel_7_dias=False)
    assert "sequencia_curta" in avaliar_reabertura(
        curta, decisao(), agora=AGORA).codigos
    # Complete once, silent since: no longer current.
    velha = avaliar_reabertura(evidencia(), decisao(),
                               agora="2026-12-25T21:30:00+00:00")
    assert "evidencia_velha" in velha.codigos


@pytest.mark.parametrize("mudancas,codigo", [
    ({"decidida_em": "2026-12-23T21:00:00"}, "decisao_sem_data"),
    ({"decidida_em": "2026-12-20T21:00:00+00:00"},
     "decisao_antes_da_evidencia"),
    ({"decidida_em": "2026-12-23T22:00:00+00:00"}, "decisao_do_futuro"),
    ({"escopo": "trocar_de_tese"}, "escopo_errado"),
    ({"amostra_id": "coorte_robo"}, "amostra_reservada"),
    ({"amostra_id": "p1"}, "amostra_invalida"),
    ({"amostra_id": "vivo"}, "amostra_reservada"),
    ({"teses": ("controle",)}, "teses_invalidas"),       # long-only
    ({"teses": ("take_profit", "take_profit")}, "teses_invalidas"),
    ({"teses": ()}, "teses_invalidas"),
    ({"teses": "take_profit"}, "teses_invalidas"),
    ({"fonte_funding": ""}, "fonte_funding_ausente"),
    ({"registro": "  "}, "registro_ausente"),
])
def test_decisao_forjada_ou_malformada_recusa(mudancas, codigo):
    veredito = avaliar_reabertura(evidencia(), decisao(**mudancas),
                                  agora=AGORA)
    assert not veredito.ok and codigo in veredito.codigos


def test_decisao_hostil_grande_recusa_sem_trabalho_proporcional():
    enorme = decisao(teses=tuple(f"t{i}" for i in range(10_000)),
                     registro="x" * 1_000_000)
    veredito = avaliar_reabertura(evidencia(), enorme, agora=AGORA)
    assert not veredito.ok
    assert "teses_invalidas" in veredito.codigos
    assert "registro_ausente" in veredito.codigos


def test_decisao_dict_e_agora_naive_falham_fechados():
    assert not avaliar_reabertura(evidencia(), {"decidida_em": AGORA},
                                  agora=AGORA).ok
    assert not avaliar_reabertura(evidencia(), decisao(),
                                  agora="2026-12-23T21:30:00").ok


# --- funding on real hours ---------------------------------------------

def test_funding_horas_reais_positivo_e_negativo():
    # 3.5 real hours (dropped cycles), not the nominal one hour.
    recebido = funding_intervalo_real(
        valor_posicao_usd=800.0, taxa_8h=0.0008,
        inicio="2026-12-23T21:30:00+00:00",
        fim="2026-12-24T01:00:00+00:00", fonte="okx")
    assert recebido["horas_reais"] == 3.5
    assert recebido["valor_usd"] == round(800 * 0.0008 * 3.5 / 8, 4) > 0
    pago = funding_intervalo_real(
        valor_posicao_usd=800.0, taxa_8h=-0.0008,
        inicio="2026-12-23T21:30:00+00:00",
        fim="2026-12-24T01:00:00+00:00", fonte="okx")
    assert pago["valor_usd"] == -recebido["valor_usd"]
    assert pago["sentido"] == "pago"


@pytest.mark.parametrize("mudancas", [
    {"taxa_8h": math.nan}, {"taxa_8h": math.inf}, {"taxa_8h": None},
    {"taxa_8h": True}, {"taxa_8h": 0.5}, {"valor_posicao_usd": 0.0},
    {"valor_posicao_usd": math.nan}, {"fonte": ""},
    {"fim": "2026-12-23T21:30:00+00:00"},            # zero hours
    {"fim": "2026-12-23T20:30:00+00:00"},            # negative
    {"fim": "2026-12-24T21:30:00+00:00"},            # 24h, one rate
    {"inicio": "2026-12-23T21:30:00"},               # naive
])
def test_funding_invalido_nunca_vira_zero(mudancas):
    args = dict(valor_posicao_usd=800.0, taxa_8h=0.0001,
                inicio="2026-12-23T21:30:00+00:00",
                fim="2026-12-23T22:30:00+00:00", fonte="okx")
    with pytest.raises(ValueError):
        funding_intervalo_real(**(args | mudancas))


def test_stop_short_le_o_config_e_recusa_preco_invalido():
    assert stop_short_atingido(100.0, 110.0)
    assert not stop_short_atingido(100.0, 109.9)
    with pytest.raises(ValueError):
        stop_short_atingido(100.0, math.nan)


# --- opening: every leg -------------------------------------------------

def test_abertura_sombra_valida_nas_quatro_moedas_e_limites_da_tese():
    for moeda in ("bitcoin", "ethereum", "binancecoin", "solana"):
        assert abertura(moeda=moeda)["ok"], moeda
    limites = abertura()["limites"]
    assert limites["exposicao_short_maxima_usd"] == 3_200.0  # 4 x 8%
    assert limites["permite_short"] is True


def test_abertura_recusas_nomeadas():
    assert "sem_decisao_datada" in abertura(decisao=None)["codigos"]
    assert "moeda_nao_shortavel" in abertura(moeda="cardano")["codigos"]
    assert "tese_fora_da_decisao" in abertura(
        modelo="entrada_antecipada")["codigos"]
    assert "fonte_nao_verificada" in abertura(
        fonte_funding="binance")["codigos"]
    for taxa in (None, math.nan, math.inf, 0.5):
        assert "funding_do_ciclo_invalido" in abertura(
            taxa_funding_8h=taxa)["codigos"]
    assert "leverage_refused" in abertura(alavancagem=2.0)["codigos"]
    assert "leverage_refused" in abertura(alavancagem=0.5)["codigos"]
    assert "short_cap_exceeded" in abertura(valor_usd=800.01)["codigos"]
    assert "exposicao_short_excedida" in abertura(
        exposicao_short_usd=2_500.0)["codigos"]
    assert "daily_loss_limit_reached" in abertura(
        perda_hoje_usd=1_000.0)["codigos"]


def test_kill_switch_bloqueia_abertura_mas_nunca_o_fechamento():
    kill = KillSwitch()
    kill.engage("synthetic rehearsal incident")
    assert "kill_switch_active" in abertura(kill_switch=kill)["codigos"]
    # No evidence, no decision, suspension in force, kill engaged,
    # daily loss reached: the reduce-only close still passes.
    fechamento = checar_fechamento_short_sombra(
        modelo="take_profit", moeda="bitcoin", valor_usd=700.0,
        posicao_existente_usd=700.0, preco_decisao_usd=90.0,
        preco_mid_usd=90.0, caixa_usd=10_800.0,
        exposicao_short_usd=700.0, perda_hoje_usd=5_000.0,
        kill_switch=kill)
    assert fechamento["ok"], fechamento
    assert DEFAULT_CONFIG.funding_verificado is False


def test_fechamento_so_a_forma_o_vincula():
    base = dict(modelo="take_profit", moeda="bitcoin", valor_usd=700.0,
                posicao_existente_usd=700.0, preco_decisao_usd=90.0,
                preco_mid_usd=90.0, caixa_usd=10_800.0)
    assert not checar_fechamento_short_sombra(
        **base | {"valor_usd": 700.01})["ok"]       # more than exists
    assert not checar_fechamento_short_sombra(
        **base | {"alavancagem": 3.0})["ok"]
    assert not checar_fechamento_short_sombra(
        **base | {"moeda": "cardano"})["ok"]


def test_config_viva_nunca_mutada_e_bool_virado_nao_basta():
    viva = Config()
    assert abertura(config=viva)["ok"]
    assert viva.funding_verificado is False
    # The defect this design fixes: a flipped bool alone.
    virada = Config(funding_verificado=True)
    assert not abertura(config=virada, decisao=None)["ok"]
    assert not abertura(config=virada, evidencia=None)["ok"]


# --- take_profit's own birth ---------------------------------------------

def test_manifesto_proprio_sem_nascer_e_coorte_v1_intocada():
    manifesto = manifesto_nascimento_take_profit(
        evidencia(), decisao(), agora=AGORA)
    assert manifesto["nascida"] is False
    assert manifesto["teses"] == ["take_profit"]
    assert manifesto["reguas"] == ["buy_and_hold", "dca"]
    criterios = manifesto["criterios"]
    assert criterios["dias_minimos"] == 30
    assert criterios["longs_e_shorts_contados_separados"] is True
    assert criterios["contagem_comparacoes_multiplas"] == 13
    with pytest.raises(ValueError):
        manifesto_nascimento_take_profit(evidencia(), None, agora=AGORA)
    from simulador.coorte_robo import validar_elenco
    with pytest.raises(ValueError):      # cohort v1 still refuses it
        validar_elenco(["take_profit"])


def test_modulo_nao_importado_pelo_vivo_p1_ou_coorte():
    raiz = Path(__file__).resolve().parent.parent / "src" / "simulador"
    for nome in ("main.py", "agente.py", "coorte_robo.py",
                 "coorte_livro.py", "config.py"):
        assert "short_reabertura" not in (
            raiz / nome).read_text(encoding="utf-8"), nome


# --- end-to-end mock rehearsal -------------------------------------------

def _ensaio(taxa=0.0008, preco_volta=90.0, **mudancas):
    args = dict(
        evidencia=evidencia(), decisao=decisao(), agora_abertura=AGORA,
        mercado_abertura=CondicoesMercado(preco_medio=100.0),
        intervalos_funding=[{
            "inicio": AGORA, "fim": "2026-12-24T01:00:00+00:00",
            "taxa_8h": taxa, "fonte": "okx", "preco_posicao": 95.0}],
        agora_fechamento="2026-12-24T01:00:00+00:00",
        mercado_fechamento=CondicoesMercado(preco_medio=preco_volta))
    return ensaiar_short_sombra(**(args | mudancas))


def test_ensaio_ponta_a_ponta_funding_positivo_reconcilia():
    r = _ensaio()
    assert r["estado"] == "fechado" and r["posicao"] is None
    assert r["funding"][0]["horas_reais"] == 3.5
    assert r["funding_total_usd"] > 0
    # Independent arithmetic: proceeds - fees + funding - buy-back.
    esperado = round(r["abertura"]["proventos_usd"]
                     - r["abertura"]["taxa_abertura_usd"]
                     + r["funding_total_usd"]
                     - r["fechamento"]["custo_usd"]
                     - r["fechamento"]["taxa_usd"], 4)
    assert r["pnl_usd"] == esperado > 0     # price fell 10%, synthetic
    # Exact quantity: the adverse buy-back left no dust.
    assert r["fechamento"]["quantidade"] == r["abertura"]["quantidade"]
    assert r["fechamento"]["preco_executado"] > 90.0
    assert DEFAULT_CONFIG.funding_verificado is False


def test_ensaio_funding_negativo_e_stop_com_kill_acionado():
    pago = _ensaio(taxa=-0.0008)
    assert pago["funding_total_usd"] < 0 and pago["estado"] == "fechado"
    kill = KillSwitch()
    # Price rose past the +10% stop; the kill switch engages before
    # the close and the buy-back still happens.
    r = _ensaio(preco_volta=112.0, kill_switch=kill,
                antes_do_fechamento=lambda: kill.engage("synthetic"))
    assert stop_short_atingido(r["abertura"]["preco_entrada"], 112.0)
    assert r["estado"] == "fechado" and r["pnl_usd"] < 0


def test_ensaio_recusas_e_funding_pendente_sem_pnl_alegado():
    assert _ensaio(decisao=None)["estado"] == "recusado"
    assert _ensaio(alavancagem=5.0)["estado"] == "recusado"
    kill = KillSwitch()
    kill.engage("synthetic")
    assert _ensaio(kill_switch=kill)["caixa_usd"] == 10_000.0
    pendente = _ensaio(intervalos_funding=[{
        "inicio": AGORA, "fim": "2026-12-24T01:00:00+00:00",
        "taxa_8h": math.nan, "fonte": "okx", "preco_posicao": 95.0}])
    assert pendente["estado"] == "funding_pendente"
    assert pendente["pnl_usd"] is None and pendente["posicao"] is not None


def test_ensaio_fechamento_parcial_so_quando_a_profundidade_limita():
    r = _ensaio(mercado_fechamento=CondicoesMercado(
        preco_medio=90.0, profundidade_usd=200.0))
    assert r["estado"] == "fechado_parcial"
    assert r["pnl_usd"] is None and r["posicao"]["quantidade"] > 0
