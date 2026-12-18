"""Issue rehearsal: prove the workflow's channel without touching the real one.

No network and nothing live: the host API is a stateful in-memory
fake (issues really open, list and close, so "rehearse twice" and
the non-collision directions are exercised against state, not a
script of expected answers), the clock is fixed, and every CSV is in
``tmp_path``. The workflow file is read as text in the pattern of
``test_alerta_cadeia`` (the project has no YAML dependency; the host
parsing it on push is the real oracle), plus a real parse whenever a
YAML parser happens to be installed. Oracles are hand-built instants
and issue states: healthy is 0.5h old, late 3.5h, dead 8h, against
the running 2.5h/6h thresholds.
"""
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

import simulador.ensaio_alerta as ensaio
from simulador.alerta_cadeia import (
    AUTOR_DO_WORKFLOW,
    TITULO_ISSUE,
    ErroApi,
    issue_de_alerta,
    verificar_e_alertar,
)
from simulador.alerta_ciclo import verificar
from simulador.ensaio_alerta import (
    ROTULO_SINTETICO,
    TITULO_ENSAIO,
    corpo_do_ensaio,
    ensaiar,
    gerar_csv_sintetico,
    issue_de_ensaio,
)

AGORA = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
CABECALHO = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
             "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n")
SAUDAVEL = "2026-12-20T11:30:00+00:00"   # 0.5h old
ATRASADO = "2026-12-20T08:30:00+00:00"   # 3.5h old
MORTO = "2026-12-20T04:00:00+00:00"      # 8h old
RAIZ = Path(__file__).resolve().parent.parent


def _vivo(tmp_path, instante=SAUDAVEL):
    estado = tmp_path / "state"
    estado.mkdir(exist_ok=True)
    caminho = estado / "evolucao.csv"
    caminho.write_text(
        CABECALHO + f"{instante},10000,10000,0.0,,0,0.0,0.0\n",
        encoding="utf-8")
    return caminho


class ApiComEstado:
    """Issues with real state; failures injectable per (method, prefix)."""

    def __init__(self, issues=(), falhas=None, ao_criar=None,
                 post_sem_numero=False):
        self.issues = [dict(i) for i in issues]
        self.chamadas = []
        self.falhas = dict(falhas or {})
        self.ao_criar = ao_criar
        self.post_sem_numero = post_sem_numero
        self._proximo = max([i["number"] for i in self.issues],
                            default=0) + 1

    def pedir(self, metodo, caminho, corpo=None):
        self.chamadas.append((metodo, caminho, corpo))
        for (m, prefixo), vezes in list(self.falhas.items()):
            if metodo == m and caminho.startswith(prefixo) and vezes:
                self.falhas[(m, prefixo)] = vezes - 1
                raise ErroApi(f"{metodo} {caminho}: 403 forbidden")
        if metodo == "GET":
            consulta = parse_qs(urlparse(caminho).query)
            pagina = int(consulta.get("page", ["1"])[0])
            por_pagina = int(consulta.get("per_page", ["100"])[0])
            abertas = [i for i in self.issues
                       if i.get("state", "open") == "open"]
            return abertas[(pagina - 1) * por_pagina:pagina * por_pagina]
        if metodo == "POST" and caminho == "/issues":
            # Created with the workflow token, so the bot is the
            # author -- the identity both dedups now require.
            issue = {"number": self._proximo, "state": "open",
                     "title": corpo["title"], "body": corpo["body"],
                     "user": {"login": AUTOR_DO_WORKFLOW},
                     "comments": []}
            self._proximo += 1
            self.issues.append(issue)
            if self.ao_criar:
                self.ao_criar()
            return {} if self.post_sem_numero else {"number": issue["number"]}
        numero = int(re.search(r"/issues/(\d+)", caminho).group(1))
        issue = next(i for i in self.issues if i["number"] == numero)
        if metodo == "POST":  # comment
            issue.setdefault("comments", []).append(corpo["body"])
            return {}
        issue.update(corpo)  # PATCH: state and/or body
        return {}

    def escritas(self):
        return [c for c in self.chamadas if c[0] != "GET"]


