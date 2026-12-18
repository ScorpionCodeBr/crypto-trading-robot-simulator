"""The cohort report as an honest judge: no verdict on bad evidence.

Labelled synthetic hostile tapes only (the 2026-12-18 hunt, reproduced
here as fixtures) -- nothing is market evidence, fictitious money
throughout. Every defect pinned below was proved against the base
report first: a wallet stopped 50 days before the rulers was
"eligible" against another window, a divergent replay was eligible, a
duplicated line crossed the closed-trade floor, the criteria frozen
in the manifest were never read, NaN/Infinity rode into the numbers,
and one corrupt line took the whole report down with a raw traceback.
The healthy reference must keep its exact reading, and the PBO must
keep its exact result wherever it runs.
"""
import copy
import json
from datetime import datetime, timedelta, timezone

import pytest

from simulador import relatorio_coorte as rc
from simulador.coorte_robo import CRITERIOS_COORTE
from simulador.validacao import pbo_simplificado

TESES = ["controle", "reversao", "controle_saida_regime_candidato",
         "rompimento_donchian", "cruzamento_medias", "rsi_reversao",
         "momentum_top5", "tendencia_trailing", "volatilidade_alvo",
         "paridade_risco", "caixa_inteligente", "dca_queda"]
JAN = "2026-01-02T00:00:00+00:00"
FEV10 = "2026-02-10T00:00:00+00:00"          # 40 days after the birth
ABR1 = "2026-04-01T00:00:00+00:00"           # 50 days after FEV10


def _fill(lado, fluxo, zerou=False, qtd=1.0):
    return {"tipo": "fill", "lado": lado, "moeda": "BTC",
            "quantidade": qtd, "fluxo_caixa_usd": fluxo,
            "zerou_posicao": zerou, "taxa_usd": 0.0,
            "custo_spread_usd": 0.0, "custo_impacto_usd": 0.0,
            "custo_latencia_usd": 0.0, "delta_vs_ideal_usd": 0.0,
            "mid": 100.0, "preco_referencia": 100.0,
            "valor_executado_usd": 100.0 * qtd, "fonte_spread": "livro"}


def _pares(n, ganho=60.0):
    eventos = []
    for _ in range(n):
        eventos += [_fill("comprar", -100.0),
                    _fill("vender", 100.0 + ganho, zerou=True)]
    return eventos


def _linha(chave, valor, caixa, eventos=None, pos=None, exp=0.0,
           valoracao=None):
    return {"chave": chave, "versao": "sintetica-hostil",
            "valor_total_usd": valor, "caixa_usd": caixa,
            "exposicao_long_usd": exp, "taxas_acumuladas_usd": 0.0,
            "livro": "ok", "eventos": eventos or [],
            "valoracao": valoracao or {},
            "carteira_depois": {"caixa_usd": caixa, "posicoes": pos or {}}}


def _regua(chave, valor=5000.0):
    return _linha(chave, valor, 0.0, [_fill("comprar", -10000.0)],
                  pos={"BTC": {"qtd": 1.0, "preco_medio": 10000.0}},
                  exp=valor, valoracao={"BTC": [valor, 0.0004, "sintetico"]})


def _reguas(chave):
    return {"buy_and_hold": [_regua(chave)], "dca": [_regua(chave)]}


def _montar(tmp_path, fitas, teses=None, manifesto_extra=None,
            sem_criterios=False):
    pasta = tmp_path / "state" / "coorte_robo"
    pasta.mkdir(parents=True)
    manifesto = {"nascimento": "2026-01-01T00:00:00+00:00",
                 "rotulo": "SINTETICO HOSTIL",
                 "teses": teses or TESES,
                 "reguas": ["buy_and_hold", "dca"],
                 "capital_por_carteira_usd": 10000.0,
                 "criterios": copy.deepcopy(CRITERIOS_COORTE)}
    if sem_criterios:
        del manifesto["criterios"]
    manifesto.update(manifesto_extra or {})
    (pasta / "manifesto.json").write_text(json.dumps(manifesto),
                                          encoding="utf-8")
    for nome, linhas in fitas.items():
        (pasta / nome).mkdir(parents=True, exist_ok=True)
        with open(pasta / nome / "ciclos.jsonl", "w", encoding="utf-8") as f:
            for linha in linhas:
                if isinstance(linha, dict):
                    # The writer stamps every line with its wallet
                    # (identity checked in the report since the
                    # 2026-12-18 named queue); a line that names a
                    # thesis explicitly keeps it, foreign or not.
                    linha = {"tese": nome, **linha}
                f.write(linha if isinstance(linha, str)
                        else json.dumps(linha))
                f.write("\n")
    return tmp_path / "state"


