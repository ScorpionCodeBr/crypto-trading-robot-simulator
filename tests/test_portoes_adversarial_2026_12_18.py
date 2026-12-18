"""Gate judges vs corrupt records (2026-12-18 adversarial hunt).

On the base, all-NaN evidence APPROVED P1, P2 and a thesis swap (NaN
loses every comparison, and every check was "block if comparison"),
a NaN funding rate permitted a short, sells without buys counted as
closed trades, and an infinite wallet beat both rulers at drawdown
0. No threshold, criterion or valid-input reading changes here:
corrupt is a named refusal or no verdict, never an approval.
Synthetic records only; fictitious money.
"""
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from simulador.portao import (ITENS_P0, avaliar_p1, avaliar_p2,
                              avaliar_portao, shorts_novos_permitidos,
                              troca_de_tese_permitida)

NAN, INF = float("nan"), float("inf")
PERIODO = {"retorno_pct": 5.0, "buy_and_hold_pct": 2.0, "dca_pct": 3.0,
           "drawdown_max_pct": 10.0, "sharpe": 0.8,
           "walk_forward_diferenca_pp": -4.0}
P1_OK = {"dias_ao_vivo": 30, "trades_fechados": 30,
         "periodos_backtest": [dict(PERIODO), dict(PERIODO)],
         "ao_vivo": {"retorno_pct": 4.0, "buy_and_hold_pct": 1.0,
                     "dca_pct": 2.0, "drawdown_max_pct": 8.0,
                     "pior_dia_pct": -3.0, "governador_atuou": False}}
P2_OK = {"dias_testnet": 14, "falhas_execucao_nao_explicadas": 0,
         "replica_simulador": True, "perda_diaria_excedida": False,
         "kill_switch_testado": True}
T0 = datetime(2027, 1, 1, tzinfo=timezone.utc)


def _troca(**m):
    base = {"p0_aprovado": True, "trades_fechados_tese_atual": 30,
            "dias_comparacao": 14, "retorno_atual_pct": -1.0,
            "retorno_candidata_pct": 2.0,
            "candidata_periodos_backtest_positivos": 2,
            "versao_atual": "controle-v2", "versao_candidata": "controle-v3"}
    return troca_de_tese_permitida(**{**base, **m})


def test_nan_nunca_aprova_p1_p2_nem_troca():
    per = {k: NAN for k in PERIODO}
    ev = {"dias_ao_vivo": NAN, "trades_fechados": NAN,
          "periodos_backtest": [per, per],
          "ao_vivo": {k: NAN for k in P1_OK["ao_vivo"]}}
    assert avaliar_p1(ev, True).aprovado is False  # base: True, no blocks
    assert avaliar_p2(dict(P2_OK, dias_testnet=NAN,
                           falhas_execucao_nao_explicadas=NAN),
                      True).aprovado is False
    r = _troca(trades_fechados_tese_atual=NAN, dias_comparacao=NAN,
               retorno_atual_pct=NAN, retorno_candidata_pct=NAN,
               candidata_periodos_backtest_positivos=NAN)
    assert r.aprovado is False and any("corrupt" in b for b in r.bloqueios)


@pytest.mark.parametrize("lixo", [INF, -INF, True, "30", None, [], {}])
def test_lixo_numerico_bloqueia_sem_crash(lixo):
    assert avaliar_p1(dict(P1_OK, dias_ao_vivo=lixo), True).aprovado is False
    assert avaliar_p2(dict(P2_OK, falhas_execucao_nao_explicadas=lixo),
                      True).aprovado is False
    assert _troca(retorno_candidata_pct=lixo).aprovado is False


def test_p2_falhas_ausentes_ou_negativas_nao_sao_zero():
    sem = {k: v for k, v in P2_OK.items()
           if k != "falhas_execucao_nao_explicadas"}
    assert avaliar_p2(sem, True).aprovado is False  # base: approved
    assert avaliar_p2(dict(P2_OK, falhas_execucao_nao_explicadas=-5),
                      True).aprovado is False


def test_janela_registrada_duplicada_e_drawdown_negativo():
    per = dict(PERIODO, janela="2026-01-01..2026-04-01")
    r = avaliar_p1(dict(P1_OK, periodos_backtest=[per, dict(per)]), True)
    assert r.aprovado is False and any("overlap" in b for b in r.bloqueios)
    disjuntos = [per, dict(PERIODO, janela="2026-04-02..2026-08-01")]
    assert avaliar_p1(dict(P1_OK, periodos_backtest=disjuntos),
                      True).aprovado is True
    vivo = dict(P1_OK["ao_vivo"], drawdown_max_pct=-5.0)
    assert avaliar_p1(dict(P1_OK, ao_vivo=vivo), True).aprovado is False


