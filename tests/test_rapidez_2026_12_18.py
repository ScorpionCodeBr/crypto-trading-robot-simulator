"""Speed front (2026-12-18, SPEED.md): equivalence first, ceilings second.

Every optimisation here is checked against the brute-force version it
replaced (kept in this file as the oracle), on seeded random records
and on the edges that break sliding windows: duplicate timestamps,
gaps longer than the window, unsorted input, non-positive values.
Every ceiling is checked to REFUSE explicitly -- never truncate,
subsample or approximate in silence. Synthetic inputs only, labelled;
no live state is touched and no live decision, fee or wallet is read
by any of this.
"""
import io
import json
import random
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from simulador import data as dados_mod
from simulador import estado_atomico, funding_liquidado
from simulador.estado_atomico import (EstadoIlegivel,
                                       carregar_com_recuperacao)
from simulador.evidencia_p1 import _perdas_sem_pausa, _picos_24h_anteriores, _pior_dia
from simulador.risco_sombra import (avaliar_risco_sombra,
                                     estado_sombra_inicial,
                                     reproduzir_sombra)
from simulador.validacao import (folds_purgados, monte_carlo_trades,
                                  pbo_simplificado, walk_forward_rolante)

BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bruto_picos(pontos):
    """The replaced implementation, verbatim in meaning."""
    saida = []
    for indice, (quando, _v) in enumerate(pontos):
        janela = [v for t, v in pontos[:indice]
                  if quando - timedelta(hours=24) <= t < quando]
        saida.append(max(janela) if janela else None)
    return saida


def _bruto_perdas(pontos, pausas, limite_pct=10.0):
    descobertas = []
    for indice, (quando, valor) in enumerate(pontos):
        janela = [v for t, v in pontos[:indice]
                  if quando - timedelta(hours=24) <= t < quando]
        if not janela or max(janela) <= 0:
            continue
        mudanca = (valor / max(janela) - 1) * 100
        if mudanca < -limite_pct and not any(
                quando - timedelta(hours=24) <= t
                <= quando + timedelta(hours=4) for t in pausas):
            descobertas.append({"quando": quando.isoformat(),
                                "mudanca_24h_pct": round(mudanca, 4)})
    return descobertas


def _serie(seed, n=400, duplicados=False, lacunas=False, quedas=True):
    rng = random.Random(seed)
    valor, pontos, t = 10_000.0, [], BASE
    for i in range(n):
        valor *= 1 + rng.gauss(0, 0.01)
        if quedas and i % 97 == 50:
            valor *= 0.82            # a >10% day, so perdas has work
        pontos.append((t, round(valor, 2)))
        if duplicados and i % 13 == 0:
            pontos.append((t, round(valor * 1.05, 2)))  # same instant
        t += timedelta(hours=30 if (lacunas and i % 41 == 0) else 1)
    return pontos


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("duplicados,lacunas",
                         [(False, False), (True, False),
                          (False, True), (True, True)])
def test_picos_24h_identicos_a_forca_bruta(seed, duplicados, lacunas):
    pontos = _serie(seed, duplicados=duplicados, lacunas=lacunas)
    assert _picos_24h_anteriores(pontos) == _bruto_picos(pontos)
    pausas = [BASE + timedelta(hours=h) for h in (60, 61, 300, 299)]
    assert _perdas_sem_pausa(pontos, pausas) == _bruto_perdas(pontos, pausas)
    assert _perdas_sem_pausa(pontos, []) == _bruto_perdas(pontos, [])


