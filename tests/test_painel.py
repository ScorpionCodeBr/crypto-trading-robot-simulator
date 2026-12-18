"""Unified panel on synthetic state: exact fees, labels, no mutation."""
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pytest

from simulador.painel import (_mesma_janela, coletar_painel, formatar,
                              main, resumir_modelo)

AGORA = datetime(2026, 12, 17, 16, 0, tzinfo=timezone.utc)


def _modelo(pasta: Path, estado, evolucao, historico):
    pasta.mkdir(parents=True)
    (pasta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")
    (pasta / "evolucao.csv").write_text(
        "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
        "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n"
        + "\n".join(evolucao) + "\n", encoding="utf-8")
    (pasta / "historico.csv").write_text(
        "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd,fonte_preco\n"
        + "\n".join(historico) + "\n", encoding="utf-8")


def _estado(tmp_path):
    state = tmp_path / "state"
    _modelo(state,
            {"caixa_usd": 9000.0, "ciclos": 3, "trades": 2,
             "funding_acumulado_usd": 0.5,
             "posicoes": {"bitcoin": {"qtd": 0.02, "preco_medio": 50000},
                          "ethereum": {"qtd": -0.5, "preco_medio": 2000,
                                       "tipo": "short"}}},
            ["2026-12-17T13:00:00+00:00,9000,10000,0,,2,3.0,0.5",
             "2026-12-17T14:00:00+00:00,9000,9500,-5,,2,3.0,0.5",
             "2026-12-17T15:00:00+00:00,9000,9900,-1,,2,3.0,0.5"],
            ["2026-12-17T15:00:00+00:00,bitcoin,parado,50000,50,x,0,0,fonte",
             "2026-12-17T15:00:00+00:00,ethereum,parado,2000,50,x,0,0,fonte",
             # historical settlement price: must NOT be used to close
             "2026-12-17T15:00:00+00:00,ethereum,funding_correcao,9999,0,x,0,0,fonte"])
    # pre-P0.5 residue shape: positions, zero trades, zero fees
    _modelo(state / "sleeves" / "reversao",
            {"caixa_usd": 2000.0, "ciclos": 3, "trades": 0,
             "funding_acumulado_usd": 0.0,
             "posicoes": {"bitcoin": {"qtd": 0.16, "preco_medio": 50000}}},
            ["2026-12-17T15:00:00+00:00,2000,10000,0,,0,0.0,0.0"],
            ["2026-12-17T15:00:00+00:00,bitcoin,parado,50000,50,x,0,0,fonte"])
    return state


def test_total_first_exact_fees_drawdown_and_labels(tmp_path):
    p = coletar_painel(_estado(tmp_path), agora=AGORA)
    assert p["valor_total_usd"] == 19900.0
    assert p["capital_inicial_total_usd"] == 20000.0
    c = p["modelos"][0]
    # long 0.02x50000=1000 x0.15% = 1.50 ; short 0.5x2000=1000 x0.10% = 1.00
    assert c["taxa_fechamento_usd"] == 2.50
    assert c["taxas_pagas_usd"] == 3.0 and c["drawdown_max_pct"] == 5.0
    assert c["shorts_abertos"] == 1 and p["marca_pnl_short"]
    assert "pré-P0.5" in p["modelos"][1]["avisos"][0]
    assert p["saude"]["idade_ultimo_ciclo_horas"] == 1.0
    assert not p["saude"]["ciclo_atrasado"]
    texto = formatar(p)
    assert texto.startswith("VALOR TOTAL (fictício): US$ 19,900.00")
    assert "NÃO são comparáveis" in texto
    assert "promessa de lucro" in texto


def test_missing_price_is_unknown_never_zero(tmp_path):
    state = _estado(tmp_path)
    h = state / "historico.csv"
    h.write_text("\n".join(l for l in h.read_text().splitlines()
                           if "ethereum,parado" not in l) + "\n")
    p = coletar_painel(state, agora=AGORA)
    assert p["modelos"][0]["taxa_fechamento_usd"] is None
    assert p["taxa_fechamento_total_usd"] is None
    assert "n/d" in formatar(p)


def test_stale_cycle_and_no_mutation(tmp_path):
    state = _estado(tmp_path)
    antes = {str(f): hashlib.sha256(f.read_bytes()).hexdigest()
             for f in sorted(state.rglob("*")) if f.is_file()}
    p = coletar_painel(state, agora=datetime(2026, 12, 18, 16, 0,
                                             tzinfo=timezone.utc))
    assert p["saude"]["ciclo_atrasado"] and "ATRASADO" in formatar(p)
    depois = {str(f): hashlib.sha256(f.read_bytes()).hexdigest()
              for f in sorted(state.rglob("*")) if f.is_file()}
    assert antes == depois


# --- 2026-12-18 hidden-client front: common tape, absurd numbers,
# human language, same window only (synthetic state throughout) ---

_T_ENTRADA = "2026-12-16T15:00:00+00:00"
_T_CICLO = "2026-12-17T15:00:00+00:00"
_T_FUTURO = "2026-12-17T16:00:00+00:00"


def _vazio(pasta, evolucao, historico):
    _modelo(pasta, {"caixa_usd": 10000.0, "ciclos": 1, "trades": 0,
                    "funding_acumulado_usd": 0.0, "posicoes": {}},
            evolucao, historico)


def _estado_torneio(tmp_path, fita=(40000, 40000), proprio_no_ciclo=None):
    """A tournament shape: entry price in its own history, then
    empty-coin 'parado' rows; rulers record the cycle price."""
    state = tmp_path / "state"
    _vazio(state, [f"{_T_CICLO},10000,10000,0,,0,0.0,0.0"],
           [f"{_T_CICLO},,parado,0.0,0,x,0,0,sem_serie"])
    historico = [f"{_T_ENTRADA},bitcoin,compra,50000,50,x,1.5,1000,fonte",
                 f"{_T_CICLO},,parado,0.0,0,x,0,0,sem_serie"]
    if proprio_no_ciclo:
        historico.append(
            f"{_T_CICLO},bitcoin,parado,{proprio_no_ciclo},50,x,0,0,fonte")
    _modelo(state / "sleeves" / "rsi_reversao",
            {"caixa_usd": 9000.0, "ciclos": 2, "trades": 1,
             "funding_acumulado_usd": 0.0,
             "posicoes": {"bitcoin": {"qtd": 0.02, "preco_medio": 50000}}},
            [f"{_T_CICLO},9000,9800,-2,,1,1.5,0.0"], historico)
    if fita:
        for regua, preco in zip(("buy_and_hold", "dca"), fita):
            _vazio(state / "sleeves" / regua,
                   [f"{_T_CICLO},10000,10000,0,,0,0.0,0.0"],
                   [f"{_T_CICLO},bitcoin,parado,{preco},50,x,0,0,fonte",
                    # a later tape cycle must not price this model
                    f"{_T_FUTURO},bitcoin,parado,10000,50,x,0,0,fonte"])
    return state


def _por_nome(p, nome):
    return next(m for m in p["modelos"] if m["modelo"] == nome)


def test_closing_fee_uses_common_tape_not_entry_price(tmp_path):
    p = coletar_painel(_estado_torneio(tmp_path), agora=AGORA)
    rsi = _por_nome(p, "rsi_reversao")
    # 0.02 x 40000 (cycle tape) x 0.15% = 1.20; entry price said 1.50,
    # and the tape cycle after the model's last cycle is not used.
    assert rsi["taxa_fechamento_usd"] == 1.20
    usado = rsi["precos_fechamento"]["bitcoin"]
    assert usado["fonte"] == "fita_comum" and usado["preco"] == 40000
    assert usado["quando"] == _T_CICLO
    assert not any("velho" in a for a in rsi["avisos"])


def test_without_tape_old_closing_price_is_labelled_with_age(tmp_path):
    p = coletar_painel(_estado_torneio(tmp_path, fita=None), agora=AGORA)
    rsi = _por_nome(p, "rsi_reversao")
    assert rsi["taxa_fechamento_usd"] == 1.50
    assert any("24.0h antes do último ciclo" in a for a in rsi["avisos"])


def test_broken_tape_is_named_and_ages_stay_labelled(tmp_path):
    # The two ruler histories disagree at one instant: corrupt tape.
    p = coletar_painel(_estado_torneio(tmp_path, fita=(40000, 41000)),
                       agora=AGORA)
    assert p["fita_de_precos"]["erro"]
    rsi = _por_nome(p, "rsi_reversao")
    assert rsi["taxa_fechamento_usd"] == 1.50
    assert any("24.0h antes" in a for a in rsi["avisos"])
    assert "fita comum de preços indisponível" in formatar(p)


def test_same_instant_price_disagreement_is_named(tmp_path):
    p = coletar_painel(_estado_torneio(tmp_path, proprio_no_ciclo=50000),
                       agora=AGORA)
    rsi = _por_nome(p, "rsi_reversao")
    assert rsi["taxa_fechamento_usd"] == 1.20  # one tape price for all
    assert any("divergência de preço" in a for a in rsi["avisos"])


@pytest.mark.parametrize("caixa,qtd,preco,valor,campo", [
    (9000.0, 1e308, "inf", 10000, "preço de fechamento"),
    (9000.0, 1e308, 50000, 10000, "quantidade x preço"),
    (9000.0, 0.02, "nan", 10000, "preço de fechamento"),
    (9000.0, 0.02, 50000, "nan", "valor total"),
    (math.inf, 0.02, 50000, 10000, "caixa"),
    (9000.0, math.inf, 50000, 10000, "quantidade"),
])
def test_absurd_numbers_refused_by_name_never_printed(
        tmp_path, caixa, qtd, preco, valor, campo):
    pasta = tmp_path / "modelo"
    _modelo(pasta,
            {"caixa_usd": caixa, "ciclos": 1, "trades": 1,
             "funding_acumulado_usd": 0.0,
             "posicoes": {"bitcoin": {"qtd": qtd, "preco_medio": 50000}}},
            [f"{_T_CICLO},9000,{valor},0,,1,0.0,0.0"],
            [f"{_T_CICLO},bitcoin,compra,{preco},50,x,0,0,fonte"])
    with pytest.raises(ValueError, match="absurdo/divergente") as erro:
        resumir_modelo("sintetico", pasta)
    assert campo in str(erro.value) and "sintetico" in str(erro.value)


def test_cli_refuses_absurd_state_without_traceback_or_inf(tmp_path):
    state = tmp_path / "state"
    _modelo(state,
            {"caixa_usd": 9000.0, "ciclos": 1, "trades": 1,
             "funding_acumulado_usd": 0.0,
             "posicoes": {"bitcoin": {"qtd": 1e308, "preco_medio": 1}}},
            [f"{_T_CICLO},9000,10000,0,,1,0.0,0.0"],
            [f"{_T_CICLO},bitcoin,compra,inf,50,x,0,0,fonte"])
    with pytest.raises(SystemExit) as erro:
        main(["--state", str(state)])
    assert "Painel recusado" in str(erro.value)
    assert "inf" not in str(erro.value).replace("finito", "")


def test_human_language_no_programmer_jargon_no_negative_zero(tmp_path):
    state = _estado(tmp_path)  # holds a short; cash note must appear
    evolucao = state / "evolucao.csv"
    # -0.0048% rounds to zero: 0.00, never -0.00
    evolucao.write_text(evolucao.read_text().replace(
        "9000,9900,-1", "9000,9999.52,-0.0048"))
    p = coletar_painel(state, agora=AGORA)
    assert p["modelos"][0]["retorno_pct"] == 0.0
    texto = formatar(p)
    assert "-0.00" not in texto and "=False" not in texto
    assert "aprovado=" not in texto and "piso atingido=" not in texto
    assert "venda a descoberto" in texto


def test_same_window_only_and_no_general_ranking(tmp_path):
    a, b, c = ("2026-12-16T00:00:00+00:00", "2026-12-17T00:00:00+00:00",
               "2026-12-18T00:00:00+00:00")
    state = tmp_path / "state"

    def carteira(pasta, pontos):
        _vazio(pasta,
               [f"{t},10000,{v},0,,0,0.0,0.0" for t, v in pontos],
               [f"{t},,parado,0.0,0,x,0,0,sem_serie" for t, _ in pontos])

    carteira(state, [(a, 10000), (b, 10100), (c, 10100)])
    carteira(state / "sleeves" / "buy_and_hold",
             [(a, 10000), (b, 10100), (c, 10200)])
    carteira(state / "sleeves" / "dca", [(a, 10000), (b, 10000), (c, 10000)])
    carteira(state / "sleeves" / "controle_saida_regime_candidato",
             [(b, 10000), (c, 10050)])
    p = coletar_painel(state, agora=datetime(2026, 12, 18, 1,
                                             tzinfo=timezone.utc))
    janela = p["mesma_janela"]
    assert janela["p1"]["retornos_pct"] == {
        "controle": 1.0, "buy_and_hold": 2.0, "dca": 0.0}
    assert janela["candidato"]["retornos_pct"]["candidato"] == 0.5
    assert janela["candidato"]["retornos_pct"]["controle"] == 0.0
    texto = formatar(p)
    assert "na mesma janela" in texto and "sem ranking geral" in texto
    assert "ainda não aprovado" in texto and "=False" not in texto


def test_drifted_windows_are_never_called_the_same_window():
    def tese(primeiro):
        return {"primeiro_ciclo": primeiro, "ultimo_ciclo": _T_CICLO,
                "retorno_pct": 1.0, "dias_ao_vivo": 2, "trades_fechados": 1}
    janela = _mesma_janela({
        "teses": {"controle": tese(_T_ENTRADA)},
        "reguas": {"buy_and_hold": tese(_T_CICLO), "dca": tese(_T_ENTRADA)},
        "comparacao_candidato": None,
        "avaliacao_controle": {"aprovado": False}})
    assert janela["p1"] is None and janela["p1_janela_nao_exata"]
