"""Lean monitoring: structured events, cycle health, dead-man status."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from simulador.monitoramento import (
    evento, evento_de_saude, eventos_de_sombra, eventos_pos_trade,
    instantes_de_linhas, resumo_alertas, saude_do_ciclo, serializar_jsonl,
)

AGORA = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)


def test_eventos_pos_trade_stop_eh_alerta_parado_nao_eh_evento():
    decisoes = [
        {"quando": AGORA.isoformat(), "acao": "compra", "moeda": "bitcoin",
         "preco": 1.0, "valor_usd": 400.0, "taxas_usd": 0.6, "motivo": "buy"},
        {"quando": AGORA.isoformat(), "acao": "venda", "moeda": "solana",
         "preco": 1.0, "valor_usd": 340.0, "taxas_usd": 0.5,
         "motivo": "stop-loss: fell 15%"},
        {"quando": AGORA.isoformat(), "acao": "parado", "moeda": "x",
         "motivo": "waiting"},
        {"quando": AGORA.isoformat(), "acao": "funding", "moeda": "ethereum",
         "valor_usd": 0.1, "motivo": "funding"},
    ]
    eventos = eventos_pos_trade(decisoes, modelo="controle")
    assert [e["tipo"] for e in eventos] == ["trade", "stop", "funding"]
    assert eventos[1]["severidade"] == "alerta"
    linhas = serializar_jsonl(eventos).strip().split("\n")
    assert all(json.loads(x)["modelo"] == "controle" for x in linhas)


def test_kill_sombra_eh_critico_no_mesmo_envelope():
    eventos = eventos_de_sombra(
        [{"tipo": "sombra_kill_switch", "quando": AGORA.isoformat(),
          "sombra": True, "detalhe": "would close"}], modelo="m")
    assert eventos[0]["severidade"] == "critico"
    assert eventos[0]["dados"]["sombra"] is True


def test_saude_ok_atrasado_morto_sem_dados_relogio():
    horas = lambda h: AGORA - timedelta(hours=h)  # noqa: E731
    assert saude_do_ciclo([horas(2), horas(1), horas(0.2)], AGORA)["status"] == "ok"
    assert saude_do_ciclo([horas(4)], AGORA)["status"] == "atrasado"
    morto = saude_do_ciclo([horas(10)], AGORA)
    assert morto["status"] == "morto"
    assert evento_de_saude(morto)["severidade"] == "critico"
    assert saude_do_ciclo([], AGORA)["status"] == "sem_dados"
    assert saude_do_ciclo([AGORA + timedelta(hours=3)], AGORA)["status"] == "relogio"
    assert evento_de_saude(saude_do_ciclo([horas(0.5)], AGORA)) is None


def test_lacunas_e_ciclos_perdidos():
    instantes = [AGORA - timedelta(hours=h) for h in (10, 9, 8, 3, 2, 1, 0.1)]
    s = saude_do_ciclo(instantes, AGORA)
    assert s["maior_lacuna_horas"] == 5.0
    assert s["ciclos_perdidos_estimados"] == 4


def test_resumo_e_severidade_invalida():
    with pytest.raises(ValueError):
        evento("x", "urgentissimo")
    r = resumo_alertas([evento("trade"), evento("stop", "alerta"),
                        evento("ciclo_morto", "critico")])
    assert r["total"] == 3 and len(r["acionaveis"]) == 2


def test_instantes_de_linhas_ignora_lixo_sem_inventar():
    linhas = [{"quando": AGORA.isoformat()}, {"quando": "não é data"},
              {"quando": ""}, {}]
    assert instantes_de_linhas(linhas) == [AGORA]