def _real(status="morto", numero=7, estado="open",
          autor=AUTOR_DO_WORKFLOW):
    # Bot author by default, as the workflow token writes it; the
    # title-only fixture was the forgery the authorship fix refuses.
    return {"number": numero, "title": TITULO_ISSUE, "state": estado,
            "user": {"login": autor},
            "body": f"texto\n<!-- alerta-status: {status} -->\n"}


def _ensaio_aberto(numero=5, estado="open", autor=AUTOR_DO_WORKFLOW):
    return {"number": numero, "title": TITULO_ENSAIO, "state": estado,
            "user": {"login": autor},
            "body": "REHEARSAL\n<!-- ensaio-alerta: morto-sintetico -->\n"}


def _ensaiar(api, tmp_path, vivo=None):
    return ensaiar(api, "dono-do-repo", vivo or _vivo(tmp_path),
                   tmp_path / "runner-temp", AGORA)


# --- title, banner, marker: collision impossible by construction --------

def test_titulo_banner_e_marcador_distintos_do_alerta_real():
    assert TITULO_ENSAIO != TITULO_ISSUE
    assert TITULO_ENSAIO.startswith("[REHEARSAL]")
    assert "not a real silence" in TITULO_ENSAIO
    corpo = corpo_do_ensaio(
        {"status": "morto", "leitura": "no cycle for 8.0h"},
        {"status": "ok", "leitura": "last cycle 0.5h ago"}, "dono")
    # The banner is the first thing a reader sees, before the mention.
    assert corpo.startswith("> **REHEARSAL -- this is not a real silence.**")
    assert corpo.index("REHEARSAL") < corpo.index("@dono")
    assert "@dono" in corpo  # the channel under test, on purpose
    assert "<!-- ensaio-alerta: morto-sintetico -->" in corpo
    # The real severity marker never appears, in any form.
    assert "alerta-status" not in corpo
    assert ROTULO_SINTETICO in corpo
    # What it proves and what it does not, in the issue itself.
    assert "POST" in corpo and "only the owner confirming" in corpo
    # Neither lookup can return the other's issue.
    ambas = [_ensaio_aberto(), _real()]
    assert issue_de_alerta(ambas)["number"] == 7
    assert issue_de_ensaio(ambas)["number"] == 5
    assert issue_de_alerta([_ensaio_aberto()]) is None
    assert issue_de_ensaio([_real()]) is None


# --- non-collision, both directions, against the real checker -----------

@pytest.mark.parametrize("instante,codigo", [(ATRASADO, 1), (MORTO, 2)])
def test_ensaio_aberto_nunca_muta_silencio_real(tmp_path, instante, codigo):
    # The failure the redesign exists to prevent: an open rehearsal
    # must not dedup away a real late or dead silence.
    api = ApiComEstado([_ensaio_aberto()])
    assert verificar_e_alertar(api, "dono", _vivo(tmp_path, instante),
                               AGORA) == codigo
    criadas = [c for c in api.escritas() if c[:2] == ("POST", "/issues")]
    assert len(criadas) == 1
    assert criadas[0][2]["title"] == TITULO_ISSUE
    # And the rehearsal issue itself was not written to.
    assert all("/issues/5" not in c[1] for c in api.escritas())


def test_checker_saudavel_nao_fecha_nem_escalona_o_ensaio(tmp_path):
    api = ApiComEstado([_ensaio_aberto()])
    assert verificar_e_alertar(api, "dono", _vivo(tmp_path), AGORA) == 0
    assert api.escritas() == []
    assert api.issues[0]["state"] == "open"  # untouched, not re-armed away


def test_escalada_real_toca_so_a_issue_real(tmp_path):
    api = ApiComEstado([_ensaio_aberto(), _real("atrasado")])
    assert verificar_e_alertar(api, "dono", _vivo(tmp_path, MORTO),
                               AGORA) == 2
    assert api.escritas()  # the real alert did escalate
    assert all("/issues/7" in c[1] for c in api.escritas())


def test_ensaio_nunca_toca_issue_real_aberta(tmp_path):
    # Healthy record, real alert still open (checker has not re-armed
    # yet): the rehearsal refuses and writes nothing at all.
    api = ApiComEstado([_real()])
    assert _ensaiar(api, tmp_path) == 2
    assert api.escritas() == []
    assert api.issues[0]["state"] == "open"


