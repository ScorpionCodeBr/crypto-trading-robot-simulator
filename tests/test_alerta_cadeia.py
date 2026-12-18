"""Checker chain (R12): cadence we control, alert a human receives.

No network: the host API is a recording fake, sleep is a list, and
the workflow file is read as text (the project has no YAML
dependency, and adding one to test twelve lines would be the tail
wagging the dog; the file is also parsed by the host itself on
push, which is the real YAML oracle). Oracles are hand arithmetic
and hand-built run/issue states, not the module's own formulas.
"""
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from simulador.alerta_cadeia import (
    INTERVALO_SEGUNDOS,
    TITULO_ISSUE,
    ErroApi,
    acao_de_alerta,
    agendar_proximo,
    issue_de_alerta,
    limite_declarado,
    sucessor_necessario,
    verificar_e_alertar,
)

AGORA = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
CABECALHO = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
             "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n")
RAIZ = Path(__file__).resolve().parent.parent


def _evolucao(tmp_path, instante):
    caminho = tmp_path / "evolucao.csv"
    caminho.write_text(CABECALHO + f"{instante},10000,10000,0.0,,0,0.0,0.0\n",
                       encoding="utf-8")
    return caminho


class ApiFalsa:
    """Records every call; answers from a script keyed by (method, prefix)."""

    def __init__(self, respostas=None, falhas=None):
        self.chamadas = []
        self.respostas = respostas or {}
        self.falhas = dict(falhas or {})  # (metodo, prefixo) -> vezes

    def pedir(self, metodo, caminho, corpo=None):
        self.chamadas.append((metodo, caminho, corpo))
        for (m, prefixo), vezes in list(self.falhas.items()):
            if metodo == m and caminho.startswith(prefixo) and vezes:
                self.falhas[(m, prefixo)] = vezes - 1
                raise ErroApi(f"{metodo} {caminho}: boom")
        for (m, prefixo), resposta in self.respostas.items():
            if metodo == m and caminho.startswith(prefixo):
                return resposta
        return None

    def escritas(self):
        return [c for c in self.chamadas if c[0] != "GET"]


def _issue(status="atrasado", numero=7):
    return {"number": numero, "title": TITULO_ISSUE, "state": "open",
            "body": f"texto\n<!-- alerta-status: {status} -->\n"}


# --- the declared bound ---------------------------------------------------

def test_limite_deriva_das_constantes_e_nomeia_o_que_nao_garante():
    # By hand: thresholds 2.5h/6h + one 1h interval = 3.5h / 7h.
    assert INTERVALO_SEGUNDOS == 3600
    limite = limite_declarado()
    assert limite["atrasado_reportado_ate_horas"] == 3.5
    assert limite["morto_reportado_ate_horas"] == 7.0
    assert "not guaranteed" in limite["mais"]


# --- duplicate-chain guard ------------------------------------------------

@pytest.mark.parametrize("status", ["queued", "in_progress", "waiting",
                                    "pending", "requested"])
def test_outro_run_vivo_impede_disparo(status):
    # A schedule that fired during our sleep IS the successor;
    # dispatching beside it is how two chains would be born.
    necessario, _ = sucessor_necessario(
        [{"id": 1, "status": "in_progress"},
         {"id": 2, "status": status}], meu_id=1)
    assert necessario is False


def test_so_eu_e_historico_dispara():
    necessario, _ = sucessor_necessario(
        [{"id": 1, "status": "in_progress"},
         {"id": 2, "status": "completed"},
         {"id": 3, "status": "completed"}], meu_id=1)
    assert necessario is True


def test_cadeia_nunca_cresce_por_auto_disparo():
    # Model of the code's own rule (the host's one-running +
    # one-pending group is the other layer, in the workflow): in
    # every reachable state, a run dispatches only when it is the
    # only live run, and at most one successor -- so self-dispatch
    # alone can never take the chain from one to two.
    for outros in range(4):
        runs = [{"id": 0, "status": "in_progress"}] + [
            {"id": i + 1, "status": "queued"} for i in range(outros)]
        necessario, _ = sucessor_necessario(runs, meu_id=0)
        assert necessario is (outros == 0)


def test_agendar_dorme_o_intervalo_e_dispara_um():
    dormidas = []
    api = ApiFalsa({("GET", "/actions/"): {"workflow_runs": [
        {"id": 1, "status": "in_progress"}]}})
    assert agendar_proximo(api, 1, dormir=dormidas.append) == 0
    assert dormidas == [INTERVALO_SEGUNDOS]
    disparos = [c for c in api.escritas() if "dispatches" in c[1]]
    assert len(disparos) == 1 and disparos[0][2] == {"ref": "main"}


def test_agendar_com_sucessor_vivo_nao_dispara():
    api = ApiFalsa({("GET", "/actions/"): {"workflow_runs": [
        {"id": 1, "status": "in_progress"},
        {"id": 2, "status": "queued"}]}})
    assert agendar_proximo(api, 1, dormir=lambda s: None) == 0
    assert api.escritas() == []


def test_guarda_inverificavel_dispara_mas_falha_alto():
    # Survival over tidiness, never silently: successor dispatched
    # AND a non-zero exit the run shows in red.
    api = ApiFalsa(falhas={("GET", "/actions/"): 1})
    assert agendar_proximo(api, 1, dormir=lambda s: None) == 3
    assert len([c for c in api.escritas() if "dispatches" in c[1]]) == 1


