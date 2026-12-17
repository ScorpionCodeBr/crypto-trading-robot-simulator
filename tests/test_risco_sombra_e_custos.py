"""Shadow risk fires on paper and touches nothing live; the cost ruler
adds up and says n/m instead of zero."""
import copy
from datetime import datetime, timedelta, timezone

from simulador.config import Config
from simulador.custos_diagnostico import (
    custo_fechamento_estimado, regua_de_custos, tabela_markdown,
)
from simulador.data import SeriePrecos
from simulador.risco_sombra import (
    avaliar_risco_sombra, correlacao_e_volatilidade, estado_sombra_inicial,
    exposicao_agregada, kelly_diagnostico, religar_sombra,
    reproduzir_sombra,
)

AGORA = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)


def _pontos(valores, passo_horas=24):
    inicio = AGORA - timedelta(hours=passo_horas * (len(valores) - 1))
    return [(inicio + timedelta(hours=passo_horas * i), v)
            for i, v in enumerate(valores)]


def test_kill_switch_sombra_dispara_e_nao_altera_nada_vivo():
    pontos = _pontos([10_000, 11_000, 9_000])  # -18.2% from peak
    estado = estado_sombra_inicial()
    carteira_viva = {"caixa_usd": 2_000.0,
                     "posicoes": {"bitcoin": {"qtd": 0.01, "preco_medio": 90_000}}}
    antes = (copy.deepcopy(pontos), copy.deepcopy(estado),
              copy.deepcopy(carteira_viva))
    r = avaliar_risco_sombra(pontos, 9_000, AGORA, estado)
    assert r["modo"] == "morto"
    assert r["eventos"][0]["tipo"] == "sombra_kill_switch"
    assert "CLOSE every position" in r["eventos"][0]["detalhe"]
    assert "untouched" in r["eventos"][0]["detalhe"]
    # The whole point: inputs and the live wallet are byte-identical.
    assert (pontos, estado, carteira_viva) == antes


def test_limite_diario_pausa_e_religa_no_dia_seguinte():
    pontos = [(AGORA - timedelta(hours=5), 10_000.0)]
    r = avaliar_risco_sombra(pontos, 9_300, AGORA)  # -7% in 24h
    assert r["modo"] == "pausado_dia"
    amanha = AGORA + timedelta(days=1)
    r2 = avaliar_risco_sombra(pontos + [(amanha, 9_300.0)], 9_300,
                              amanha, r["estado"])
    assert r2["modo"] == "normal"
    assert any(e["tipo"] == "sombra_religou_dia" for e in r2["eventos"])


def test_dia_ruim_comum_nao_dispara():
    # -4.6% was the control thesis's worst observed day: no brake.
    pontos = [(AGORA - timedelta(hours=5), 10_000.0)]
    r = avaliar_risco_sombra(pontos, 9_540, AGORA)
    assert r["modo"] == "normal" and r["eventos"] == []


def test_sem_historico_nao_inventa_drawdown():
    r = avaliar_risco_sombra([], 5_000, AGORA)
    assert r["drawdown_pico_pct"] is None and r["eventos"] == []


def test_religar_exige_decisao_tempo_e_recuperacao():
    morto = avaliar_risco_sombra(_pontos([11_000, 9_000]), 9_000, AGORA)["estado"]
    assert morto["modo"] == "morto"
    # No decision id:
    assert not religar_sombra(morto, AGORA + timedelta(days=30), 5.0)["religou"]
    # Too soon:
    assert not religar_sombra(morto, AGORA + timedelta(days=2), 5.0,
                              decisao_registrada="decisao-1")["religou"]
    # Still deep underwater, same thesis:
    r = religar_sombra(morto, AGORA + timedelta(days=10), 15.0,
                       decisao_registrada="decisao-1")
    assert not r["religou"] and "stays halted" in r["motivo"]
    # New thesis version satisfies the third leg:
    assert religar_sombra(morto, AGORA + timedelta(days=10), 15.0,
                          decisao_registrada="decisao-1",
                          nova_versao_tese=True)["religou"]
    # Or recovered drawdown:
    ok = religar_sombra(morto, AGORA + timedelta(days=10), 5.0,
                        decisao_registrada="decisao-1")
    assert ok["religou"] and ok["estado"]["modo"] == "normal"


def test_replay_registra_quando_a_sombra_teria_agido():
    pontos = _pontos([10_000, 10_500, 10_200, 8_500, 9_500, 12_000])
    r = reproduzir_sombra(pontos)
    tipos = [e["tipo"] for e in r["eventos"]]
    assert "sombra_kill_switch" in tipos
    assert r["modo_final"] == "morto"  # never self-re-arms in a replay
    assert r["evidencia_p1"] is False


