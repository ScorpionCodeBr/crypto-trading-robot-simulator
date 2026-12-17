"""Settled-funding ledger, deadlock fix and re-measurement (P0.3).

Synthetic fixtures only, no network: HTTP is injected. Expected
values are hand-counted (4 coins x 3 settlements = 12 rows per
complete day; US$ 800 notional x 0.01% = US$ 0.08).
"""
import csv
import io
import zipfile
from datetime import datetime, timezone

import pytest

from simulador.evidencia_funding import coletar_evidencia_funding
from simulador.funding_liquidado import (
    MOEDAS, buscar_binance_oficial_mes, buscar_okx_liquidado,
    calcular_correcoes, dias_completos, ler_liquidado,
    mesclar_liquidado, registrar_observacoes)

AGORA = datetime(2026, 12, 17, 15, 0, tzinfo=timezone.utc)


class _Resp:
    def __init__(self, status=200, json=None, content=b""):
        self.status_code, self._json, self.content = status, json, content

    def json(self):
        return self._json


def _linha(dia, hora, moeda, taxa=0.0001, fonte="okx"):
    return {"liquidacao_em": f"2026-12-{dia:02d}T{hora:02d}:00:00+00:00",
            "moeda": moeda, "simbolo": "X", "taxa_8h": repr(taxa),
            "intervalo_horas": "8", "fonte": fonte,
            "tipo": "proxy", "coletado_em": AGORA.isoformat(),
            "coleta": "backfill"}


def test_dia_completo_exige_4_moedas_x_3_liquidacoes():
    linhas = [_linha(d, h, m) for d in (14, 15, 16)
              for h in (0, 8, 16) for m in MOEDAS]
    r = dias_completos(linhas, "okx")
    assert r == {"dias_completos_total": 3,
                 "dias_completos_consecutivos": 3,
                 "ultimo_dia_completo": "2026-12-16"}
    # One settlement of one coin missing: that day is not complete
    # and the streak ending at the latest complete day is 1.
    linhas.remove(_linha(15, 8, "solana"))
    r = dias_completos(linhas, "okx")
    assert r["dias_completos_total"] == 2
    assert r["dias_completos_consecutivos"] == 1


def test_merge_idempotente_e_conflito_nao_reescreve(tmp_path):
    caminho = tmp_path / "l.csv"
    a = [_linha(16, 0, "bitcoin", 0.0001)]
    assert mesclar_liquidado(caminho, a)["inseridas"] == 1
    assert mesclar_liquidado(caminho, a)["inseridas"] == 0
    r = mesclar_liquidado(caminho, [_linha(16, 0, "bitcoin", 0.0002)])
    assert r["conflitos"] == 1 and r["inseridas"] == 0
    assert ler_liquidado(caminho)[0]["taxa_8h"] == "0.0001"


def test_okx_liquidado_validado_e_rotulado_proxy():
    def get(url, params=None, timeout=None):
        inst = params["instId"]
        return _Resp(json={"data": [{
            "instId": inst, "fundingTime": "1797494400000",
            "realizedRate": "0.0000611524511558"}]})
    linhas = buscar_okx_liquidado(AGORA, "backfill", get=get)
    assert len(linhas) == 4
    assert {r["tipo"] for r in linhas} == {"proxy"}
    assert {r["coleta"] for r in linhas} == {"backfill"}
    assert linhas[0]["liquidacao_em"].endswith("T08:00:00+00:00")

    def get_ruim(url, params=None, timeout=None):
        return _Resp(json={"data": [{
            "instId": params["instId"], "fundingTime": "1797494400000",
            "realizedRate": "0.5"}]})  # 50%/8h: garbage, refused
    with pytest.raises(ValueError):
        buscar_okx_liquidado(AGORA, get=get_ruim)


def test_binance_oficial_mes_e_404_do_mes_corrente():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        # 2026-11-01T00:00Z + 3ms jitter, as in the real archive
        z.writestr("x.csv", "calc_time,funding_interval_hours,"
                            "last_funding_rate\n1793491200003,8,0.0001\n")

    def get(url, timeout=None):
        return _Resp(content=buf.getvalue())
    linhas = buscar_binance_oficial_mes(2026, 11, AGORA, get=get)
    assert len(linhas) == 4
    assert {r["tipo"] for r in linhas} == {"oficial"}
    assert linhas[0]["liquidacao_em"] == "2026-11-01T00:00:00+00:00"
    assert buscar_binance_oficial_mes(
        2026, 12, AGORA, get=lambda url, timeout=None: _Resp(404)) == []


def _historico():
    base = {"preco": "100.0", "score": "0.0", "taxas_usd": "0.0",
            "valor_usd": "0.0"}
    return [
        {**base, "quando": "2026-12-10T07:00:00+00:00",
         "moeda": "bitcoin", "acao": "funding",
         "motivo": "Funding not calculated this cycle"},
        {**base, "quando": "2026-12-10T07:00:00+00:00",
         "moeda": "bitcoin", "acao": "parado", "motivo": "short open"},
        {**base, "quando": "2026-12-16T21:00:00+00:00",
         "moeda": "bitcoin", "acao": "funding",
         "motivo": "short funding received; source: okx (proxy)"},
    ]


