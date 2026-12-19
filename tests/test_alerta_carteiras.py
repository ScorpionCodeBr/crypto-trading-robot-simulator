"""Per-wallet silence (DATED_QUEUE item 17): a fresh control greens nothing.

Every fixture is synthetic and labeled as such in its rows
(``SYNTHETIC-FIXTURE``), in ``tmp_path``, against a fixed clock and
the recording API fake of ``test_alerta_cadeia`` -- no network, no
cycle, no live write. Oracles are counted by hand: the control runs
hourly at :25 from 00:25 to 11:25 on 2026-12-20, "now" is 12:00, so
a wallet last seen at 10:25 missed one control cycle (the duplicate
guard's legitimate asymmetry), 09:25 missed two (proof it did not
run), 05:25 missed six (stopped). The one real-tree test copies the
committed state, judges it half an hour after its own last control
cycle, and skips by name if a wallet is genuinely down that day --
the checker owns that alert, a test suite must not go red for the
sample's health.
"""
import hashlib
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from test_alerta_cadeia import ApiFalsa

from simulador.alerta_cadeia import (
    AUTOR_DO_WORKFLOW,
    TITULO_ISSUE,
    limite_declarado,
    verificar_e_alertar,
)
from simulador.alerta_carteiras import (
    CICLOS_PERDIDOS_ALERTA,
    CICLOS_PERDIDOS_MORTO,
    TITULO_ISSUE_CARTEIRAS,
    corpo_da_issue_carteiras,
    verificar_carteiras,
)
from simulador.alerta_ciclo import verificar
from simulador.ensaio_alerta import TITULO_ENSAIO, ensaiar
from simulador.monitoramento import ATRASADO_HORAS, MORTO_HORAS

AGORA = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
CABECALHO = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
             "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n")
ROTULO = "SYNTHETIC-FIXTURE"
RAIZ = Path(__file__).resolve().parent.parent


def _quando(hora, minuto=25):
    return f"2026-12-20T{hora:02d}:{minuto:02d}:00+00:00"


def _csv(caminho, horas, ultima=None):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    linhas = "".join(
        f"{_quando(h)},10000,10000,0.0,{ROTULO},0,0.0,0.0\n"
        for h in horas)
    caminho.write_text(CABECALHO + linhas + (ultima or ""),
                       encoding="utf-8")
    return caminho


def _estado(tmp_path, controle=range(0, 12)):
    estado = tmp_path / "state"
    _csv(estado / "evolucao.csv", controle)
    # The committed registry (item 17, 2026-12-18), empty: these
    # fixtures judge recorded wallets; the registry's own tests are
    # test_registro_carteiras.
    (estado / "registro_carteiras.json").write_text(
        '{"sleeves": [], "aposentadas": []}', encoding="utf-8")
    return estado


def _sleeve(estado, nome, horas, **kw):
    return _csv(estado / "sleeves" / nome / "evolucao.csv", horas, **kw)


def _coorte(estado, carteiras):
    """Manifesto plus one tape per wallet; a None hour means no tape."""
    pasta = estado / "coorte_robo"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "manifesto.json").write_text(json.dumps({
        "nascimento": _quando(0), "rotulo": ROTULO,
        "teses": list(carteiras), "reguas": []}), encoding="utf-8")
    for nome, hora in carteiras.items():
        if hora is None:
            continue
        alvo = pasta / nome / "ciclos.jsonl"
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(json.dumps({
            "chave": _quando(hora), "tese": nome, "ciclo": 1,
            "simulado": True, "rotulo": ROTULO}) + "\n", encoding="utf-8")
    return pasta


def _issue_carteiras(problemas, numero=11, autor=AUTOR_DO_WORKFLOW):
    return {"number": numero, "title": TITULO_ISSUE_CARTEIRAS,
            "state": "open", "user": {"login": autor},
            "body": corpo_da_issue_carteiras(problemas, "dono", 1.0)}


def _problema(carteira="sleeve/dca", status="atrasado"):
    return {"carteira": carteira, "status": status, "codigo": 1,
            "leitura": ROTULO, "ciclos_perdidos": 2,
            "ultimo_ciclo": _quando(9)}


def _api(issues=()):
    return ApiFalsa({("GET", "/issues"): list(issues),
                     ("POST", "/issues"): {"number": 11}})


# --- the bound: new cycles declared, the control's hours untouched -------

def test_limites_novos_em_ciclos_e_controle_intacto():
    assert (CICLOS_PERDIDOS_ALERTA, CICLOS_PERDIDOS_MORTO) == (2, 6)
    # Item 17's own condition: never a silent change to the alert bound.
    assert (ATRASADO_HORAS, MORTO_HORAS) == (2.5, 6.0)
    limite = limite_declarado()
    assert limite["atrasado_reportado_ate_horas"] == 3.5
    assert limite["morto_reportado_ate_horas"] == 7.0
    assert len({TITULO_ISSUE, TITULO_ISSUE_CARTEIRAS,
                TITULO_ENSAIO}) == 3


