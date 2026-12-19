"""Hidden clients + adversarial pass over the 0.7.9 surfaces.

Manual-only user, rigorous technician and hurried user, against the
wallet alert, the cohort tape validation and the offline P2 rules
registered on 2026-12-18. Every defect test below failed on the
0.7.9 base (measured, not assumed):

- a manifesto name with a NUL byte, a sleeve directory whose name is
  not UTF-8, and an unreadable ``sleeves/`` directory each crashed
  the checker with a traceback -- and the wallet check runs BEFORE
  the control issue is written, so one bad wallet tree also killed
  the control alert;
- the aggregated issue had no size bound (500 wallets: 117,794
  characters; one 90,000-character name: 91,936), past the host's
  65,536-character issue-body limit, so the alert write itself
  failed and kept failing;
- the update comment carried wallet names raw (``@mention``,
  backticks, comment markers), the exact markup escape the body
  already refused;
- the tape validator never asked whose tape it was: another
  thesis's tape in a wallet's folder loaded and would trade as
  that wallet; a complete line nested too deep to parse was CUT
  from the file as if it were a crash-truncated append; the whole
  reader let RecursionError and invalid UTF-8 escape unnamed;
- a 429 whose Retry-After used the legal HTTP-date form (or was
  unreadable) fell back to a 1 s backoff -- retrying early into a
  limit whose terms could not be read, the failure the registered
  300 s rule exists to prevent;
- the quantity close accepted negative lot filters the notional
  path refuses; the P2 collector's not-started answer lacked the
  run keys its started answer carries (one JSON shape or the
  other, depending on the day) and let a deep record escape as a
  traceback; and the registered permission table was a plain dict
  any caller could mutate into ``withdrawals_enabled: True``.

All synthetic, offline, fictitious money only. No network, no key,
no live state written (the live-tree identity check reads a copy).
"""
import json
import os
import shutil
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

import pytest
from _offline_exchange import NOW, SPOT_URL, Harness
from test_alerta_cadeia import ApiFalsa

from simulador import coorte_livro
from simulador.alerta_cadeia import AUTOR_DO_WORKFLOW, verificar_e_alertar
from simulador.alerta_carteiras import (
    TITULO_ISSUE_CARTEIRAS,
    corpo_da_issue_carteiras,
    impressao_digital,
    verificar_carteiras,
)
from simulador.evidencia_p2 import coletar_evidencia_p2
from simulador.order_machine import OrderState
from simulador.testnet import (
    GuardContext,
    OrderIntent,
    build_unsigned_quantity_payload,
)

AGORA = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
CONTROLE = [datetime(2026, 12, 20, h, 25, tzinfo=timezone.utc)
            for h in range(12)]
CABECALHO = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
             "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n")
# The host's issue-body limit; a body past it is a refused write.
LIMITE_CORPO = 65_536
FUNDA = "[" * 20_000 + "]" * 20_000


def _csv(caminho, horas):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(CABECALHO + "".join(
        f"2026-12-20T{h:02d}:25:00+00:00,10000,10000,0.0,"
        f"SYNTHETIC-FIXTURE,0,0.0,0.0\n" for h in horas),
        encoding="utf-8")
    return caminho


def _problema(carteira, status="morto", leitura="x" * 200):
    return {"carteira": carteira, "status": status, "codigo": 2,
            "leitura": leitura, "ciclos_perdidos": 9,
            "ultimo_ciclo": None}


def _registro(estado):
    # Empty committed registry (item 17, 2026-12-18): these fixtures
    # judge the tree's own breakage, not a missing registry.
    (estado / "registro_carteiras.json").write_text(
        '{"sleeves": [], "aposentadas": []}', encoding="utf-8")


# --- the checker must never die of the tree it is checking -------------------

def test_nul_in_manifesto_name_alerts_by_name_never_a_traceback(tmp_path):
    estado = tmp_path / "state"
    (estado / "coorte_robo").mkdir(parents=True)
    _registro(estado)
    (estado / "coorte_robo" / "manifesto.json").write_text(
        json.dumps({"teses": ["a\x00b"], "reguas": []}), encoding="utf-8")
    resultado = verificar_carteiras(estado, CONTROLE, AGORA)
    assert [p["status"] for p in resultado["problemas"]] == ["ilegivel"]


def test_non_utf8_sleeve_directory_still_fingerprints_and_alerts(tmp_path):
    estado = tmp_path / "state"
    (estado / "sleeves").mkdir(parents=True)
    _registro(estado)
    os.mkdir(os.fsencode(estado / "sleeves") + b"/bad\xffname")
    resultado = verificar_carteiras(estado, CONTROLE, AGORA)
    assert len(resultado["problemas"]) == 1
    # The fingerprint and the body are the alert; neither may crash
    # on a surrogate the filesystem handed over.
    assert len(impressao_digital(resultado["problemas"])) == 64
    corpo = corpo_da_issue_carteiras(resultado["problemas"], "dono", 1.0)
    assert "\udcff" not in corpo


