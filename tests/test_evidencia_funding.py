"""Funding-evidence collector (gate P0.3): streak counted from record.

Expected values are hand-counted from the fixture timestamps below
(independent oracle: calendar arithmetic done by hand), never derived
from the collector's own logic.
"""
import csv

import pytest

from simulador.evidencia_funding import coletar_evidencia_funding

APLICADA_OKX = ("short funding received: rate 0.0078% per 8h, "
                "US$ +0.0075 over 1.0h; source: okx (proxy for the "
                "Binance rate, gate P0.3 measurement; new shorts "
                "still suspended)")
NAO_CALCULADA = ("Funding not calculated this cycle (Binance "
                 "futures API and OKX fallback unavailable); "
                 "nothing charged")


def _escrever(tmp_path, ciclos, funding):
    """ciclos: list of ISO timestamps; funding: {timestamp: motivo}."""
    with (tmp_path / "evolucao.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["quando", "caixa_usd", "valor_total_usd"])
        for c in ciclos:
            w.writerow([c, 10000.0, 10000.0])
    with (tmp_path / "historico.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["quando", "moeda", "acao", "preco", "score",
                    "motivo", "taxas_usd", "valor_usd", "fonte_preco"])
        for quando, motivo in funding.items():
            w.writerow([quando, "ethereum", "funding", 1.0, 0.0,
                        motivo, 0.0, 0.001, "binance"])
    return tmp_path


def _horas(inicio_dia, n):
    return [f"2026-12-{inicio_dia + (h // 24):02d}T{h % 24:02d}:00:00+00:00"
            for h in range(n)]


def test_oito_dias_horarios_elegivel(tmp_path):
    # 2026-12-01T00:00 .. 2026-12-09T00:00 hourly = 193 cycles,
    # exactly 8 whole 24h periods by hand.
    ciclos = _horas(1, 193)
    r = coletar_evidencia_funding(
        _escrever(tmp_path, ciclos, {c: APLICADA_OKX for c in ciclos}))
    assert r["dias_consecutivos"] == 8
    assert r["ciclos_na_sequencia"] == 193
    assert r["elegivel_7_dias"] is True
    assert r["fontes_na_sequencia"] == {"okx": 193}
    assert r["funding_verificado_alterado"] is False


def test_ciclo_sem_funding_quebra_sequencia(tmp_path):
    ciclos = _horas(1, 193)
    funding = {c: APLICADA_OKX for c in ciclos}
    del funding[ciclos[-25]]  # uncovered cycle 24h before the end
    r = coletar_evidencia_funding(_escrever(tmp_path, ciclos, funding))
    # Streak is only the last 24 hourly cycles = 23h span = 0 days.
    assert r["ciclos_na_sequencia"] == 24
    assert r["dias_consecutivos"] == 0
    assert r["elegivel_7_dias"] is False


def test_nao_calculada_e_gap_quebram(tmp_path):
    ciclos = _horas(1, 50)
    funding = {c: APLICADA_OKX for c in ciclos}
    funding[ciclos[-2]] = NAO_CALCULADA
    r = coletar_evidencia_funding(_escrever(tmp_path, ciclos, funding))
    assert r["ciclos_na_sequencia"] == 1
    assert r["linhas_funding_nao_calculadas"] == 1

    ciclos_gap = ciclos[:10] + ["2026-12-03T00:00:00+00:00"]
    funding_gap = {c: APLICADA_OKX for c in ciclos_gap}
    r2 = coletar_evidencia_funding(
        _escrever(tmp_path, ciclos_gap, funding_gap))
    assert r2["ciclos_na_sequencia"] == 1  # silence cannot inflate


def test_ausente_e_malformado(tmp_path):
    r = coletar_evidencia_funding(tmp_path)
    assert r["elegivel_7_dias"] is False and r["evidencia_ausente"]
    _escrever(tmp_path, ["2026-12-01T00:00:00"], {})  # no timezone
    with pytest.raises(ValueError):
        coletar_evidencia_funding(tmp_path)