def test_correcao_so_antes_do_corte_idempotente_e_a_mão():
    # Short of 8 coins at US$ 100 = US$ 800; +0.01%/8h settled
    # before the hourly accrual => the short receives US$ 0.08.
    # The settlement after the cut is already accrued hourly and
    # must never be corrected again.
    liquidado = [_linha(10, 8, "bitcoin", 0.0001),
                 _linha(17, 0, "bitcoin", 0.0001),
                 _linha(10, 8, "bitcoin", 0.0001, fonte="binance_vision")]
    pos = {"bitcoin": {"qtd": -8.0, "preco_medio": 100.0}}
    d, r = calcular_correcoes(_historico(), pos, liquidado,
                              "2026-12-17T15:00:00+00:00")
    assert r["correcoes"] == 1 and d[0]["valor_usd"] == 0.08
    assert "settlement 2026-12-10T08:00:00+00:00;" in d[0]["motivo"]
    assert "proxy" in d[0]["motivo"]
    d2, r2 = calcular_correcoes(
        _historico() + [{k: str(v) for k, v in d[0].items()}], pos,
        liquidado, "2026-12-17T16:00:00+00:00")
    assert d2 == [] and r2["correcoes"] == 0


def test_correcao_sem_qtd_conhecida_e_pulada_e_contada():
    d, r = calcular_correcoes(_historico(), {},
                              [_linha(10, 8, "bitcoin")],
                              "2026-12-17T15:00:00+00:00")
    assert d == [] and r["sem_qtd"] == 1


def test_observacoes_quebram_deadlock_sem_short(tmp_path):
    # 8 days of hourly cycles with NO open short (empty funding
    # history): the old rule froze at 0 forever; observations of
    # all four coins every cycle complete the live clock.
    ciclos = [f"2026-12-{1 + h // 24:02d}T{h % 24:02d}:00:00+00:00"
              for h in range(193)]  # Dec 1 00:00 .. Dec 9 00:00
    with (tmp_path / "evolucao.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["quando"])
        w.writerows([c] for c in ciclos)
    (tmp_path / "historico.csv").write_text(
        "quando,moeda,acao,motivo\n", encoding="utf-8")
    rates = {m: 0.0001 for m in MOEDAS}
    for c in ciclos:
        registrar_observacoes(tmp_path / "funding_observacoes.csv", c,
                              rates, {m: "okx" for m in MOEDAS})
    r = coletar_evidencia_funding(tmp_path)
    assert r["dias_consecutivos"] == 8 and r["elegivel_7_dias"] is True
    assert r["funding_verificado_alterado"] is False  # never flips itself


def test_ciclo_faltando_uma_moeda_nao_cobre(tmp_path):
    ciclos = [f"2026-12-01T{h:02d}:00:00+00:00" for h in range(10)]
    with (tmp_path / "evolucao.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["quando"])
        w.writerows([c] for c in ciclos)
    (tmp_path / "historico.csv").write_text(
        "quando,moeda,acao,motivo\n", encoding="utf-8")
    for c in ciclos:
        rates = {m: 0.0001 for m in MOEDAS}
        if c == ciclos[-2]:
            del rates["solana"]  # one coin missing: not covered
        registrar_observacoes(tmp_path / "funding_observacoes.csv", c,
                              rates, {m: "okx" for m in rates})
    r = coletar_evidencia_funding(tmp_path)
    assert r["ciclos_na_sequencia"] == 1
    # The missing rate was recorded, not skipped.
    texto = (tmp_path / "funding_observacoes.csv").read_text()
    assert "indisponivel" in texto


def test_backfill_nao_avanca_relogio_ao_vivo(tmp_path):
    # 32 complete settled days in the ledger, one live cycle: data
    # coverage is reported, the live clock stays at 0 whole days.
    linhas = [_linha(d, h, m) for d in range(1, 17)
              for h in (0, 8, 16) for m in MOEDAS]
    mesclar_liquidado(tmp_path / "funding_liquidado.csv", linhas)
    (tmp_path / "evolucao.csv").write_text(
        "quando\n2026-12-17T14:00:00+00:00\n", encoding="utf-8")
    (tmp_path / "historico.csv").write_text(
        "quando,moeda,acao,motivo\n"
        "2026-12-17T14:00:00+00:00,bitcoin,funding,"
        "short funding received; source: okx (proxy)\n",
        encoding="utf-8")
    r = coletar_evidencia_funding(tmp_path)
    assert r["liquidado_okx_proxy"]["dias_completos_consecutivos"] == 16
    assert r["dias_consecutivos"] == 0 and r["elegivel_7_dias"] is False