# --- silence a human now receives ------------------------------------------

def test_sleeve_silenciosa_atras_de_controle_fresco_alerta(tmp_path):
    # The base defect, exactly: control fresh at 11:25, sleeve last
    # at 09:25 -- two control cycles it was offered and did not run.
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 10))
    _sleeve(estado, "reversao", range(0, 12))
    api = _api()
    assert verificar_e_alertar(api, "dono", estado / "evolucao.csv",
                               AGORA) == 1
    (metodo, caminho, corpo), = api.escritas()
    assert (metodo, caminho) == ("POST", "/issues")
    assert corpo["title"] == TITULO_ISSUE_CARTEIRAS
    assert "@dono" in corpo["body"] and "sleeve/dca" in corpo["body"]
    assert "reversao" not in corpo["body"]
    assert "alerta-status:" not in corpo["body"]      # not the control's
    assert "ensaio-alerta:" not in corpo["body"]      # not the rehearsal's
    assert "Paper trading only" in corpo["body"]


def test_coorte_atrasada_e_sleeve_morta_numa_issue_so(tmp_path):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 6))               # 05:25, six missed
    _coorte(estado, {"controle": 11, "momentum_top5": 8})
    api = _api()
    assert verificar_e_alertar(api, "dono", estado / "evolucao.csv",
                               AGORA) == 2
    (metodo, _, corpo), = api.escritas()              # one mention, not two
    assert "[morto] `sleeve/dca`" in corpo["body"]
    assert "[atrasado] `cohort/momentum_top5`" in corpo["body"]


def test_arvore_inteira_parada_e_so_o_alerta_do_controle(tmp_path):
    # No prices / scheduler down: every wallet stops on the same
    # instant, so relative silence is zero and the wallet switch
    # adds no second issue to the control's dead alert.
    estado = _estado(tmp_path, controle=range(0, 5))  # last 04:25, dead
    _sleeve(estado, "dca", range(0, 5))
    _coorte(estado, {"controle": 4})
    api = _api()
    assert verificar_e_alertar(api, "dono", estado / "evolucao.csv",
                               AGORA) == 2
    (_, _, corpo), = api.escritas()
    assert corpo["title"] == TITULO_ISSUE


# --- what must never false-positive ----------------------------------------

def test_um_ciclo_e_legitimo_e_parada_por_desenho_grava_linha(tmp_path):
    estado = _estado(tmp_path)
    _sleeve(estado, "um_atras", range(0, 11))     # duplicate asymmetry
    _sleeve(estado, "sem_trade", range(0, 12))    # rows, zero trades
    _sleeve(estado, "na_frente", range(0, 12),
            ultima=f"{_quando(11, 50)},10000,10000,0.0,{ROTULO},0,0,0\n")
    # No coorte_robo/ at all: before birth is not a failure.
    saude = verificar(estado / "evolucao.csv", AGORA)
    resultado = verificar_carteiras(estado, saude["instantes"], AGORA)
    assert resultado == {"verificadas": 3, "problemas": [],
                         "aposentadas": [], "nao_verificado": None}


def test_saudavel_imprime_e_escreve_exatamente_o_de_antes(tmp_path, capsys):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 12))
    _coorte(estado, {"controle": 11, "dca": 11})
    api = _api()
    assert verificar_e_alertar(api, "dono", estado / "evolucao.csv",
                               AGORA) == 0
    assert api.escritas() == []
    # Byte for byte the control-only checker's healthy output.
    assert capsys.readouterr().out == (
        "OK [ok] last cycle 0.6h ago\n"
        "no issue write needed (healthy)\n"
        "Paper trading only; no real money is at stake in this alert.\n")


def test_copia_do_estado_real_saudavel_identica(tmp_path, capsys):
    vivo = RAIZ / "state"
    if not (vivo / "evolucao.csv").exists():
        pytest.skip("clean checkout without state")
    copia = tmp_path / "state"
    shutil.copytree(vivo, copia)
    ultimo = max(verificar(copia / "evolucao.csv", AGORA)["instantes"])
    agora = ultimo + timedelta(minutes=30)
    saude = verificar(copia / "evolucao.csv", agora)
    carteiras = verificar_carteiras(copia, saude["instantes"], agora)
    if carteiras["problemas"]:
        pytest.skip(f"live wallet down today, the checker owns it: "
                    f"{carteiras['problemas']}")
    manifesto = json.loads(
        (copia / "coorte_robo" / "manifesto.json").read_text())
    esperadas = (len([p for p in (copia / "sleeves").iterdir()
                      if p.is_dir()])
                 + len(manifesto["teses"]) + len(manifesto["reguas"]))
    assert carteiras["verificadas"] == esperadas > 0
    antes = {p: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in copia.rglob("*") if p.is_file()}
    api = _api()
    assert verificar_e_alertar(api, "dono", copia / "evolucao.csv",
                               agora) == 0
    assert api.escritas() == []
    assert capsys.readouterr().out == (
        "OK [ok] last cycle 0.5h ago\n"
        "no issue write needed (healthy)\n"
        "Paper trading only; no real money is at stake in this alert.\n")
    assert {p: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in copia.rglob("*") if p.is_file()} == antes