def test_sem_id_do_run_nao_se_confunde_com_o_sucessor():
    # Run id 0 would make the guard read this very run as the
    # successor and the chain would die quietly.
    api = ApiFalsa({("GET", "/actions/"): {"workflow_runs": [
        {"id": 1, "status": "in_progress"}]}})
    assert agendar_proximo(api, 0, dormir=lambda s: None) == 3
    assert len([c for c in api.escritas() if "dispatches" in c[1]]) == 1


def test_disparo_retenta_e_depois_falha_alto():
    api = ApiFalsa({("GET", "/actions/"): {"workflow_runs": []}},
                   falhas={("POST", "/actions/"): 2})
    assert agendar_proximo(api, 1, dormir=lambda s: None) == 0
    api = ApiFalsa({("GET", "/actions/"): {"workflow_runs": []}},
                   falhas={("POST", "/actions/"): 99})
    assert agendar_proximo(api, 1, dormir=lambda s: None) == 4
    assert len([c for c in api.chamadas if "dispatches" in c[1]]) == 3


# --- the alert a human receives -------------------------------------------

def test_silencio_abre_issue_com_mencao_e_sai_vermelho(tmp_path):
    # Last cycle 08:30, now 12:00 -> 3.5h: late, exit 1.
    api = ApiFalsa({("GET", "/issues"): [],
                    ("POST", "/issues"): {"number": 9}})
    codigo = verificar_e_alertar(
        api, "dono-do-repo",
        _evolucao(tmp_path, "2026-12-20T08:30:00+00:00"), AGORA)
    assert codigo == 1
    (metodo, caminho, corpo), = api.escritas()
    assert (metodo, caminho) == ("POST", "/issues")
    assert corpo["title"] == TITULO_ISSUE
    assert "@dono-do-repo" in corpo["body"]  # the part that notifies
    assert "What to check" in corpo["body"]
    assert "<!-- alerta-status: atrasado -->" in corpo["body"]


def test_silencio_ja_reportado_nao_faz_spam(tmp_path):
    api = ApiFalsa({("GET", "/issues"): [_issue("atrasado")]})
    assert verificar_e_alertar(
        api, "dono", _evolucao(tmp_path, "2026-12-20T08:30:00+00:00"),
        AGORA) == 1
    assert api.escritas() == []


def test_atrasado_que_vira_morto_escala_uma_vez(tmp_path):
    # Last cycle 04:00, now 12:00 -> 8h: dead, exit 2.
    api = ApiFalsa({("GET", "/issues"): [_issue("atrasado")]})
    assert verificar_e_alertar(
        api, "dono", _evolucao(tmp_path, "2026-12-20T04:00:00+00:00"),
        AGORA) == 2
    metodos = [(m, c) for m, c, _ in api.escritas()]
    assert metodos == [("PATCH", "/issues/7"),
                       ("POST", "/issues/7/comments")]
    assert "alerta-status: morto" in api.escritas()[0][2]["body"]
    assert "@dono" in api.escritas()[1][2]["body"]
    # And with the marker updated, the next dead check writes nothing.
    saude = {"status": "morto", "codigo": 2}
    assert acao_de_alerta(saude, _issue("morto")) == "nada"


def test_recuperacao_fecha_e_rearma(tmp_path):
    api = ApiFalsa({("GET", "/issues"): [_issue("morto")]})
    assert verificar_e_alertar(
        api, "dono", _evolucao(tmp_path, "2026-12-20T11:30:00+00:00"),
        AGORA) == 0
    assert api.escritas()[-1] == ("PATCH", "/issues/7",
                                  {"state": "closed"})


def test_saudavel_sem_issue_nao_escreve_nada(tmp_path):
    api = ApiFalsa({("GET", "/issues"): []})
    assert verificar_e_alertar(
        api, "dono", _evolucao(tmp_path, "2026-12-20T11:30:00+00:00"),
        AGORA) == 0
    assert api.escritas() == []


def test_pr_com_o_mesmo_titulo_nao_e_a_issue():
    pr = dict(_issue(), pull_request={"url": "x"})
    assert issue_de_alerta([pr]) is None
    assert issue_de_alerta([pr, _issue(numero=8)])["number"] == 8


def test_falha_do_canal_de_alerta_nunca_e_engolida(tmp_path):
    api = ApiFalsa({("GET", "/issues"): []},
                   falhas={("POST", "/issues"): 1})
    with pytest.raises(ErroApi):
        verificar_e_alertar(
            api, "dono",
            _evolucao(tmp_path, "2026-12-20T04:00:00+00:00"), AGORA)


# --- the workflow says what the code assumes ------------------------------

def test_workflow_coerente_com_a_cadeia():
    texto = (RAIZ / ".github/workflows/alerta-ciclo.yml").read_text(
        encoding="utf-8")
    assert 'cron: "50 * * * *"' in texto          # bootstrap kept
    assert "workflow_dispatch:" in texto
    assert "group: alerta-unico" in texto          # guard layer one
    assert "cancel-in-progress: false" in texto
    assert "contents: read" in texto               # cannot touch state/
    assert "contents: write" not in texto
    assert "actions: write" in texto and "issues: write" in texto
    assert "if: ${{ always() }}" in texto          # chain survives red
    assert "verificar-e-alertar" in texto and "agendar-proximo" in texto
    # Check before sleep: the alert step comes first in the file.
    assert texto.index("verificar-e-alertar") < texto.index("agendar-proximo")
    # Timeout must cover the sleep it contains, with room for work
    # and retries, and stay far under the host's 6h default.
    timeout = int(re.search(r"timeout-minutes: (\d+)", texto).group(1))
    assert INTERVALO_SEGUNDOS / 60 < timeout <= 120
    # The checker never runs a cycle and installs nothing.
    assert "simulador.main" not in texto and "pip install" not in texto