# --- the happy path, twice ------------------------------------------------

def test_ensaio_cria_comenta_e_fecha_na_mesma_rodada(tmp_path):
    vivo = _vivo(tmp_path)
    antes = vivo.read_bytes()
    api = ApiComEstado([_real(estado="closed"),
                        _ensaio_aberto(numero=6, estado="closed")])
    assert _ensaiar(api, tmp_path, vivo) == 0
    assert [(m, c) for m, c, _ in api.escritas()] == [
        ("POST", "/issues"), ("POST", "/issues/8/comments"),
        ("PATCH", "/issues/8")]
    assert api.escritas()[0][2]["title"] == TITULO_ENSAIO
    assert api.escritas()[-1][2] == {"state": "closed"}
    nova = api.issues[-1]
    assert nova["state"] == "closed"
    assert "Not a real silence" in nova["comments"][0]
    assert "never assumed" in nova["comments"][0]
    # Closed history was not touched, and the live record is byte-equal.
    assert all("/issues/6" not in c[1] and "/issues/7" not in c[1]
               for c in api.escritas())
    assert vivo.read_bytes() == antes


def test_ensaio_duas_vezes_seguidas(tmp_path):
    api = ApiComEstado()
    vivo = _vivo(tmp_path)
    assert _ensaiar(api, tmp_path, vivo) == 0
    assert _ensaiar(api, tmp_path, vivo) == 0
    assert [i["number"] for i in api.issues] == [1, 2]
    assert all(i["state"] == "closed" for i in api.issues)


def test_sintetico_rotulado_morto_e_fora_do_estado(tmp_path):
    vivo = _vivo(tmp_path)
    caminho = gerar_csv_sintetico(tmp_path / "runner-temp", vivo, AGORA)
    assert ROTULO_SINTETICO in caminho.name
    assert vivo.parent not in caminho.parents
    texto = caminho.read_text(encoding="utf-8")
    assert texto.count(ROTULO_SINTETICO) == 2  # positions and label column
    # Judged by the real health code: 8h old is dead, exit 2 shape.
    saude = verificar(caminho, AGORA)
    assert saude["status"] == "morto" and saude["idade_horas"] == 8.0


def test_sintetico_dentro_do_estado_e_recusado(tmp_path):
    api = ApiComEstado()
    vivo = _vivo(tmp_path)
    for diretorio in (vivo.parent, vivo.parent / "sub"):
        assert ensaiar(api, "dono", vivo, diretorio, AGORA) == 2
    assert api.escritas() == []
    assert list(vivo.parent.rglob("*SYNTHETIC*")) == []


# --- refusals: no healthy window, no issue --------------------------------

@pytest.mark.parametrize("instante", [ATRASADO, MORTO,
                                      "2026-12-20T13:00:00+00:00"])
def test_vivo_nao_saudavel_recusa_sem_issue(tmp_path, instante):
    # Late, dead and future-clock all refuse, before any API write.
    api = ApiComEstado()
    assert _ensaiar(api, tmp_path, _vivo(tmp_path, instante)) == 2
    assert api.chamadas == []  # health is judged before the API is asked


def test_csv_malformado_vazio_ou_ausente_recusa(tmp_path):
    for nome, conteudo in (("lixo", CABECALHO + "not-a-time,x\n,,,\n"),
                           ("vazio", ""), ("so-cabecalho", CABECALHO)):
        caso = tmp_path / nome
        caso.mkdir()
        vivo = _vivo(caso)
        vivo.write_text(conteudo, encoding="utf-8")
        api = ApiComEstado()
        assert _ensaiar(api, caso, vivo) == 2, nome
        assert api.escritas() == [], nome
    api = ApiComEstado()
    assert _ensaiar(api, tmp_path,
                    tmp_path / "state" / "nao-existe.csv") == 2
    assert api.escritas() == []


def test_ensaio_pre_existente_aberto_recusa(tmp_path):
    # A failed closure of the BOT's own rehearsal: a human looks
    # first; this run closes nothing it did not create.
    api = ApiComEstado([_ensaio_aberto()])
    assert _ensaiar(api, tmp_path) == 2
    assert api.escritas() == []
    assert api.issues[0]["state"] == "open"