# --- dedup, escalation, recovery, forgery ----------------------------------

def test_mesma_falha_envelhecendo_nao_faz_spam(tmp_path):
    # Reported at two missed cycles, seen again at four: same wallet,
    # same state, no write -- ages and counts are not the fingerprint.
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 8))               # 07:25, four missed
    api = _api([_issue_carteiras([_problema()])])
    assert verificar_e_alertar(api, "dono", estado / "evolucao.csv",
                               AGORA) == 1
    assert api.escritas() == []


def test_escalacao_e_carteira_nova_atualizam_a_mesma_issue(tmp_path):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 6))               # atrasado -> morto
    _sleeve(estado, "reversao", range(0, 10))         # joins the failure
    api = _api([_issue_carteiras([_problema()])])
    assert verificar_e_alertar(api, "dono", estado / "evolucao.csv",
                               AGORA) == 2
    escritas = api.escritas()
    assert [(m, c) for m, c, _ in escritas] == [
        ("PATCH", "/issues/11"), ("POST", "/issues/11/comments")]
    assert "sleeve/reversao" in escritas[0][2]["body"]
    assert "@dono" in escritas[1][2]["body"]


def test_recuperacao_fecha_so_a_issue_das_carteiras(tmp_path):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 12))
    ensaio_aberto = {"number": 5, "title": TITULO_ENSAIO, "state": "open",
                     "user": {"login": AUTOR_DO_WORKFLOW}, "body": ROTULO}
    api = _api([ensaio_aberto, _issue_carteiras([_problema()])])
    assert verificar_e_alertar(api, "dono", estado / "evolucao.csv",
                               AGORA) == 0
    assert [(m, c) for m, c, _ in api.escritas()] == [
        ("POST", "/issues/11/comments"), ("PATCH", "/issues/11")]


def test_titulo_das_carteiras_de_terceiro_nao_muta_nada(tmp_path):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 10))
    api = _api([_issue_carteiras([_problema()], autor="qualquer-pessoa")])
    assert verificar_e_alertar(api, "dono", estado / "evolucao.csv",
                               AGORA) == 1
    (metodo, caminho, _), = api.escritas()
    assert (metodo, caminho) == ("POST", "/issues")   # ours, beside the fake


def test_ensaio_recusa_carteira_caida_ou_issue_aberta(tmp_path):
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 10))
    api = _api()
    assert ensaiar(api, "dono", estado / "evolucao.csv",
                   tmp_path / "ensaio", AGORA) == 2
    assert api.chamadas == []          # refused before the API is asked
    _sleeve(estado, "dca", range(0, 12))              # recovered, issue open
    api = _api([_issue_carteiras([_problema()])])
    assert ensaiar(api, "dono", estado / "evolucao.csv",
                   tmp_path / "ensaio", AGORA) == 2
    assert api.escritas() == []


# --- adversarial record: named, never raised, never followed ---------------

def test_registro_corrompido_ausente_e_futuro_por_nome(tmp_path):
    estado = _estado(tmp_path)
    _sleeve(estado, "podre", range(0, 12), ultima="isto-nao-e-data,1,2\n")
    (estado / "sleeves" / "sem_registro").mkdir(parents=True)
    _sleeve(estado, "vazia", [])
    _sleeve(estado, "futura", range(0, 12),
            ultima=f"2026-12-20T18:25:00+00:00,1,1,0,{ROTULO},0,0,0\n")
    pasta = _coorte(estado, {"controle": 11, "sem_fita": None,
                             "truncada": 11, "alheia": 11})
    (pasta / "truncada" / "ciclos.jsonl").write_text(
        '{"chave": "2026-12-20T11:25:00+00:00", "tese": "trun',
        encoding="utf-8")
    (pasta / "alheia" / "ciclos.jsonl").write_text(json.dumps(
        {"chave": _quando(11), "tese": "outra", "rotulo": ROTULO}) + "\n",
        encoding="utf-8")
    saude = verificar(estado / "evolucao.csv", AGORA)
    achados = {p["carteira"]: p["status"] for p in verificar_carteiras(
        estado, saude["instantes"], AGORA)["problemas"]}
    assert achados == {
        "sleeve/podre": "ilegivel", "sleeve/sem_registro": "sem_dados",
        "sleeve/vazia": "sem_dados", "sleeve/futura": "relogio",
        "cohort/sem_fita": "sem_dados", "cohort/truncada": "ilegivel",
        "cohort/alheia": "ilegivel"}