def test_flags_estritos_e_input_valido_identico():
    # "false" is truthy; it opened P1 and authorised real money.
    assert avaliar_p1(P1_OK, "false").aprovado is False
    assert avaliar_p2(P2_OK, 1).aprovado is False
    p0 = {k: True for k in ITENS_P0}
    assert avaliar_portao(p0, P1_OK, P2_OK,
                          decisao_expressa_dono="false"
                          )["dinheiro_real_autorizado"] is False
    # Guard: every valid reading is exactly the old one.
    assert avaliar_p1(P1_OK, True).aprovado is True
    assert avaliar_p2(P2_OK, True).aprovado is True
    assert _troca().aprovado is True and _troca().bloqueios == []
    assert _troca(dias_comparacao=3).aprovado is False
    assert avaliar_portao(p0, P1_OK, P2_OK, decisao_expressa_dono=True
                          )["dinheiro_real_autorizado"] is True


def test_short_so_com_bool_e_taxa_finita():
    assert shorts_novos_permitidos(True, {"bitcoin": 0.0001}, "bitcoin")
    assert shorts_novos_permitidos(True, {"bitcoin": 0.0}, "bitcoin")
    for verificado, taxas in (("false", {"bitcoin": 0.0001}),
                              (True, {"bitcoin": NAN}),
                              (True, {"bitcoin": INF}),
                              (True, {"bitcoin": "0.0001"}),
                              (True, {"bitcoin": True}),
                              (False, {"bitcoin": 0.0001})):
        assert shorts_novos_permitidos(verificado, taxas, "bitcoin") is False


def test_regime_corrompido_e_incompleto_e_teto_nao_reabre():
    from simulador.regime_p1 import (blocos_candidatos, classificar_regime,
                                     selecionar_bloco)
    for lixo in (NAN, INF, True, "5", None):
        assert classificar_regime(lixo) == "incompleto"
    assert classificar_regime(0.0) == "nao_queda"
    b = blocos_candidatos()
    assert selecionar_bloco([(b[0], INF), (b[1], -1.0)]) is None
    with pytest.raises(ValueError):
        selecionar_bloco([(b[0], 5.0)], max_blocos=-1)
    with pytest.raises(ValueError):
        blocos_candidatos(fechamentos=True)


# --- P1 collector -------------------------------------------------------

INICIO = datetime(2026, 12, 15, 19, 16, 22, tzinfo=timezone.utc)


def _escrever(base: Path, evolucao, historico=()):
    base.mkdir(parents=True, exist_ok=True)
    (base / "evolucao.csv").write_text(
        "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
        "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n"
        + "".join(f"{t.isoformat()},0,{v},0,,0,0,0\n" for t, v in evolucao))
    (base / "historico.csv").write_text(
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd,"
        "fonte_preco\n"
        + "".join(f"{t.isoformat()},bitcoin,{a},1,50,{m},0,{v},x\n"
                  for t, a, m, v in historico))
    return base / "evolucao.csv", base / "historico.csv"


def test_p1_nan_conflito_e_retry_exato(tmp_path):
    from simulador.evidencia_p1 import coletar_tese
    a, b = INICIO + timedelta(hours=1), INICIO + timedelta(days=2)
    evo, hist = _escrever(tmp_path / "n", [(a, 10000.0), (b, "nan")])
    with pytest.raises(ValueError, match="non-finite"):
        coletar_tese(evo, hist)
    # Conflicting duplicate final cycle: sort used to keep the larger.
    evo, hist = _escrever(tmp_path / "c",
                          [(a, 10000.0), (b, 9000.0), (b, 12000.0)])
    with pytest.raises(ValueError, match="conflicting"):
        coletar_tese(evo, hist)
    venda = (b, "venda", "sinal", 400)
    evo, hist = _escrever(tmp_path / "r", [(a, 10000.0), (b, 10100.0),
                                           (b, 10100.0)],
                          [venda, venda, venda])
    r = coletar_tese(evo, hist)
    assert r["trades_fechados"] == 1 and r["ciclos_na_amostra"] == 2
    evo, hist = _escrever(tmp_path / "v", [(a, 10000.0), (b, 10100.0)],
                          [(b, "venda", "sinal", "inf")])
    with pytest.raises(ValueError, match="non-finite"):
        coletar_tese(evo, hist)