def test_pr_com_titulo_de_ensaio_nao_bloqueia(tmp_path):
    pr = dict(_ensaio_aberto(), pull_request={"url": "x"})
    api = ApiComEstado([pr])
    assert _ensaiar(api, tmp_path) == 0


def test_guardas_veem_alem_da_primeira_pagina(tmp_path):
    # 100 unrelated open issues, the open rehearsal on page two: a
    # one-page guard would miss it and post a second rehearsal.
    outras = [{"number": n, "title": f"outra {n}", "state": "open",
               "body": ""} for n in range(10, 110)]
    api = ApiComEstado(outras + [_ensaio_aberto(numero=500)])
    assert _ensaiar(api, tmp_path) == 2
    assert api.escritas() == []


def test_lista_aberta_alem_do_limite_recusa_inverificado(tmp_path):
    # Eleven full pages: completeness unverified, so the rehearsal
    # refuses (the checker, whose silence is the failure, alerts
    # anyway instead -- test_alerta_cadeia).
    muitas = [{"number": n, "title": f"outra {n}", "state": "open",
               "body": ""} for n in range(1, 1101)]
    api = ApiComEstado(muitas)
    assert _ensaiar(api, tmp_path) == 2
    assert api.escritas() == []
    assert len(api.chamadas) == 11  # bounded, never an endless listing


def test_exatamente_1000_abertas_e_lista_inteira_e_ensaia(tmp_path):
    # The old edge: ten full pages were misread as "more than 1,000"
    # and refused a list that had in fact been seen whole. The probe
    # page comes back empty, so the rehearsal proceeds.
    muitas = [{"number": n, "title": f"outra {n}", "state": "open",
               "body": ""} for n in range(1, 1001)]
    api = ApiComEstado(muitas)
    assert _ensaiar(api, tmp_path) == 0
    assert api.issues[-1]["title"] == TITULO_ENSAIO
    assert api.issues[-1]["state"] == "closed"


def test_titulos_exatos_de_terceiro_nao_bloqueiam_nem_sao_tocados(tmp_path):
    # A passer-by holding BOTH exact titles open used to block the
    # rehearsal forever. Authorship, not title, is the guard now:
    # the rehearsal runs, closes only its own issue, and writes
    # nothing to either foreign issue.
    api = ApiComEstado([_ensaio_aberto(numero=5, autor="qualquer-pessoa"),
                        _real(numero=7, autor="qualquer-pessoa")])
    assert _ensaiar(api, tmp_path) == 0
    assert all("/issues/5" not in c[1] and "/issues/7" not in c[1]
               for c in api.escritas())
    assert [i["state"] for i in api.issues[:2]] == ["open", "open"]
    assert api.issues[-1]["state"] == "closed"
    assert issue_de_ensaio(api.issues[:2]) is None
    assert issue_de_alerta(api.issues[:2]) is None


def test_vivo_adoece_durante_fecha_o_ensaio_e_sai_vermelho(tmp_path):
    vivo = _vivo(tmp_path)
    api = ApiComEstado(ao_criar=lambda: _vivo(tmp_path, MORTO))
    assert _ensaiar(api, tmp_path, vivo) == 2
    # The rehearsal never stays open as a fake real alert; the real
    # checker owns the real silence.
    assert api.issues[0]["state"] == "closed"
    assert "morto" in api.issues[0]["comments"][0]


# --- API failures are loud, never swallowed -------------------------------

def test_token_sem_permissao_falha_alto_sem_residuo(tmp_path):
    api = ApiComEstado(falhas={("POST", "/issues"): 99})
    with pytest.raises(ErroApi, match="403"):
        _ensaiar(api, tmp_path)
    assert api.issues == []
    assert not [c for c in api.chamadas if c[0] == "PATCH"]


def test_comentario_falha_mas_fechamento_acontece(tmp_path):
    api = ApiComEstado(falhas={("POST", "/issues/1/comments"): 99})
    with pytest.raises(ErroApi, match="closing comment failed"):
        _ensaiar(api, tmp_path)
    assert api.issues[0]["state"] == "closed"  # no open residue


def test_fechamento_falha_nomeia_a_issue(tmp_path):
    api = ApiComEstado(falhas={("PATCH", "/issues/"): 99})
    with pytest.raises(ErroApi, match=r"#1 .* could NOT be closed"):
        _ensaiar(api, tmp_path)