def test_exposicao_agregada_nomeia_concentracao():
    carteiras = {f"m{i}": {"bitcoin": 400.0, f"alt{i}": 400.0}
                 for i in range(8)}
    carteiras["m0"]["ethereum"] = -800.0
    r = exposicao_agregada(carteiras)
    assert r["por_moeda"]["bitcoin"]["num_modelos"] == 8
    assert any("bitcoin" in a for a in r["alertas_concentracao"])
    assert r["por_moeda"]["ethereum"]["liquido_usd"] == -800.0
    assert 1 <= r["moedas_efetivas"] <= len(r["por_moeda"])


def test_correlacao_perfeita_eh_uma_aposta_so():
    base = [100.0]
    for i in range(40):
        base.append(base[-1] * (1.02 if i % 3 else 0.97))
    series = [SeriePrecos(m, [p * f for p in base])
              for m, f in (("a", 1), ("b", 2), ("c", 5))]
    r = correlacao_e_volatilidade(series)
    assert r["correlacao_media"] == 1.0
    assert r["apostas_efetivas"] == 1.0
    assert "pseudo" in r["limites"] or "Pseudo" in r["limites"] \
        or "pseudo-ATR" in r["limites"]


def test_kelly_recusa_sem_edge_e_respeita_teto():
    assert kelly_diagnostico([0.1] * 10)["kelly_diagnostico_pct"] is None
    assert kelly_diagnostico([0.1] * 40)["kelly_diagnostico_pct"] is None
    r = kelly_diagnostico([0.20] * 35 + [-0.05] * 15, teto_pct=0.04)
    assert r["kelly_diagnostico_pct"] <= 4.0
    assert r["aplicavel"] is False
    assert r["win_rate_wilson_inferior_pct"] < r["win_rate_pct"]
    # A losing sample never suggests a positive size.
    r = kelly_diagnostico([0.05] * 10 + [-0.15] * 30)
    assert r["kelly_diagnostico_pct"] == 0.0


# ------------------------------------------------------------------ costs

def _decisoes():
    return [
        {"acao": "compra", "moeda": "bitcoin", "preco": 100.0,
         "valor_usd": 400.0, "taxas_usd": 0.60, "motivo": "buy"},
        {"acao": "venda", "moeda": "bitcoin", "preco": 110.0,
         "valor_usd": 440.0, "taxas_usd": 0.66, "motivo": "take-profit"},
        {"acao": "funding", "moeda": "ethereum", "valor_usd": 0.25,
         "taxas_usd": 0.0, "motivo": "funding received"},
        {"acao": "parado", "moeda": "solana", "valor_usd": 0.0,
         "taxas_usd": 0.0, "motivo": "waiting"},
    ]


def test_regua_identidade_confere_e_separa_taker_slippage():
    r = regua_de_custos(_decisoes(), valor_final=10_039.0, modelo="x")
    assert r["identidade_confere"] is True
    assert r["taxas_total_registradas_usd"] == 1.26
    # Long rate 0.10% taker + 0.05% slippage => 2/3 and 1/3.
    assert r["taxas_taker_usd"] == 0.84
    assert r["slippage_provisao_usd"] == 0.42
    assert r["funding_liquido_usd"] == 0.25
    assert r["pnl_bruto_preco_usd"] == 39.0 + 1.26 - 0.25
    assert r["spread_sombra_memo_usd"] > 0
    assert r["pnl_se_spread_tambem_pago_usd"] < r["pnl_liquido_marcado_usd"]


def test_fechamento_sem_posicoes_eh_none_nao_zero():
    r = regua_de_custos(_decisoes(), valor_final=10_039.0, modelo="x")
    assert r["custo_fechamento"] is None
    assert r["pnl_realizavel_usd"] is None
    assert "n/m" in tabela_markdown([r])


def test_fechamento_com_posicoes_e_sem_preco_declarado():
    c = Config()
    pos = {"bitcoin": {"qtd": 0.01}, "ethereum": {"qtd": -0.2},
           "solana": {"qtd": 3.0}}
    f = custo_fechamento_estimado(pos, {"bitcoin": 90_000, "ethereum": 3_000}, c)
    assert f["sem_preco"] == ["solana"] and f["completo"] is False
    assert f["por_moeda"]["bitcoin"] == c.custo_trade(900.0, "long")
    assert f["por_moeda"]["ethereum"] == c.custo_trade(600.0, "short")
    r = regua_de_custos(_decisoes(), 10_039.0, posicoes={"bitcoin": {"qtd": 0.01}},
                        precos={"bitcoin": 90_000}, modelo="x")
    assert r["pnl_realizavel_usd"] == 39.0 - c.custo_trade(900.0)