def _saudavel(tmp_path, **kw):
    return _montar(tmp_path,
                   {"controle": [_linha(FEV10, 11800.0, 11800.0, _pares(30))],
                    **_reguas(FEV10)}, **kw)


def _problemas(r, nome="controle"):
    return " | ".join(p for p in r["saude"]["problemas"]
                      if p.startswith(nome + ":"))


# --- the reference that must not move --------------------------------

def test_healthy_reference_keeps_its_reading(tmp_path):
    r = rc.relatorio(_saudavel(tmp_path))
    t = r["teses"]["controle"]
    assert "elegível para consideração, leitura forte" in t["veredito"]
    assert "nunca provada" in t["veredito"]
    assert t["problemas"] == [] and r["saude"]["problemas"] == []
    assert r["saude"]["criterios_diferentes_do_codigo"] == []
    assert "manifesto" in r["criterios_fonte"]
    assert "46,0%" in r["comparacao_multipla"]["conta"]
    json.dumps(r, allow_nan=False)


# --- 1. same window, both directions ---------------------------------

def test_wallet_stopped_50_days_before_the_rulers_gets_no_verdict(tmp_path):
    r = rc.relatorio(_montar(
        tmp_path, {"controle": [_linha(FEV10, 11800.0, 11800.0, _pares(30))],
                   **_reguas(ABR1)}))
    veredito = r["teses"]["controle"]["veredito"]
    assert veredito.startswith("sem veredito")
    assert "atrasada 50 dias" in veredito and "mesma janela" in veredito
    assert "elegível" not in veredito and "descartada" not in veredito
    assert "controle" in r["saude"]["atrasadas"]


def test_a_late_ruler_also_blocks_the_verdict(tmp_path):
    r = rc.relatorio(_montar(tmp_path, {
        "controle": [_linha(ABR1, 11800.0, 11800.0, _pares(30))],
        "buy_and_hold": [_regua(FEV10)], "dca": [_regua(ABR1)]}))
    veredito = r["teses"]["controle"]["veredito"]
    assert veredito.startswith("sem veredito")
    assert "buy_and_hold" in veredito and "50 dias" in veredito
    assert "elegível" not in veredito


def test_a_missing_ruler_is_no_verdict_not_a_failure(tmp_path):
    r = rc.relatorio(_montar(
        tmp_path, {"controle": [_linha(FEV10, 11800.0, 11800.0, _pares(30))],
                   "dca": [_regua(FEV10)]}))
    veredito = r["teses"]["controle"]["veredito"]
    assert veredito.startswith("sem veredito") and "buy_and_hold" in veredito


# --- 3. divergent replay ----------------------------------------------

def test_divergent_replay_gets_no_verdict(tmp_path):
    linha = _linha(FEV10, 11800.0, 11800.0, _pares(30))
    linha["carteira_depois"]["caixa_usd"] = 1.0
    r = rc.relatorio(_montar(tmp_path, {"controle": [linha],
                                        **_reguas(FEV10)}))
    veredito = r["teses"]["controle"]["veredito"]
    assert veredito.startswith("sem veredito") and "replay" in veredito
    assert "elegível" not in veredito
    assert r["saude"]["replay_divergente"] == ["controle"]


# --- 5. duplicated / out-of-order tape --------------------------------

def test_duplicated_line_crossing_the_floor_gets_no_verdict(tmp_path):
    linha = _linha(FEV10, 10000.0, 10000.0, _pares(15, ganho=0.0))
    r = rc.relatorio(_montar(tmp_path, {"controle": [linha, dict(linha)],
                                        **_reguas(FEV10)}))
    t = r["teses"]["controle"]
    assert t["fechados"] == 30 and t["replay"]["ok"]   # the trap itself
    assert t["veredito"].startswith("sem veredito")
    assert "repetida" in t["veredito"] and "repetida" in _problemas(r)
    assert "elegível" not in t["veredito"]


def test_out_of_order_tape_gets_no_verdict(tmp_path):
    r = rc.relatorio(_montar(tmp_path, {
        "controle": [_linha(FEV10, 11800.0, 11800.0, _pares(30)),
                     _linha(JAN, 11800.0, 11800.0)],
        **_reguas(FEV10)}))
    t = r["teses"]["controle"]
    assert t["veredito"].startswith("sem veredito")
    assert "fora de ordem" in t["veredito"]
    assert "fora de ordem" in _problemas(r)


# --- 4. the manifest's frozen criteria are the source ------------------

