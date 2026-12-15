"""Risk governor tests (gate P0.5) — synthetic values, no internet."""
from datetime import datetime, timedelta, timezone

from simulador.agente import rodar_ciclo
from simulador.config import Config
from simulador.data import SeriePrecos
from simulador.governador import avaliar_governador, pontos_da_evolucao
from simulador.portfolio import Carteira

AGORA = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


def _pontos(*pares):
    return [(AGORA - timedelta(hours=h), v) for h, v in pares]


def test_pausa_compras_apos_queda_maior_que_10_no_dia():
    pontos = _pontos((20, 10_000.0), (2, 9_500.0))
    g = avaliar_governador(pontos, 8_900.0, AGORA, Config())
    assert g["drawdown_24h_pct"] == -11.0
    assert g["pausar_compras"] is True
    assert any("new buys paused" in a for a in g["alertas"])


def test_queda_de_10_exatos_nao_pausa():
    # The rule is MORE than 10% — exactly -10.0% does not pause.
    pontos = _pontos((20, 10_000.0))
    g = avaliar_governador(pontos, 9_000.0, AGORA, Config())
    assert g["drawdown_24h_pct"] == -10.0
    assert g["pausar_compras"] is False


def test_pico_fora_da_janela_de_24h_nao_pausa_mas_alerta_em_72h():
    # Peak 48h ago: outside the 24h pause window, inside the 72h alert.
    pontos = _pontos((48, 10_000.0), (2, 8_400.0))
    g = avaliar_governador(pontos, 8_400.0, AGORA, Config())
    assert g["pausar_compras"] is False
    assert g["drawdown_72h_pct"] == -16.0
    assert any("72h" in a for a in g["alertas"])


def test_alerta_capital_abaixo_de_85_por_5_dias():
    pontos = [(AGORA - timedelta(days=d), 8_400.0) for d in (6, 5, 4, 3, 2, 1)]
    g = avaliar_governador(pontos, 8_400.0, AGORA, Config())
    assert g["dias_abaixo_do_piso"] == 6.0
    assert any("below 85%" in a for a in g["alertas"])


def test_capital_abaixo_ha_pouco_nao_alerta_e_recuperacao_zera():
    pontos = [(AGORA - timedelta(days=2), 8_400.0)]
    g = avaliar_governador(pontos, 8_400.0, AGORA, Config())
    assert g["dias_abaixo_do_piso"] == 2.0
    assert g["alertas"] == []
    # Back above the floor: the run resets to zero.
    g2 = avaliar_governador(pontos, 9_000.0, AGORA, Config())
    assert g2["dias_abaixo_do_piso"] == 0.0


def test_sem_historico_nao_inventa_drawdown():
    g = avaliar_governador([], 10_000.0, AGORA, Config())
    assert g["drawdown_24h_pct"] is None
    assert g["drawdown_72h_pct"] is None
    assert g["pausar_compras"] is False
    assert g["alertas"] == []


def test_pontos_da_evolucao_ignora_linhas_invalidas():
    linhas = [
        {"quando": "2026-12-15T11:00:00+00:00", "valor_total_usd": "10041.54"},
        {"quando": "lixo", "valor_total_usd": "1"},
        {"quando": "2026-12-15T10:00:00+00:00", "valor_total_usd": ""},
    ]
    pontos = pontos_da_evolucao(linhas)
    assert len(pontos) == 1
    assert pontos[0][1] == 10041.54


def _serie_em_alta():
    precos = [100.0 + i * 2.0 for i in range(40)]
    return [SeriePrecos(moeda="bitcoin", precos=precos)]


def test_governador_bloqueia_compra_nova_no_ciclo():
    carteira = Carteira(Config())
    governador = {"pausar_compras": True, "drawdown_24h_pct": -11.0}
    decisoes = rodar_ciclo(_serie_em_alta(), carteira, Config(),
                           agora="2026-12-15T12:00:00+00:00",
                           governador=governador)
    assert decisoes[0]["acao"] == "parado"
    assert "risk governor" in decisoes[0]["motivo"]
    assert "bitcoin" not in carteira.posicoes
    assert carteira.caixa_usd == 10_000.0


def test_sem_governador_a_mesma_serie_compra():
    carteira = Carteira(Config())
    decisoes = rodar_ciclo(_serie_em_alta(), carteira, Config(),
                           agora="2026-12-15T12:00:00+00:00")
    assert decisoes[0]["acao"] == "compra"


def test_governador_nao_pausa_regua_buy_and_hold():
    # Benchmarks are never paused, or the comparison is corrupted.
    carteira = Carteira(Config())
    governador = {"pausar_compras": True, "drawdown_24h_pct": -11.0}
    decisoes = rodar_ciclo(_serie_em_alta(), carteira, Config(),
                           agora="2026-12-15T12:00:00+00:00",
                           variante="buy_and_hold", governador=governador)
    assert decisoes[0]["acao"] == "compra"