def test_picos_24h_bordas():
    assert _picos_24h_anteriores([]) == []
    assert _pior_dia([]) is None
    # Unsorted keeps the original index-order meaning.
    pontos = [(BASE + timedelta(hours=5), 100.0), (BASE, 200.0),
              (BASE + timedelta(hours=6), 50.0)]
    assert _picos_24h_anteriores(pontos) == _bruto_picos(pontos)
    # Non-positive peaks never divide, exactly as before.
    negativos = [(BASE, -5.0), (BASE + timedelta(hours=1), 0.0),
                 (BASE + timedelta(hours=2), 10.0)]
    assert _picos_24h_anteriores(negativos) == _bruto_picos(negativos)
    assert _pior_dia(negativos) is None
    # Exactly 24h old is inside; the same instant is not.
    borda = [(BASE, 200.0), (BASE + timedelta(hours=24), 100.0),
             (BASE + timedelta(hours=24), 400.0)]
    assert _picos_24h_anteriores(borda) == [None, 200.0, 200.0]


def test_picos_24h_ano_horario_e_linear():
    # 8,760 hourly points: the brute force measured minutes per wallet
    # on a shared VM (SPEED.md); the sliding window is milliseconds.
    # The bound is deliberately loose for shared CI -- it catches a
    # return to quadratic, it does not grade the machine.
    pontos = _serie(7, n=8760, quedas=False)
    t0 = time.perf_counter()
    picos = _picos_24h_anteriores(pontos)
    assert time.perf_counter() - t0 < 5.0
    assert len(picos) == 8760 and picos[0] is None


def test_reproduzir_sombra_identico_ao_prefixo_inteiro():
    for seed in range(4):
        pontos = _serie(seed + 20, n=300)
        estado = estado_sombra_inicial()
        for i, (quando, valor) in enumerate(sorted(pontos)):
            estado = avaliar_risco_sombra(
                sorted(pontos)[:i + 1], valor, quando, estado)["estado"]
        novo = reproduzir_sombra(pontos)
        assert novo["eventos"] == estado["eventos"]
        assert novo["modo_final"] == estado["modo"]


def test_pbo_recusa_exponencial_e_responde_o_real():
    real = {f"v{i}": [((i * 7 + j * 3) % 11) - 5.0 for j in range(12)]
            for i in range(20)}
    assert pbo_simplificado(real)["combinacoes"] == 924
    dois_anos = {f"v{i}": [1.0] * 24 for i in range(20)}
    r = pbo_simplificado(dois_anos)
    assert r["pbo_pct"] is None and "REFUSED" in r["leitura"]
    assert r["combinacoes"] == 2_704_156  # named, not hidden


def test_monte_carlo_teto_e_parametro_invalido():
    assert monte_carlo_trades([0.01, -0.005] * 20,
                               simulacoes=50)["simulacoes"] == 50
    r = monte_carlo_trades([0.01] * 5000, simulacoes=2000)
    assert r["resultado"] is None and "REFUSED" in r["leitura"]
    for invalido in (0, -5):
        with pytest.raises(ValueError):
            monte_carlo_trades([0.01] * 40, simulacoes=invalido)


def test_walk_forward_passo_negativo_recusado_pelo_nome():
    from simulador.data import gerar_dados_sinteticos
    series = gerar_dados_sinteticos(["bitcoin"], dias=121)
    with pytest.raises(ValueError, match="passo"):
        walk_forward_rolante(series, passo_dias=-1)


def test_folds_teto_declarado():
    trades = [{"dia_entrada": i, "dia_saida": i + 3} for i in range(40)]
    assert len(folds_purgados(trades, num_folds=4)) == 4
    with pytest.raises(ValueError, match="ceiling"):
        folds_purgados(trades, num_folds=100_000)
    with pytest.raises(ValueError, match="ceiling"):
        folds_purgados(trades, num_folds=41)


class _Resp:
    def __init__(self, status=200, content=b"", json=None):
        self.status_code, self.content, self._json = status, content, json

    def json(self):
        return self._json


AGORA = datetime(2026, 12, 18, tzinfo=timezone.utc)


def _zip_com(texto):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("x.csv", texto)
    return buf.getvalue()