def test_unreadable_sleeves_directory_is_named_not_raised(tmp_path,
                                                           monkeypatch):
    estado = tmp_path / "state"
    (estado / "sleeves" / "dca").mkdir(parents=True)
    _registro(estado)
    real = Path.iterdir

    def negado(self):
        if self.name == "sleeves":
            raise PermissionError(13, "Permission denied", str(self))
        return real(self)
    monkeypatch.setattr(Path, "iterdir", negado)
    resultado = verificar_carteiras(estado, CONTROLE, AGORA)
    assert [p["carteira"] for p in resultado["problemas"]] == ["sleeves"]
    assert resultado["problemas"][0]["status"] == "ilegivel"


def test_issue_body_fits_the_host_limit_however_many_wallets():
    muitas = [_problema(f"cohort/w{i}") for i in range(500)]
    corpo = corpo_da_issue_carteiras(muitas, "dono", 1.0)
    assert len(corpo) < LIMITE_CORPO
    # Bounded is not silent: how many were left out is in the body,
    # and the fingerprint still covers the whole set.
    assert "400" in corpo
    assert impressao_digital(muitas) in corpo
    longa = [_problema("cohort/" + "n" * 90_000, status="ilegivel",
                       leitura="y")]
    assert len(corpo_da_issue_carteiras(longa, "dono", 1.0)) < LIMITE_CORPO


def test_update_comment_carries_no_mention_or_markup_from_a_name(tmp_path):
    estado = tmp_path / "state"
    _csv(estado / "evolucao.csv", range(12))
    _csv(estado / "sleeves" / "@todos`x" / "evolucao.csv", range(6))
    antiga = {"number": 11, "title": TITULO_ISSUE_CARTEIRAS,
              "state": "open", "user": {"login": AUTOR_DO_WORKFLOW},
              "body": corpo_da_issue_carteiras(
                  [_problema("sleeve/outra")], "dono", 1.0)}
    api = ApiFalsa({("GET", "/issues"): [antiga]})
    codigo = verificar_e_alertar(api, "dono", estado / "evolucao.csv",
                                 agora=AGORA)
    assert codigo == 2
    comentarios = [c[2]["body"] for c in api.escritas()
                   if c[1].endswith("/comments")]
    assert comentarios and "@todos" not in comentarios[0]
    assert "`x" not in comentarios[0]
    # The one mention the alert owes the owner is still there.
    assert comentarios[0].startswith("@dono ")


# --- the cohort tape: whose wallet, and corruption never cut -----------------

def _linha(**muda):
    linha = {"chave": "2026-12-19T00:00:00+00:00", "ciclo": 1,
             "tese": "dca", "eventos": [],
             "carteira_depois": {"caixa_usd": 10_000.0, "posicoes": {},
                                 "cooldowns": {}},
             "valor_total_usd": 10_000.0,
             "taxas_acumuladas_usd": 0.0, "trades_total": 0}
    linha.update(muda)
    return linha


def test_another_thesis_tape_never_trades_as_this_wallet(tmp_path):
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text(json.dumps(_linha()) + "\n", encoding="utf-8")
    with pytest.raises(coorte_livro.ErroReconciliacao, match="tese"):
        coorte_livro.ler_cauda_ciclos(caminho, tese="controle")
    # A line that names no thesis at all is not this wallet either.
    sem = _linha()
    del sem["tese"]
    caminho.write_text(json.dumps(sem) + "\n", encoding="utf-8")
    with pytest.raises(coorte_livro.ErroReconciliacao, match="tese"):
        coorte_livro.ler_cauda_ciclos(caminho, tese="controle")
    # The right wallet, and the unscoped reader, are unchanged.
    caminho.write_text(json.dumps(_linha()) + "\n", encoding="utf-8")
    assert coorte_livro.ler_cauda_ciclos(caminho, tese="dca")[0] == [_linha()]
    assert coorte_livro.ler_cauda_ciclos(caminho)[0] == [_linha()]