def test_manifest_criteria_rule_not_the_code(tmp_path):
    criterios = copy.deepcopy(CRITERIOS_COORTE)
    criterios["controle"]["dias_minimos"] = 9999
    r = rc.relatorio(_saudavel(tmp_path,
                               manifesto_extra={"criterios": criterios}))
    veredito = r["teses"]["controle"]["veredito"]
    assert veredito.startswith("cedo demais") and "9999" in veredito
    assert r["saude"]["criterios_diferentes_do_codigo"] == ["controle"]
    assert "manifesto" in r["criterios_fonte"]


def test_old_manifest_without_criteria_declares_the_fallback(tmp_path):
    r = rc.relatorio(_saudavel(tmp_path, sem_criterios=True))
    assert "manifesto antigo sem critérios" in r["criterios_fonte"]
    assert "elegível" in r["teses"]["controle"]["veredito"]


def test_thesis_without_a_registered_criterion_gets_no_verdict(tmp_path):
    r = rc.relatorio(_montar(
        tmp_path, {"inventada": [_linha(FEV10, 11800.0, 11800.0, _pares(30))],
                   **_reguas(FEV10)}, teses=["inventada"]))
    veredito = r["teses"]["inventada"]["veredito"]
    assert veredito.startswith("sem veredito") and "critério" in veredito
    assert "buy_and_hold" in r["teses"]              # the rest stands


# --- 6/7. hostile tape: named per wallet, the rest stands --------------

@pytest.mark.parametrize("bruta,motivo", [
    ('{"chave": "%s", "valor_total_usd": NaN}' % FEV10, "não finito"),
    ('{"chave": "%s", "valor_total_usd": Infinity}' % FEV10, "não finito"),
    ('{"chave": "%s", "valor_total_usd": 1e999}' % FEV10, "não finito"),
    ("[1, 2, 3]", "não é um objeto"),
    ('{"chave": "%s", "tese": "controle"}' % FEV10, "faltando"),
    ('{"chave": "%s", "x": %s}' % (FEV10, "[" * 20000 + "]" * 20000),
     "aninhada"),
])
def test_unreadable_wallet_named_rest_standing(tmp_path, bruta, motivo):
    r = rc.relatorio(_montar(tmp_path, {"controle": [bruta],
                                        **_reguas(FEV10)}))
    assert "controle" not in r["teses"]
    assert r["saude"]["ilegiveis"] == ["controle"]
    assert motivo in _problemas(r)
    assert "marcador" in _problemas(r)     # the total's placeholder, named
    assert set(r["teses"]) == {"buy_and_hold", "dca"}
    json.dumps(r, allow_nan=False)         # never NaN in --json
    assert "controle" in rc.texto(r)       # visible on the page


def test_nan_inside_a_whole_line_is_refused_never_eligible(tmp_path):
    r = rc.relatorio(_montar(tmp_path, {
        "controle": [_linha(FEV10, float("nan"), 11800.0, _pares(30))],
        **_reguas(FEV10)}))
    assert "controle" not in r["teses"] and "não finito" in _problemas(r)
    # "NaN" may appear inside the named refusal, never as a JSON number.
    assert ": NaN" not in json.dumps(r, allow_nan=False)


def test_garbage_in_the_middle_is_named_not_skipped(tmp_path):
    r = rc.relatorio(_montar(tmp_path, {
        "controle": ["nao-json", _linha(FEV10, 11800.0, 11800.0, _pares(30))],
        **_reguas(FEV10)}))
    assert "controle" not in r["teses"]
    assert "antes do fim" in _problemas(r)
    assert "dca" in r["teses"]


def test_truncated_final_line_named_and_ignored_read_only(tmp_path):
    state = _montar(tmp_path, {
        "controle": [_linha(FEV10, 11800.0, 11800.0, _pares(30)),
                     '{"chave":"2026-02-11T00:00:00+00:00","valor_to'],
        **_reguas(FEV10)})
    fita = state / "coorte_robo" / "controle" / "ciclos.jsonl"
    antes = fita.read_bytes()
    r = rc.relatorio(state)
    assert fita.read_bytes() == antes       # read-only: never truncated here
    t = r["teses"]["controle"]
    assert t["ciclos"] == 1 and "elegível" in t["veredito"]
    assert "truncada" in _problemas(r)


def test_cli_never_prints_a_raw_traceback(tmp_path, capsys):
    state = _montar(tmp_path, {"controle": ["nao-json", _linha(FEV10, 1, 1)],
                               **_reguas(FEV10)})
    rc.main(["--state", str(state)])                       # wallet: stands
    rc.main(["--state", str(state), "--json"])
    saida = capsys.readouterr().out
    assert "Traceback" not in saida and "controle" in saida
    (state / "coorte_robo" / "manifesto.json").write_text("{quebrado",
                                                          encoding="utf-8")
    with pytest.raises(SystemExit) as saida_erro:
        rc.main(["--state", str(state)])
    assert saida_erro.value.code == 2
    erro = capsys.readouterr().err
    assert "manifesto" in erro and "Traceback" not in erro