def test_p1_regua_em_outra_janela_e_evidencia_ausente(tmp_path):
    from simulador.evidencia_p1 import coletar_evidencia_p1
    a, fim = INICIO + timedelta(hours=1), INICIO + timedelta(days=31)
    _escrever(tmp_path, [(a, 10000.0), (fim, 10200.0)])
    # Buy-and-hold missing the first 10 days: -1% over ITS window used
    # to be beaten "in the same period".
    _escrever(tmp_path / "sleeves" / "buy_and_hold",
              [(INICIO + timedelta(days=10), 10000.0), (fim, 9900.0)])
    _escrever(tmp_path / "sleeves" / "dca", [(a, 10000.0), (fim, 10050.0)])
    r = coletar_evidencia_p1(tmp_path)
    assert r["reguas"]["buy_and_hold"]["retorno_pct"] == -1.0  # reported
    assert any("beat buy-and-hold" in b
               for b in r["avaliacao_controle"]["bloqueios"])


# --- P2 / funding --------------------------------------------------------

EP = "https://testnet.binance.vision"


def _p2(tmp_path, registros, bruto=None):
    from simulador.evidencia_p2 import coletar_evidencia_p2
    p = tmp_path / "registro.jsonl"
    p.write_text(bruto if bruto is not None
                 else "\n".join(json.dumps(r) for r in registros))
    return coletar_evidencia_p2(p, p1_aprovado=True)


def _reg(tipo, quando=T0, **m):
    return {"quando": quando.isoformat(), "ambiente": "testnet",
            "endpoint": EP, "tipo": tipo, **m}


def _p2_base():
    return ([_reg("ciclo", T0 + timedelta(days=d)) for d in range(15)]
            # One loss row per 24h period (2026-12-18 scoping).
            + [_reg("perda_diaria", T0 + timedelta(days=d + 1),
                    perda_pct=-2.0) for d in range(14)]
            + [_reg("execucao", resultado="ok", diverge_do_simulador=False),
               _reg("kill_switch_teste", ok=True)])


def test_p2_nan_sem_divergencia_e_sem_timestamp(tmp_path):
    assert _p2(tmp_path, _p2_base())["avaliacao"]["aprovado"] is True
    linhas = "\n".join(json.dumps(r) for r in _p2_base())
    with pytest.raises(ValueError, match="perda_pct"):
        _p2(tmp_path, [], bruto=linhas.replace("-2.0", "NaN"))
    regs = _p2_base()
    del regs[-2]["diverge_do_simulador"]  # never said: was replica True
    r = _p2(tmp_path, regs)
    assert r["evidencias"]["replica_simulador"] is None
    assert r["avaliacao"]["aprovado"] is False
    regs = _p2_base()
    del regs[-1]["quando"]
    with pytest.raises(ValueError, match="timestamp"):
        _p2(tmp_path, regs)
    with pytest.raises(ValueError, match="not an object"):
        _p2(tmp_path, [], bruto="[1, 2]")