def test_zip_bomba_recusado_antes_de_descomprimir(monkeypatch):
    monkeypatch.setattr(funding_liquidado,
                        "MAX_ZIP_DESCOMPRIMIDO_BYTES", 1024)
    bomba = _zip_com("calc_time,funding_interval_hours,"
                     "last_funding_rate\n" + "0" * 200_000)
    assert len(bomba) < 4096  # tiny outside, huge inside
    with pytest.raises(ValueError, match="refusing before"):
        funding_liquidado.buscar_binance_oficial_mes(
            2026, 11, AGORA, get=lambda url, timeout=None: _Resp(content=bomba))


def test_zip_real_continua_identico():
    real = _zip_com("calc_time,funding_interval_hours,last_funding_rate\n"
                    "1793491200003,8,0.0001\n")
    linhas = funding_liquidado.buscar_binance_oficial_mes(
        2026, 11, AGORA, get=lambda url, timeout=None: _Resp(content=real))
    assert len(linhas) == 4
    assert linhas[0]["liquidacao_em"] == "2026-11-01T00:00:00+00:00"
    with pytest.raises(ValueError, match="ceiling"):
        funding_liquidado.buscar_binance_oficial_mes(
            2026, 11, AGORA,
            get=lambda url, timeout=None: _Resp(
                content=b"x" * (funding_liquidado.MAX_ZIP_BYTES + 1)))


def test_historico_api_absurdo_recusado_inteiro():
    def get(url, params=None, timeout=None):
        return _Resp(json={"data": [{}] * 20_000})
    with pytest.raises(ValueError, match="ceiling"):
        funding_liquidado.buscar_okx_liquidado(AGORA, get=get)


def test_estado_aninhado_cai_para_o_backup(tmp_path):
    alvo = tmp_path / "estado.json"
    alvo.write_text('{"caixa_usd": 1, "ciclos": 9, "x": '
                    + "[" * 50_000 + "]" * 50_000 + "}")
    (tmp_path / "estado.json.bak1").write_text(
        json.dumps({"caixa_usd": 123.0, "ciclos": 8}))
    dados, origem = carregar_com_recuperacao(
        alvo, chaves_obrigatorias=("caixa_usd", "ciclos"))
    assert (dados["ciclos"], origem) == (8, "bak1")


def test_estado_gigante_e_ilegivel_nao_carteira_nova(tmp_path, monkeypatch):
    monkeypatch.setattr(estado_atomico, "MAX_ESTADO_BYTES", 1024)
    alvo = tmp_path / "estado.json"
    alvo.write_text(json.dumps({"caixa_usd": 1, "ciclos": 1,
                                "lixo": "a" * 5000}))
    with pytest.raises(EstadoIlegivel, match="teto declarado"):
        carregar_com_recuperacao(alvo)


def test_snapshot_teto_e_aninhamento(tmp_path, monkeypatch):
    real = Path(__file__).resolve().parent.parent / \
        "data/recorded/binance-20coins-121d-2026-12-15.json"
    assert len(dados_mod.carregar_snapshot(real)) == 20
    monkeypatch.setattr(dados_mod, "MAX_SNAPSHOT_BYTES", 1024)
    with pytest.raises(ValueError, match="ceiling"):
        dados_mod.carregar_snapshot(real)
    monkeypatch.setattr(dados_mod, "MAX_SNAPSHOT_BYTES", 64 * 1024 * 1024)
    fundo = tmp_path / "fundo.json"
    fundo.write_text('{"series": ' + "[" * 50_000 + "]" * 50_000 + "}")
    with pytest.raises(ValueError, match="nested"):
        dados_mod.carregar_snapshot(fundo)


def test_redact_sem_redos_nos_payloads_medidos():
    from simulador.credential_guard import redact
    payloads = ["x-" + "-" * 200_000 + "!",
                ("x-" + "a" * 50 + " ") * 4000,
                '"secret": "' + "a" * 200_000,
                "Authorization:" + " " * 200_000 + "!",
                ("x-" + "a" * 100 + "apike ") * 2000,
                "token=&" * 30_000]
    t0 = time.perf_counter()
    for p in payloads:
        redact(p)
    assert time.perf_counter() - t0 < 10.0  # loose: catches exponential
