"""P2 collector: rehearsals are never testnet days (synthetic records)."""
import json
from datetime import datetime, timedelta, timezone

from simulador.evidencia_p2 import coletar_evidencia_p2

T0 = datetime(2027, 2, 1, tzinfo=timezone.utc)
EP = "https://testnet.binance.vision"


def _gravar(tmp_path, registros):
    p = tmp_path / "registro.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in registros))
    return p


def _ciclo(dia, ambiente="testnet", endpoint=EP):
    return {"quando": (T0 + timedelta(days=dia)).isoformat(),
            "ambiente": ambiente, "endpoint": endpoint, "tipo": "ciclo"}


def test_sem_registro_p2_nao_comecou(tmp_path):
    r = coletar_evidencia_p2(tmp_path / "nada.jsonl", p1_aprovado=True)
    assert r["evidencias"]["dias_testnet"] == 0
    assert r["avaliacao"]["aprovado"] is False


def test_ensaio_e_mainnet_nunca_contam(tmp_path):
    registros = [_ciclo(d, ambiente="ensaio_offline") for d in range(20)]
    registros.append(_ciclo(0, endpoint="https://api.binance.com"))
    r = coletar_evidencia_p2(_gravar(tmp_path, registros), p1_aprovado=True)
    assert r["evidencias"]["dias_testnet"] == 0
    assert r["registros_fora_de_testnet_excluidos"] == 20
    assert r["evidencias"]["falhas_execucao_nao_explicadas"] == 1


def test_quatorze_dias_limpos_e_lacuna_reinicia(tmp_path):
    base = [_ciclo(d) for d in range(15)] + [
        {"quando": T0.isoformat(), "ambiente": "testnet", "endpoint": EP,
         "tipo": "execucao", "resultado": "ok", "diverge_do_simulador": False},
        *[{"quando": (T0 + timedelta(days=d + 1)).isoformat(),
           "ambiente": "testnet", "endpoint": EP,
           "tipo": "perda_diaria", "perda_pct": -2.0}
          for d in range(14)],  # one row per 24h period (2026-12-18)
        {"quando": T0.isoformat(), "ambiente": "testnet", "endpoint": EP,
         "tipo": "kill_switch_teste", "ok": True}]
    r = coletar_evidencia_p2(_gravar(tmp_path, base), p1_aprovado=True)
    assert r["evidencias"]["dias_testnet"] == 14
    assert r["avaliacao"]["aprovado"] is True
    # same record, P1 not approved: P2 does not open
    assert coletar_evidencia_p2(_gravar(tmp_path, base))["avaliacao"]["aprovado"] is False
    # a 3-day silence in the middle restarts the count
    com_lacuna = [_ciclo(d) for d in list(range(7)) + list(range(10, 15))]
    r = coletar_evidencia_p2(_gravar(tmp_path, com_lacuna), p1_aprovado=True)
    assert r["evidencias"]["dias_testnet"] == 4
