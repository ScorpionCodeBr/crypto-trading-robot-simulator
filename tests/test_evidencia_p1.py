"""P1 live-evidence collector (evidencia_p1.py).

The sample clock starts at the P0 closure: cycles and closed trades
under the uncorrected engine must not count toward the 30-day /
30-closed-trade minimum, silence must not inflate live days, and
missing evidence must reach the gate as missing (failure), never as
a quietly smaller sample.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from simulador.evidencia_p1 import (
    INICIO_AMOSTRA_P1, PERIODOS_P1_2_REGISTRADOS, coletar_evidencia_p1,
    coletar_tese,
)

INICIO = datetime(2026, 12, 15, 19, 16, 22, tzinfo=timezone.utc)


def _escrever(base: Path, evolucao: list, historico: list) -> tuple:
    base.mkdir(parents=True, exist_ok=True)
    evo = base / "evolucao.csv"
    evo.write_text(
        "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
        "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n"
        + "".join(f"{t.isoformat()},0,{v},0,,0,0,0\n" for t, v in evolucao),
        encoding="utf-8")
    hist = base / "historico.csv"
    hist.write_text(
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd,"
        "fonte_preco\n"
        + "".join(f"{t.isoformat()},bitcoin,{acao},1,50,{motivo},0,0,"
                  "binance\n" for t, acao, motivo in historico),
        encoding="utf-8")
    return evo, hist


def test_amostra_comeca_no_fechamento_do_p0():
    assert INICIO_AMOSTRA_P1 == INICIO


def test_antes_do_p0_nao_conta(tmp_path):
    antes = INICIO - timedelta(days=9)
    evo, hist = _escrever(
        tmp_path,
        [(antes, 9000.0), (INICIO + timedelta(hours=1), 10000.0),
         (INICIO + timedelta(days=2, hours=1), 10100.0)],
        [(antes, "venda", "old engine"), (antes, "short", "old"),
         (INICIO + timedelta(days=1), "venda", "take-profit")])
    evidencia = coletar_tese(evo, hist)
    assert evidencia["dias_ao_vivo"] == 2
    assert evidencia["trades_fechados"] == 1
    assert evidencia["retorno_pct"] == pytest.approx(1.0)
    assert evidencia["marca_pnl_short"] is None


def test_silencio_nao_infla_dias_e_lacuna_aparece(tmp_path):
    evo, hist = _escrever(
        tmp_path,
        [(INICIO + timedelta(hours=1), 10000.0),
         (INICIO + timedelta(days=10), 10050.0)],
        [])
    evidencia = coletar_tese(evo, hist)
    assert evidencia["dias_ao_vivo"] == 10
    assert evidencia["maior_lacuna_horas"] == pytest.approx(239.0)
    assert evidencia["pior_dia_pct"] is None  # no pair within 24h


def test_drawdown_pior_dia_e_governador(tmp_path):
    evo, hist = _escrever(
        tmp_path,
        [(INICIO + timedelta(hours=h), v) for h, v in
         [(1, 10000.0), (13, 11000.0), (25, 9900.0), (49, 10500.0)]],
        [(INICIO + timedelta(hours=26), "parado",
          "buy paused by the risk governor: total value -10.0% vs the "
          "24h peak"),
         (INICIO + timedelta(hours=26), "funding", "not calculated")])
    evidencia = coletar_tese(evo, hist)
    assert evidencia["drawdown_max_pct"] == pytest.approx(10.0)
    assert evidencia["pior_dia_pct"] == pytest.approx(-10.0)
    assert evidencia["governador_atuou"] is True
    assert "provisional" in evidencia["marca_pnl_short"]


def test_arquivo_ausente_e_evidencia_ausente(tmp_path):
    evidencia = coletar_tese(tmp_path / "evolucao.csv",
                             tmp_path / "historico.csv")
    assert evidencia["dias_ao_vivo"] == 0
    assert evidencia["retorno_pct"] is None
    assert evidencia["ultimo_ciclo"] is None


def test_linha_corrompida_falha_alto(tmp_path):
    evo, hist = _escrever(tmp_path, [(INICIO, 10000.0)], [])
    evo.write_text(evo.read_text(encoding="utf-8")
                   + "not-a-date,0,1,0,,0,0,0\n", encoding="utf-8")
    with pytest.raises(ValueError):
        coletar_tese(evo, hist)


def test_coleta_completa_julga_controle_contra_reguas(tmp_path):
    state = tmp_path / "state"
    pontos = [(INICIO + timedelta(hours=1), 10000.0),
              (INICIO + timedelta(days=1, hours=1), 10020.0)]
    _escrever(state, pontos, [])
    for nome, final in (("buy_and_hold", 9900.0), ("dca", 9950.0),
                        ("take_profit", 10100.0)):
        _escrever(state / "sleeves" / nome,
                  [pontos[0], (pontos[1][0], final)], [])
    resultado = coletar_evidencia_p1(state)
    assert set(resultado["teses"]) == {"controle", "take_profit"}
    assert resultado["reguas"]["buy_and_hold"]["retorno_pct"] == \
        pytest.approx(-1.0)
    avaliacao = resultado["avaliacao_controle"]
    assert avaliacao["aprovado"] is False
    bloqueios = " ".join(avaliacao["bloqueios"])
    assert "P1.1 live sample: 1 days < 30" in bloqueios
    assert "0 closed trades < 30" in bloqueios
    # The recorded second P1.2 period fails honestly; it is not hidden.
    # The third (pre-registered diagnostic rally sweep) fails the
    # ruler conditions and is recorded too — it rescues nothing.
    assert "P1.2 backtest period 2" in bloqueios
    assert "P1.2 backtest period 3" in bloqueios
    assert len(PERIODOS_P1_2_REGISTRADOS) == 3