def test_funding_conflito_fonte_inventada_e_retry(tmp_path):
    from simulador.evidencia_funding import coletar_evidencia_funding
    ciclos = [(T0 + timedelta(hours=h)).isoformat() for h in range(3)]
    moedas = ("bitcoin", "ethereum", "binancecoin", "solana")

    def montar(pasta, extra=(), fonte="okx"):
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "evolucao.csv").write_text(
            "quando,valor_total_usd\n" + "".join(f"{c},10000\n" for c in ciclos))
        (pasta / "historico.csv").write_text("quando,moeda,acao,motivo\n")
        with (pasta / "funding_observacoes.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["quando", "moeda", "taxa_8h", "fonte", "status"])
            for c in ciclos:
                for m in moedas:
                    w.writerow([c, m, "0.0001", fonte, "ok"])
            w.writerows(extra)
        return coletar_evidencia_funding(pasta)["ciclos_na_sequencia"]

    assert montar(tmp_path / "ok") == 3
    retry = [(ciclos[-1], "bitcoin", "0.0001", "okx", "ok")]
    assert montar(tmp_path / "retry", retry) == 3  # exact retry stays ok
    conflito = [(ciclos[-1], "bitcoin", "", "", "indisponivel")]
    assert montar(tmp_path / "conf", conflito) == 0  # base: ok row won
    assert montar(tmp_path / "inv", fonte="inventada") == 0


# --- tournament ----------------------------------------------------------

CAMPOS_H = ["quando", "moeda", "acao", "preco", "score", "motivo",
            "taxas_usd", "valor_usd", "fonte_preco"]
CAMPOS_E = ["quando", "caixa_usd", "valor_total_usd", "retorno_pct",
            "posicoes", "trades_total", "taxas_acumuladas_usd",
            "funding_acumulado_usd"]


def _csv(caminho, campos, linhas):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for linha in linhas:
            w.writerow({c: linha.get(c, "") for c in campos})


def _trade(t, moeda="bitcoin", acao="compra", preco=100.0, valor=400.0,
           taxas=0.6):
    return {"quando": t.isoformat(), "moeda": moeda, "acao": acao,
            "preco": preco, "score": 0.0, "motivo": "teste",
            "taxas_usd": taxas, "valor_usd": valor}


def _torneio(state, evolucao, historico=(), fita=None, posicoes=None):
    fim = T0 + timedelta(days=31)
    _csv(state / "sleeves" / "buy_and_hold" / "historico.csv", CAMPOS_H,
         [{"quando": t.isoformat(), "moeda": "bitcoin", "acao": "parado",
           "preco": p, "motivo": "holding"}
          for t, p in (fita or [(T0, 100.0), (fim, 90.0)])])
    pasta = state / "sleeves" / "rompimento_donchian"
    nascimento = {"quando": T0.isoformat(), "moeda": "", "acao": "parado",
                  "preco": 0.0, "motivo": "sleeve born: rompimento-v1",
                  "taxas_usd": 0.0, "valor_usd": 0.0}
    _csv(pasta / "historico.csv", CAMPOS_H, [nascimento, *historico])
    _csv(pasta / "evolucao.csv", CAMPOS_E,
         [{"quando": t.isoformat(), "valor_total_usd": v}
          for t, v in evolucao])
    (pasta / "estado.json").write_text(json.dumps(
        {"caixa_usd": 10000.0, "posicoes": posicoes or {}}))
    from simulador.julgamento_torneio import coletar_julgamento
    return coletar_julgamento(state)["teses"]["rompimento_donchian"]


def _quinze_fechados():
    linhas = []
    for i in range(15):
        t = T0 + timedelta(days=1, hours=2 * i)
        linhas += [_trade(t, f"moeda{i}", "compra"),
                   _trade(t + timedelta(hours=1), f"moeda{i}", "venda",
                          valor=399.4)]
    return linhas


def test_venda_sem_compra_e_compra_lixo_nao_sao_amostra():
    from simulador.julgamento_torneio import contar_fechados_e_eventos
    vendas = [_trade(T0 + timedelta(hours=i), acao="venda")
              for i in range(20)]
    r = contar_fechados_e_eventos(vendas, "rompimento_donchian")
    assert r == {"fechados": 0, "eventos": 0, "ciclos_com_trade": 0}
    lixo = [_trade(T0 + timedelta(hours=i), valor=v)
            for i, v in enumerate((0, -400, "nan", "inf"))]
    assert contar_fechados_e_eventos(lixo, "dca_queda")["eventos"] == 0
    # Exact retry of one round trip is one close; shuffled file order
    # still replays buy before sell.
    par = [_trade(T0), _trade(T0 + timedelta(hours=1), acao="venda",
                              valor=399.4)]
    assert contar_fechados_e_eventos(par + par, "x")["fechados"] == 1
    assert contar_fechados_e_eventos(par[::-1], "x")["fechados"] == 1


def test_torneio_infinito_fita_nan_e_fim_fora_da_fita(tmp_path):
    fim = T0 + timedelta(days=31)
    t = _torneio(tmp_path / "i", [(T0, 10000.0), (fim, "inf")],
                 _quinze_fechados())
    assert t["veredito"] == "indisponivel"  # base: elegivel, DD 0
    with pytest.raises(ValueError, match="non-finite"):
        _torneio(tmp_path / "n", [(T0, 10000.0), (fim, 10200.0)],
                 fita=[(T0, 100.0), (fim, "nan")])
    # Thesis runs 10 days past the tape: rulers would be truncated.
    t = _torneio(tmp_path / "f",
                 [(T0, 10000.0), (fim + timedelta(days=10), 10200.0)],
                 _quinze_fechados())
    assert t["veredito"] == "indisponivel" and t["bloqueios"]
    t = _torneio(tmp_path / "q", [(T0, 10000.0), (fim, 10200.0)],
                 posicoes={"bitcoin": {"qtd": "4"}})
    assert t["veredito"] == "indisponivel"


def test_torneio_evolucao_embaralhada_nao_esconde_drawdown(tmp_path):
    fim = T0 + timedelta(days=31)
    # True path 10000 -> 12000 -> 9000 -> 10200 is a 25% drawdown;
    # file order used to read 15% and pass the 20% cap.
    t = _torneio(tmp_path, [(T0, 10000.0), (T0 + timedelta(days=20), 9000.0),
                            (T0 + timedelta(days=10), 12000.0),
                            (fim, 10200.0)], _quinze_fechados())
    assert t["drawdown_max_pct"] == 25.0
    assert t["veredito"] == "nao_elegivel_apos_o_piso"
    ok = _torneio(tmp_path / "ok", [(T0, 10000.0), (fim, 10200.0)],
                  _quinze_fechados())
    assert ok["veredito"] == "elegivel_para_consideracao"  # valid unchanged