def test_post_sem_numero_falha_alto(tmp_path):
    api = ApiComEstado(post_sem_numero=True)
    with pytest.raises(ErroApi, match="without a number"):
        _ensaiar(api, tmp_path)


def test_main_sem_ambiente_e_com_falha_de_api(tmp_path, monkeypatch):
    for nome in ("GH_TOKEN", "GITHUB_REPOSITORY",
                 "GITHUB_REPOSITORY_OWNER"):
        monkeypatch.delenv(nome, raising=False)
    # main() reads the real clock, so this one fixture is healthy
    # relative to now, not to the fixed AGORA of the other tests.
    agora_real = datetime.now(timezone.utc).isoformat()
    argumentos = ["--evolucao", str(_vivo(tmp_path, agora_real)),
                  "--diretorio-sintetico", str(tmp_path / "temp")]
    assert ensaio.main(argumentos) == 3
    monkeypatch.setenv("GH_TOKEN", "token-de-teste")
    monkeypatch.setenv("GITHUB_REPOSITORY", "dono/repo")
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", "dono")
    monkeypatch.setattr(
        ensaio, "ApiHost",
        lambda *a, **k: ApiComEstado(falhas={("GET", "/issues"): 99}))
    assert ensaio.main(argumentos) == 3


# --- the workflow says what the design assumes ----------------------------

def _linhas_uteis(texto):
    return "\n".join(linha for linha in texto.splitlines()
                     if not linha.lstrip().startswith("#"))


def test_workflow_manual_separado_e_minimo():
    texto = (RAIZ / ".github/workflows/ensaio-alerta.yml").read_text(
        encoding="utf-8")
    util = _linhas_uteis(texto)
    assert "workflow_dispatch:" in util
    # Manual only: no schedule, no push, no self-dispatch machinery.
    for proibido in ("schedule:", "cron:", "push:", "pull_request:",
                     "dispatches", "agendar-proximo", "sleep",
                     "alerta_cadeia", "alerta-ciclo"):
        assert proibido not in util, proibido
    # Truly minimal: the channel under test, no dispatch capability,
    # no contents write anywhere in the file, comments included.
    assert "contents: read" in util and "issues: write" in util
    assert "actions:" not in util
    assert "contents: write" not in texto
    assert "group: ensaio-alerta-unico" in util
    assert "group: alerta-unico" not in util  # never the checker's group
    assert "cancel-in-progress: false" in util
    timeout = int(re.search(r"timeout-minutes: (\d+)", util).group(1))
    assert 0 < timeout <= 10  # seconds of work, no sleep to cover
    # Synthetic CSV in the runner temp, and no path into the sample
    # state, no cycle, no install, no git write in any useful line.
    assert "$RUNNER_TEMP/ensaio-alerta" in util
    for proibido in ("state/", "simulador.main", "pip install",
                     "git push", "git commit", "git add"):
        assert proibido not in util, proibido
    assert "simulador.ensaio_alerta" in util
    assert "ref: main" in util
    # The checker workflow gained no rehearsal path: the cadence
    # observation cannot be contaminated by this file existing.
    checker = (RAIZ / ".github/workflows/alerta-ciclo.yml").read_text(
        encoding="utf-8")
    assert "ensaio" not in checker


def test_workflow_parseavel_quando_ha_parser():
    # The project has no YAML dependency (test_alerta_cadeia pattern:
    # the host is the real oracle on push); where a parser exists,
    # the structure itself is asserted, not only its text.
    yaml = pytest.importorskip("yaml")
    documento = yaml.safe_load(
        (RAIZ / ".github/workflows/ensaio-alerta.yml").read_text(
            encoding="utf-8"))
    gatilhos = documento.get("on", documento.get(True))
    assert set(gatilhos) == {"workflow_dispatch"}
    assert documento["permissions"] == {"contents": "read",
                                        "issues": "write"}
    assert documento["concurrency"] == {"group": "ensaio-alerta-unico",
                                        "cancel-in-progress": False}
    trabalho = documento["jobs"]["ensaio"]
    assert trabalho["timeout-minutes"] == 10
    assert len(trabalho["steps"]) == 3