def test_manifesto_corrompido_fuga_e_symlink(tmp_path):
    estado = _estado(tmp_path)
    saude = verificar(estado / "evolucao.csv", AGORA)
    pasta = estado / "coorte_robo"
    pasta.mkdir(parents=True)
    (pasta / "manifesto.json").write_text("{ nao-json", encoding="utf-8")
    (p,) = verificar_carteiras(estado, saude["instantes"],
                               AGORA)["problemas"]
    assert (p["carteira"], p["status"]) == ("cohort/manifesto", "ilegivel")
    (pasta / "manifesto.json").write_text(json.dumps(
        {"teses": ["../fora"], "reguas": [], "rotulo": ROTULO}),
        encoding="utf-8")
    (p,) = verificar_carteiras(estado, saude["instantes"],
                               AGORA)["problemas"]
    assert p["status"] == "ilegivel" and "escape" in p["leitura"]
    (pasta / "manifesto.json").unlink()
    alvo = _sleeve(estado, "real", range(0, 12))
    (estado / "sleeves" / "ligada").symlink_to(alvo.parent,
                                               target_is_directory=True)
    achados = {p["carteira"]: p["status"] for p in verificar_carteiras(
        estado, saude["instantes"], AGORA)["problemas"]}
    assert achados["sleeve/ligada"] == "ilegivel"
    assert achados["cohort/manifesto"] == "sem_dados"


def test_controle_ilegivel_nao_fecha_issue_das_carteiras(tmp_path):
    # Relative silence is unverifiable: the control alert has the
    # human, and an open wallet issue is never closed as "recovered".
    estado = tmp_path / "state"
    estado.mkdir()
    _sleeve(estado, "dca", range(0, 12))
    api = _api([_issue_carteiras([_problema()])])
    assert verificar_e_alertar(api, "dono", estado / "evolucao.csv",
                               AGORA) == 2
    assert [c for _, c, _ in api.escritas()] == ["/issues"]  # control's only


def test_so_a_ultima_linha_e_julgada_e_a_cauda_e_limitada(tmp_path):
    # The declared limit, pinned: megabytes of earlier tape -- corrupt
    # lines included -- are neither read whole nor claimed about; a
    # fresh last line is a recorded cycle, and values inside it are
    # tape validation's slice, not this check's.
    estado = _estado(tmp_path)
    pasta = _coorte(estado, {"controle": 11})
    fita = pasta / "controle" / "ciclos.jsonl"
    fita.write_text(("lixo " + ROTULO + "\n") * 300_000
                    + fita.read_text(), encoding="utf-8")
    assert fita.stat().st_size > 5_000_000
    saude = verificar(estado / "evolucao.csv", AGORA)
    assert verificar_carteiras(estado, saude["instantes"],
                               AGORA)["problemas"] == []
    # A last line past the declared window alerts by name, uncapped never.
    fita.write_text(json.dumps(
        {"chave": _quando(11), "tese": "controle",
         "rotulo": ROTULO * 100_000}) + "\n", encoding="utf-8")
    (p,) = verificar_carteiras(estado, saude["instantes"],
                               AGORA)["problemas"]
    assert p["status"] == "ilegivel"


def test_lista_nao_vista_inteira_alerta_carteira_nomeando(tmp_path):
    # The control's survival-over-tidiness rule, same listing: at
    # least 1,100 open issues, none of them ours in what was seen --
    # a down wallet still gets its mention, dedup named unverified.
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 10))
    outras = [{"number": 1000 + i, "title": f"outra {i}", "state": "open",
               "body": "", "user": {"login": "passer-by"}}
              for i in range(1100)]
    api = _api(outras)
    assert verificar_e_alertar(api, "dono", estado / "evolucao.csv",
                               AGORA) == 1
    (metodo, _, corpo), = api.escritas()
    assert corpo["title"] == TITULO_ISSUE_CARTEIRAS
    assert "Unverified dedup" in corpo["body"]


def test_ciclos_duplicados_do_controle_nao_inflam_a_conta(tmp_path):
    # A control row committed twice is one cycle offered, not two:
    # without this a duplicate row alone could manufacture an alert.
    estado = _estado(tmp_path)
    _sleeve(estado, "dca", range(0, 11))               # one real miss
    saude = verificar(estado / "evolucao.csv", AGORA)
    duplicados = saude["instantes"] + saude["instantes"]
    assert verificar_carteiras(estado, duplicados,
                               AGORA)["problemas"] == []