def test_nan_capital_in_the_manifest_is_a_named_refusal(tmp_path):
    state = _saudavel(tmp_path,
                      manifesto_extra={"capital_por_carteira_usd":
                                       float("nan")})
    with pytest.raises(ValueError, match="manifesto"):
        rc.relatorio(state)


# --- minors: roster, multiple-comparison account, internal gap --------

def test_duplicated_roster_invents_no_capital(tmp_path):
    r = rc.relatorio(_saudavel(tmp_path, teses=["controle", "controle"]))
    assert r["carteiras"] == 3 and r["capital_total_usd"] == 30000.0
    assert any("repetido" in p for p in r["saude"]["problemas"])


def test_multiple_comparison_account_comes_from_the_manifest(tmp_path):
    r = rc.relatorio(_saudavel(tmp_path, teses=["controle"]))
    conta = r["comparacao_multipla"]["conta"]
    assert r["comparacao_multipla"]["teses"] == 1
    assert "5,0%" in conta and "46,0%" not in conta
    assert "0,95^1" in conta


def test_large_internal_gap_is_named_in_health(tmp_path):
    r = rc.relatorio(_montar(tmp_path, {
        "controle": [_linha(JAN, 10000.0, 10000.0),
                     _linha(FEV10, 11800.0, 11800.0, _pares(30))],
        **_reguas(FEV10)}))
    assert "lacuna" in _problemas(r) and "39" in _problemas(r)


# --- PBO: same result where it runs, one ISO parse per line -----------

_INICIO = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _pbo_bruto(teses, fitas, nascimento, capital):
    """The base quadratic algorithm, verbatim in behaviour."""
    inicio = rc._instante(nascimento)
    fim = max((rc._instante(l["chave"]) for nome in teses
               for l in fitas.get(nome, [])), default=inicio)
    segmentos = int((fim - inicio).days // 30)
    retornos = {}
    for nome in teses:
        linhas = fitas.get(nome, [])
        if not linhas:
            continue
        valores = [capital]
        for i in range(1, segmentos + 1):
            limite = inicio + timedelta(days=30 * i)
            antes = [l for l in linhas if rc._instante(l["chave"]) <= limite]
            valores.append(antes[-1]["valor_total_usd"] if antes else capital)
        retornos[nome] = [(b - a) / a for a, b in zip(valores, valores[1:])
                          if a]
    if not retornos or len({len(v) for v in retornos.values()}) > 1:
        return {"pbo_pct": None,
                "leitura": "PBO recusado: fitas sem segmentos comuns"}
    return pbo_simplificado(retornos)


def _fitas_pbo(dias=245, passo=5, valor=lambda d, j: 10000.0 * (
        1 + 0.01 * ((d // 30) * (j + 1) % 7 - 3) + 0.0001 * d)):
    return {f"t{j}": [{"chave": (_INICIO + timedelta(days=d)).isoformat(),
                       "valor_total_usd": valor(d, j)}
                      for d in range(0, dias, passo)] for j in range(12)}


@pytest.mark.parametrize("fitas", [
    _fitas_pbo(),                                        # runs: 8 segments
    {k: list(reversed(v)) for k, v in _fitas_pbo().items()},   # file order
    _fitas_pbo(dias=40),                                 # thin: refused
    _fitas_pbo(dias=700, passo=10),                      # ceiling refusal
    {**_fitas_pbo(), "t0": []},                          # a wallet missing
    _fitas_pbo(valor=lambda d, j: 0.0 if d >= 120 and j == 0
               else 10000.0 + d),                        # zero wipes returns
])
def test_pbo_result_is_the_base_result(fitas):
    teses = sorted(fitas)
    assert rc._pbo(teses, fitas, _INICIO.isoformat(), 10000.0) == \
        _pbo_bruto(teses, fitas, _INICIO.isoformat(), 10000.0)


def test_pbo_parses_each_line_once_and_refuses_the_ceiling(monkeypatch):
    fitas = _fitas_pbo(dias=3650, passo=1)       # 10 years, 121 segments
    contagem = {"n": 0}
    original = rc._instante

    def contando(texto):
        contagem["n"] += 1
        return original(texto)

    monkeypatch.setattr(rc, "_instante", contando)
    r = rc._pbo(sorted(fitas), fitas, _INICIO.isoformat(), 10000.0)
    linhas = sum(len(v) for v in fitas.values())
    assert contagem["n"] <= linhas + 2           # never segments x lines
    assert r["pbo_pct"] is None and "REFUSED" in r["leitura"]
    json.dumps(r, allow_nan=False)               # no 29,000-digit integer