def test_live_cohort_copy_loads_identical_with_identity_checked(tmp_path):
    origem = Path(__file__).resolve().parent.parent / "state" / "coorte_robo"
    if not origem.exists():
        pytest.skip("no committed cohort tree in this checkout")
    copia = tmp_path / "coorte_robo"
    shutil.copytree(origem, copia)
    for pasta in sorted(p for p in copia.iterdir() if p.is_dir()):
        fita = pasta / "ciclos.jsonl"
        if not fita.exists():
            continue
        antes = fita.read_bytes()
        com_nome = coorte_livro.ler_todos_ciclos(fita, tese=pasta.name)
        assert com_nome == coorte_livro.ler_todos_ciclos(fita)
        assert fita.read_bytes() == antes       # read-only, byte for byte


def test_complete_line_too_deep_is_corruption_never_cut(tmp_path):
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text(json.dumps(_linha()) + "\n" + FUNDA + "\n",
                       encoding="utf-8")
    tamanho = caminho.stat().st_size
    with pytest.raises(coorte_livro.ErroReconciliacao, match="deep"):
        coorte_livro.ler_cauda_ciclos(caminho)
    # Only a crash-truncated append is redone; this line was whole.
    assert caminho.stat().st_size == tamanho


def test_whole_reader_names_depth_and_bad_utf8(tmp_path):
    caminho = tmp_path / "ciclos.jsonl"
    caminho.write_text(FUNDA + "\n", encoding="utf-8")
    with pytest.raises(coorte_livro.ErroReconciliacao, match="line 1"):
        coorte_livro.ler_todos_ciclos(caminho)
    caminho.write_bytes(b'{"a": "\xff"}\n')
    with pytest.raises(coorte_livro.ErroReconciliacao, match="UTF-8"):
        coorte_livro.ler_todos_ciclos(caminho)


# --- offline P2: the registered rules at their exact edges -------------------

def test_retry_after_http_date_is_honoured_never_a_one_second_guess():
    agora = datetime.fromtimestamp(NOW / 1000, tz=timezone.utc)
    h = Harness()
    h.transport.script_post(
        "rate_limited",
        retry_after=format_datetime(agora + timedelta(seconds=120),
                                    usegmt=True))
    assert h.submit().state == OrderState.FILLED
    assert h.sleeps == [120.0]          # was [1.0]: early into the limit
    # A date past the registered bound stops, exactly like 301 s.
    h = Harness()
    h.transport.script_post(
        "rate_limited",
        retry_after=format_datetime(agora + timedelta(hours=2),
                                    usegmt=True))
    assert h.submit().state == OrderState.REFUSED_BEFORE_SEND
    assert h.sleeps == [] and h.transport.executions == 0


@pytest.mark.parametrize("retry_after", ["later-please", "12x", ""])
def test_unreadable_retry_after_stops_instead_of_guessing(retry_after):
    h = Harness()
    h.transport.script_post("rate_limited", retry_after=retry_after)
    assert h.submit().state == OrderState.REFUSED_BEFORE_SEND
    assert h.sleeps == [] and h.transport.executions == 0


def test_retry_after_exactly_at_the_bound_is_slept():
    h = Harness()
    h.transport.script_post("rate_limited", retry_after="300")
    assert h.submit().state == OrderState.FILLED
    assert h.sleeps == [300.0]


def test_quantity_close_refuses_negative_lot_filters_by_name():
    fechar = OrderIntent(side="sell", symbol="BTCUSDT", notional_usd=400.0,
                         reference="fecha-q", reduce_only=True, quantity="4")
    ctx = GuardContext(cash_usd=9_600.0, existing_position_usd=400.0,
                       existing_position_quantity="4")
    for kw in ({"min_qty": "-5"}, {"min_notional_usd": "-5"}):
        with pytest.raises(ValueError, match="_invalid"):
            build_unsigned_quantity_payload(
                fechar, ctx, SPOT_URL, "100", "0.00001", **kw)


def test_p2_not_started_answers_the_same_json_shape(tmp_path):
    ausente = coletar_evidencia_p2(tmp_path / "nada.jsonl")
    vazio = tmp_path / "registro.jsonl"
    vazio.write_text("", encoding="utf-8")
    presente = coletar_evidencia_p2(vazio)
    assert set(presente) <= set(ausente)
    assert ausente["corrida_inicio"] is None
    assert ausente["registros_fora_da_corrida_excluidos"] == 0
    assert ausente["periodos_com_perda_diaria"] == 0


def test_p2_deep_record_is_a_named_refusal_not_a_traceback(tmp_path):
    caminho = tmp_path / "registro.jsonl"
    caminho.write_text(FUNDA + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="testnet record"):
        coletar_evidencia_p2(caminho)


def test_registered_permission_table_cannot_be_mutated():
    from simulador import credential_guard
    with pytest.raises(TypeError):
        credential_guard.PERMISSION_REQUIRED["withdrawals_enabled"] = True
    assert credential_guard.PERMISSION_REQUIRED["withdrawals_enabled"] is False
