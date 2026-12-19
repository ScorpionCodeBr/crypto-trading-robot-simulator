"""Committed sleeve + retirement registry (DATED_QUEUE item 17, rest).

Synthetic fixtures (``SYNTHETIC-FIXTURE`` rows) on the same hand-counted
clock as test_alerta_carteiras: control hourly :25 from 00:25 to 11:25
on 2026-12-20, "now" 12:00. A wallet last seen 05:25 missed six control
cycles; a sleeve expected since 00:00 with no directory missed twelve.
The one real-tree test pins the committed registry to the strategy
code's own roster -- the checker never imports that code, so this test
is where code and registry are forced to agree.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from simulador.alerta_carteiras import (
    corpo_da_issue_carteiras,
    verificar_carteiras,
)
from simulador.alerta_ciclo import main, verificar

AGORA = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
CABECALHO = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
             "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n")
ROTULO = "SYNTHETIC-FIXTURE"
RAIZ = Path(__file__).resolve().parent.parent
REGISTRO = "registro_carteiras.json"


def _quando(hora, minuto=25):
    return f"2026-12-20T{hora:02d}:{minuto:02d}:00+00:00"


def _csv(caminho, horas):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(CABECALHO + "".join(
        f"{_quando(h)},10000,10000,0.0,{ROTULO},0,0.0,0.0\n"
        for h in horas), encoding="utf-8")
    return caminho


def _registro(estado, sleeves=(), aposentadas=()):
    (estado / REGISTRO).write_text(json.dumps({
        "rotulo": ROTULO,
        "sleeves": [{"nome": n, "esperada_desde": d} for n, d in sleeves],
        "aposentadas": [
            {"carteira": c, "aposentada_em": e, "motivo": ROTULO}
            for c, e in aposentadas]}), encoding="utf-8")


def _estado(tmp_path, sleeves=(), aposentadas=()):
    estado = tmp_path / "state"
    _csv(estado / "evolucao.csv", range(0, 12))
    _registro(estado, sleeves, aposentadas)
    return estado


def _sleeve(estado, nome, horas):
    return _csv(estado / "sleeves" / nome / "evolucao.csv", horas)


def _coorte(estado, carteiras):
    pasta = estado / "coorte_robo"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "manifesto.json").write_text(json.dumps({
        "nascimento": _quando(0), "rotulo": ROTULO,
        "teses": list(carteiras), "reguas": []}), encoding="utf-8")
    for nome, hora in carteiras.items():
        alvo = pasta / nome / "ciclos.jsonl"
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(json.dumps({
            "chave": _quando(hora), "tese": nome, "rotulo": ROTULO})
            + "\n", encoding="utf-8")


def _resultado(estado):
    saude = verificar(estado / "evolucao.csv", AGORA)
    return verificar_carteiras(estado, saude["instantes"], AGORA)


def _achados(estado):
    return {p["carteira"]: p["status"]
            for p in _resultado(estado)["problemas"]}


# --- (1) the committed sleeve registry ------------------------------------

def test_sleeve_registrada_que_nunca_gravou_alerta(tmp_path):
    # Base defect: declared in code, no directory, invisible. Expected
    # since before the first control cycle here, so twelve cycles were
    # offered and none recorded.
    estado = _estado(tmp_path, sleeves=[("nova", _quando(0, 0)),
                                        ("dca", _quando(0, 0))])
    _sleeve(estado, "dca", range(0, 12))
    (p,) = _resultado(estado)["problemas"]
    assert (p["carteira"], p["status"], p["codigo"]) == \
        ("sleeve/nova", "sem_dados", 2)
    assert "never recorded" in p["leitura"] and "12" in p["leitura"]


def test_diretorio_apagado_inteiro_e_sleeves_inteira_apagada(tmp_path):
    estado = _estado(tmp_path, sleeves=[("dca", _quando(0, 0)),
                                        ("reversao", _quando(0, 0))])
    _sleeve(estado, "dca", range(0, 12))
    _sleeve(estado, "reversao", range(0, 12))
    assert _resultado(estado)["problemas"] == []
    import shutil
    shutil.rmtree(estado / "sleeves" / "reversao")   # one wallet, whole
    assert _achados(estado) == {"sleeve/reversao": "sem_dados"}
    shutil.rmtree(estado / "sleeves")                # the registry is
    assert _achados(estado) == {                     # not inside it
        "sleeve/dca": "sem_dados", "sleeve/reversao": "sem_dados"}


def test_nascimento_nao_e_falso_alerta_antes_de_dois_ciclos(tmp_path):
    # Registered at 10:00, control cycles at 10:25 and 11:25: two
    # offered is proof, exactly the alert line every wallet gets.
    # Registered at 11:00, one cycle offered (and that cycle may have
    # checked out before the registration landed): not yet expected.
    estado = _estado(tmp_path, sleeves=[("cedo", _quando(11, 0))])
    assert _resultado(estado)["problemas"] == []
    _registro(estado, sleeves=[("cedo", _quando(10, 0))])
    assert _achados(estado) == {"sleeve/cedo": "sem_dados"}


def test_registro_ausente_com_carteiras_alerta_sem_ele_nada(tmp_path):
    estado = tmp_path / "state"
    _csv(estado / "evolucao.csv", range(0, 12))
    # Before birth (no sleeves, no cohort): not a failure, as before.
    assert _resultado(estado)["problemas"] == []
    _sleeve(estado, "dca", range(0, 12))
    assert _achados(estado) == {"registro": "sem_dados"}


def test_diretorio_nao_registrado_continua_julgado_pelo_silencio(tmp_path):
    # The registry adds the expected; it never subtracts the recorded.
    estado = _estado(tmp_path)
    _sleeve(estado, "avulsa", range(0, 6))
    assert _achados(estado) == {"sleeve/avulsa": "morto"}


# --- (2) the retirement registry -------------------------------------------

def test_aposentada_silenciosa_nao_alerta_e_e_nomeada(tmp_path, capsys):
    estado = _estado(
        tmp_path, sleeves=[("dca", _quando(0, 0))],
        aposentadas=[("sleeve/dca", _quando(6, 0)),
                     ("cohort/tendencia", _quando(6, 0))])
    _sleeve(estado, "dca", range(0, 6))              # six missed cycles
    _coorte(estado, {"tendencia": 5, "viva": 11})
    resultado = _resultado(estado)
    assert resultado["problemas"] == []
    assert [a["carteira"] for a in resultado["aposentadas"]] == \
        ["cohort/tendencia", "sleeve/dca"]
    codigo = main(["--evolucao", str(estado / "evolucao.csv"),
                   "--agora", AGORA.isoformat()])
    saida = capsys.readouterr().out
    assert codigo == 0 and "retired" in saida
    assert "sleeve/dca" in saida and "cohort/tendencia" in saida


def test_aposentadoria_responde_so_pelo_silencio(tmp_path):
    # Recording after the dated retirement, and a missing record, are
    # anomalies a retirement never launders.
    estado = _estado(
        tmp_path,
        sleeves=[("voltou", _quando(0, 0)), ("sumiu", _quando(0, 0))],
        aposentadas=[("sleeve/voltou", _quando(6, 0)),
                     ("sleeve/sumiu", _quando(6, 0))])
    _sleeve(estado, "voltou", range(0, 12))          # last row 11:25
    assert _achados(estado) == {"sleeve/voltou": "registro",
                                "sleeve/sumiu": "sem_dados"}


def test_aposentada_desconhecida_e_problema_nomeado(tmp_path):
    # A typo must not silence anything: the real wallet still alerts,
    # and the unknown name is named beside it.
    estado = _estado(tmp_path, sleeves=[("dca", _quando(0, 0))],
                     aposentadas=[("sleeve/dcaa", _quando(6, 0)),
                                  ("cohort/fantasma", _quando(6, 0))])
    _sleeve(estado, "dca", range(0, 6))
    assert _achados(estado) == {"sleeve/dca": "morto",
                                "sleeve/dcaa": "registro",
                                "cohort/fantasma": "registro"}


# --- strict reading: malformed never suppresses, never raises --------------

@pytest.mark.parametrize("conteudo", [
    "{ nao-json",
    json.dumps([ROTULO]),
    json.dumps({"sleeves": [], "aposentada": []}),           # typo'd key
    json.dumps({"sleeves": [{"nome": "../fora",
                             "esperada_desde": _quando(0)}],
                "aposentadas": []}),
    json.dumps({"sleeves": [{"nome": "dca", "esperada_desde": "ontem"}],
                "aposentadas": []}),
    json.dumps({"sleeves": [{"nome": "dca",
                             "esperada_desde": _quando(0)}] * 2,
                "aposentadas": []}),                          # duplicate
    json.dumps({"sleeves": [], "aposentadas": [
        {"carteira": "controle", "aposentada_em": _quando(6),
         "motivo": ROTULO}]}),                                # control
    json.dumps({"sleeves": [], "aposentadas": [
        {"carteira": "sleeve/dca", "aposentada_em": _quando(6),
         "motivo": "  "}]}),                                  # no reason
    json.dumps({"sleeves": [], "aposentadas": [
        {"carteira": "sleeve/dca", "aposentada_em": _quando(6),
         "motivo": ROTULO, "extra": 1}]}),
])
def test_registro_malformado_nomeado_e_nada_e_silenciado(tmp_path, conteudo):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 6))              # genuinely stopped
    (estado / REGISTRO).write_text(conteudo, encoding="utf-8")
    assert _achados(estado) == {"registro": "registro",
                                "sleeve/dca": "morto"}


def test_registro_gigante_e_symlink_recusados_com_teto(tmp_path):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 12))
    (estado / REGISTRO).write_text(
        json.dumps({"sleeves": [], "aposentadas": [],
                    "rotulo": ROTULO * 200_000}), encoding="utf-8")
    assert (estado / REGISTRO).stat().st_size > 1024 * 1024
    assert _achados(estado) == {"registro": "registro"}
    (estado / REGISTRO).unlink()
    alvo = tmp_path / "fora.json"
    alvo.write_text('{"sleeves": [], "aposentadas": []}', encoding="utf-8")
    (estado / REGISTRO).symlink_to(alvo)
    assert _achados(estado) == {"registro": "registro"}


def test_muitos_nomes_issue_com_teto_e_nome_inerte(tmp_path):
    # 3,000 registered sleeves that never recorded, one of them hostile
    # text: every one is a problem, the issue body stays under the
    # host's limit, and no name reaches it raw.
    nomes = [f"parada-{i:04d}" for i in range(3000)]
    nomes[0] = "\x1b[31m@dono`x`<!--"
    estado = _estado(tmp_path,
                     sleeves=[(n, _quando(0, 0)) for n in nomes])
    problemas = _resultado(estado)["problemas"]
    assert len(problemas) == 3000
    corpo = corpo_da_issue_carteiras(problemas, "dono", 1.0)
    assert len(corpo) < 65_536
    assert "\x1b" not in corpo and "@dono`x`" not in corpo
    assert "2900 more" in corpo


# --- the committed registry agrees with the code, and only the live -------

def test_registro_comprometido_e_o_elenco_do_codigo():
    from simulador.agente import SLEEVES, VARIANTES
    caminho = RAIZ / "state" / REGISTRO
    if not (RAIZ / "state" / "sleeves").is_dir():
        pytest.skip("clean checkout without state")
    assert caminho.exists(), \
        "sleeves recorded with no committed registry (item 17)"
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    # Exact roster, exact order: adding or removing a code sleeve
    # without the registry (scripts/gerar_registro_carteiras.py) is red
    # here, in CI, not a silent hole in the checker.
    assert [s["nome"] for s in dados["sleeves"]] == SLEEVES
    # Candidates declared in code but never live are NOT expected.
    candidatos = set(VARIANTES) - set(SLEEVES) - {"controle"}
    assert candidatos and not candidatos & {s["nome"]
                                            for s in dados["sleeves"]}
    # The cohort's conditional thesis (funding gate + dated decision)
    # is in no manifesto roster and no retirement: never expected.
    manifesto = json.loads((RAIZ / "state" / "coorte_robo"
                            / "manifesto.json").read_text(encoding="utf-8"))
    condicional = manifesto["tese_condicional_short"]["id"]
    assert condicional not in manifesto["teses"] + manifesto["reguas"]
    assert all(a["carteira"] != f"cohort/{condicional}"
               for a in dados["aposentadas"])
    # No retirement is invented: entries, when they exist, carry a
    # dated reason; today the honest list may be empty.
    for entrada in dados["aposentadas"]:
        assert entrada["motivo"].strip() and entrada["aposentada_em"]
