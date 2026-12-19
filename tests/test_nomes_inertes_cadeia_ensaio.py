"""Wallet names inert in the chain log and the rehearsal refusal.

The named DATED_QUEUE slice (2026-12-18): the wallet issue body and
its update comment already owed a wallet name ``nome_seguro`` and a
list cap, but the checker log printed ``problema['carteira']`` raw
and the rehearsal refusal joined raw names without a cap. A name is
text read from a tree -- a sleeve directory or the cohort manifesto
-- so raw meant terminal escapes, a forged OK line through an
embedded newline, mentions and backticks in a log, and a refusal
as long as the tree (measured on the base: 3,000 failing wallets
refused in 93,144 characters on one line). Worse, found by the
giant-name fixture itself: a manifesto name past the filesystem's
component limit raised ``OSError`` out of ``Path.is_symlink``,
outside the wallet reader's wrap, and crashed the whole checker --
control alert included, since wallets are judged before any issue
write -- instead of alerting that wallet by name.

The caps are the established ones, with one deliberate divergence
in count only: every displayed name is ``nome_seguro`` (80
characters, controls and markup inert), and the rehearsal lists at
most ``PROBLEMAS_LISTADOS`` (100) with the omitted count named, as
the issue and the manual CLI already do. The checker log still
names EVERY failing wallet, one bounded line each, because the
issue body and update comment promise exactly that ("the checker
log names every one") and a log has no 65,536-character host limit
to fit; capping it too would leave the omitted wallets named
nowhere. Linear in the wallets the checker already read.

Every fixture is synthetic (``SYNTHETIC-FIXTURE`` in its rows), in
``tmp_path``, against the recording API fake and the same fixed
clock as ``test_alerta_carteiras``: control hourly at :25 from
00:25 to 11:25 on 2026-12-20, "now" 12:00, so the control is
healthy (0.6h) and a manifesto wallet with no tape is
``sem_dados``, code 2. No network, no cycle, no live write; the one
real-tree test works on a frozen copy.
"""
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from test_alerta_cadeia import ApiFalsa

from simulador.alerta_cadeia import verificar_e_alertar
from simulador.alerta_carteiras import (
    PROBLEMAS_LISTADOS,
    nome_seguro,
    verificar_carteiras,
)
from simulador.alerta_ciclo import verificar
from simulador.ensaio_alerta import ensaiar

AGORA = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
CABECALHO = ("quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
             "trades_total,taxas_acumuladas_usd,funding_acumulado_usd\n")
ROTULO = "SYNTHETIC-FIXTURE"
RAIZ = Path(__file__).resolve().parent.parent


def _estado(tmp_path, nomes=()):
    """Healthy control plus a manifesto naming tapeless wallets."""
    estado = tmp_path / "state"
    (estado / "coorte_robo").mkdir(parents=True)
    (estado / "evolucao.csv").write_text(
        CABECALHO + "".join(
            f"2026-12-20T{h:02d}:25:00+00:00,10000,10000,0.0,"
            f"{ROTULO},0,0.0,0.0\n" for h in range(12)),
        encoding="utf-8")
    # The committed registry (item 17, 2026-12-18), empty: these
    # fixtures judge recorded wallets; the registry's own tests are
    # test_registro_carteiras.
    (estado / "registro_carteiras.json").write_text(
        '{"sleeves": [], "aposentadas": []}', encoding="utf-8")
    if nomes:
        (estado / "coorte_robo" / "manifesto.json").write_text(
            json.dumps({"rotulo": ROTULO, "teses": list(nomes),
                        "reguas": []}), encoding="utf-8")
    return estado


def _sleeve_morta(estado, nome):
    # Last seen 05:25: six missed control cycles, stopped.
    alvo = estado / "sleeves" / nome / "evolucao.csv"
    alvo.parent.mkdir(parents=True)
    alvo.write_text(
        CABECALHO + f"2026-12-20T05:25:00+00:00,10000,10000,0.0,"
                    f"{ROTULO},0,0.0,0.0\n", encoding="utf-8")


def _api():
    return ApiFalsa({("GET", "/issues"): [],
                     ("POST", "/issues"): {"number": 11}})


def _cadeia(estado, capsys):
    api = _api()
    codigo = verificar_e_alertar(api, "dono",
                                 estado / "evolucao.csv", AGORA)
    return codigo, api, capsys.readouterr()


def _ensaio(estado, capsys):
    api = _api()
    codigo = ensaiar(api, "dono", estado / "evolucao.csv",
                     estado.parent / "sintetico", AGORA)
    return codigo, api, capsys.readouterr()


# --- the chain log: inert names, every wallet, bounded lines ------------

def test_log_da_cadeia_nome_inerte(tmp_path, capsys):
    # Escape + mention + backticks, an embedded newline forging a
    # healthy line, a bidi override, a lone surrogate from a corrupt
    # manifesto, and an escape in a real sleeve directory name.
    estado = _estado(tmp_path, ["\x1b[31m@dono`x`",
                                "a\nOK [ok] forjado",
                                "\u202eb", "c\udcff"])
    _sleeve_morta(estado, "\x1b[2Japaga")
    codigo, api, saida = _cadeia(estado, capsys)
    assert codigo == 2
    assert "\x1b" not in saida.out and "@dono`" not in saida.out
    assert "\nOK [ok] forjado" not in saida.out
    assert "\u202e" not in saida.out and "\udcff" not in saida.out
    # Hand-rendered through the established rule: controls and
    # `<>@ become "?", the rest of the name stays readable.
    assert "ALERT [sem_dados] cohort/?[31m?dono?x?: " in saida.out
    assert "ALERT [sem_dados] cohort/a?OK [ok] forjado: " in saida.out
    assert "ALERT [sem_dados] cohort/?b: " in saida.out
    assert "ALERT [sem_dados] cohort/c?: " in saida.out
    assert "ALERT [morto] sleeve/?[2Japaga: " in saida.out
    # One line per wallet, never a forged extra line.
    assert saida.out.count("ALERT [") == 5
    corpo = api.escritas()[0][2]["body"]
    assert "\x1b" not in corpo  # the issue already owed this; kept


def test_nome_gigante_alerta_em_vez_de_derrubar_a_cadeia(tmp_path, capsys):
    # The base crashed here: OSError (file name too long) out of
    # is_symlink, before the control's own alert could be written.
    estado = _estado(tmp_path, ["x" * 100_000])
    codigo, api, saida = _cadeia(estado, capsys)
    assert codigo == 2
    # 80 characters exactly: "cohort/" + 70 + "...", by hand.
    assert f"ALERT [ilegivel] cohort/{'x' * 70}...: " in saida.out
    assert "x" * 71 not in saida.out
    assert len(saida.out) < 1_000
    assert "cannot read ciclos.jsonl (OSError)" in saida.out
    (escrita,) = api.escritas()  # the wallet issue still went out
    assert len(escrita[2]["body"]) < 65_536


def test_log_nomeia_todas_e_a_issue_lista_o_teto(tmp_path, capsys):
    # The promise in the issue body, pinned: 105 failing wallets,
    # 100 listed there with 5 named as omitted, every one in the log.
    total = PROBLEMAS_LISTADOS + 5
    estado = _estado(tmp_path, [f"tese_{i:03d}" for i in range(total)])
    codigo, api, saida = _cadeia(estado, capsys)
    assert codigo == 2
    assert saida.out.count("ALERT [sem_dados] cohort/tese_") == total
    assert f"cohort/tese_{total - 1:03d}:" in saida.out
    corpo = api.escritas()[0][2]["body"]
    assert "and 5 more failing wallet(s) not listed" in corpo
    assert "the checker log names every one" in corpo
    assert f"tese_{total - 1:03d}" not in corpo


# --- the rehearsal refusal: inert, capped, omitted count honest ---------

def test_recusa_do_ensaio_nome_inerte_e_gigante(tmp_path, capsys):
    estado = _estado(tmp_path, ["\x1b[31m@dono`x`", "a\nOK forjado",
                                "x" * 100_000])
    codigo, api, saida = _ensaio(estado, capsys)
    assert codigo == 2
    assert api.chamadas == []  # refused before the API, as before
    assert "\x1b" not in saida.err and "\nOK forjado" not in saida.err
    assert "[sem_dados] cohort/?[31m?dono?x?" in saida.err
    assert f"[ilegivel] cohort/{'x' * 70}..." in saida.err
    assert "x" * 71 not in saida.err
    assert len(saida.err) < 1_000
    assert saida.err.count("\n") == 1  # one refusal, one line


@pytest.mark.parametrize("total,omitidas", [
    (PROBLEMAS_LISTADOS, 0),        # exactly the cap: all listed
    (PROBLEMAS_LISTADOS + 1, 1),    # one past it: one named omitted
    (PROBLEMAS_LISTADOS + 400, 400),
])
def test_recusa_do_ensaio_teto_e_contagem(tmp_path, capsys,
                                          total, omitidas):
    estado = _estado(tmp_path, [f"tese_{i:04d}" for i in range(total)])
    codigo, api, saida = _ensaio(estado, capsys)
    assert codigo == 2 and api.chamadas == []
    assert saida.err.count("[sem_dados] cohort/tese_") == \
        min(total, PROBLEMAS_LISTADOS)
    if omitidas:
        assert (f"and {omitidas} more failing wallet(s) not listed "
                f"(cap {PROBLEMAS_LISTADOS}); the checker log names "
                f"every one") in saida.err
        assert f"tese_{PROBLEMAS_LISTADOS:04d}" not in saida.err
    else:
        assert "not listed" not in saida.err
        assert f"tese_{total - 1:04d}" in saida.err


# --- equivalence: normal names byte-identical to the base ----------------

# Printable, no markup, at most 80 rendered characters -- including
# an exactly-80 wallet ("cohort/" + 73), an accented name and a
# space: the boundary of what nome_seguro must not touch.
NORMAIS = ["controle", "reversao", "a" * 73, "ação_queda", "com espaco"]


def _problemas(estado):
    saude = verificar(estado / "evolucao.csv", AGORA)
    return verificar_carteiras(estado, saude["instantes"],
                               AGORA)["problemas"]


def test_nomes_normais_log_byte_identico(tmp_path, capsys):
    estado = _estado(tmp_path, NORMAIS)
    _sleeve_morta(estado, "dca")
    problemas = _problemas(estado)
    codigo, _api_feita, saida = _cadeia(estado, capsys)
    assert codigo == 2
    # The base's whole stdout, rebuilt with its own raw formatting.
    esperado = (
        "OK [ok] last cycle 0.6h ago\n"
        + "".join(f"ALERT [{p['status']}] {p['carteira']}: "
                  f"{p['leitura']}\n" for p in problemas)
        + "wallet alert issue opened: #11\n"
          "Paper trading only; no real money is at stake in this "
          "alert.\n")
    assert saida.out == esperado and saida.err == ""


def test_nomes_normais_recusa_byte_identica(tmp_path, capsys):
    estado = _estado(tmp_path, NORMAIS)
    _sleeve_morta(estado, "dca")
    problemas = _problemas(estado)
    codigo, api, saida = _ensaio(estado, capsys)
    assert codigo == 2 and api.chamadas == []
    # The base's refusal, verbatim, raw join included.
    detalhe = "; ".join(f"[{p['status']}] {p['carteira']}"
                        for p in problemas)
    assert saida.err == (
        f"REHEARSAL REFUSED: wallets are not provably healthy "
        f"({detalhe}): refusing -- a rehearsal never runs beside a "
        f"real wallet failure, and no issue was written\n")
    assert saida.out == ""


def test_nome_seguro_corta_antes_de_varrer_sem_mudar_nada():
    # The display cap is applied before the per-character scan now
    # (a manifesto name can run to the manifesto's 1 MiB cap, and
    # the log, body and refusal each render it); the base's whole-
    # string implementation, kept verbatim as the oracle, must agree
    # on every boundary -- the mapping is one character to one, so
    # what is cut was never going to be shown.
    def base(nome):
        limpo = "".join(
            c if c.isprintable() and c not in "`<>@" else "?"
            for c in nome)
        if len(limpo) > 80:
            limpo = limpo[:77] + "..."
        return limpo or "?"

    casos = ["", "a", "\x1b", "ação", "x" * 79, "x" * 80, "x" * 81,
             "x" * 100_000, "\x1b@`<>ç" * 30,
             "x" * 76 + "\x1b" + "y" * 50,   # control at the cut
             "x" * 77 + "\x1b" + "y" * 50,   # control just past it
             "x" * 80 + "\x1b", "c\udcff" * 60]
    for caso in casos:
        assert nome_seguro(caso) == base(caso), repr(caso[:90])


def test_copia_congelada_do_vivo_nomes_intactos(tmp_path, capsys):
    # Every live wallet name is a fixed point of nome_seguro, so the
    # log and the refusal render the live tree exactly as the base
    # did; and the chain over the frozen copy prints the base's raw
    # line for whatever wallet is down that day (none, ordinarily).
    vivo = RAIZ / "state"
    if not (vivo / "coorte_robo" / "manifesto.json").exists():
        pytest.skip("clean checkout without state")
    copia = tmp_path / "state"
    shutil.copytree(vivo, copia)
    manifesto = json.loads(
        (copia / "coorte_robo" / "manifesto.json").read_text())
    carteiras = [f"sleeve/{p.name}" for p in (copia / "sleeves").iterdir()
                 if p.is_dir()] + [
        f"cohort/{nome}" for nome in
        manifesto["teses"] + manifesto["reguas"]]
    assert carteiras and all(nome_seguro(c) == c for c in carteiras)
    ultimo = max(verificar(copia / "evolucao.csv", AGORA)["instantes"])
    agora = ultimo + timedelta(minutes=30)
    saude = verificar(copia / "evolucao.csv", agora)
    problemas = verificar_carteiras(
        copia, saude["instantes"], agora)["problemas"]
    codigo = verificar_e_alertar(_api(), "dono",
                                 copia / "evolucao.csv", agora)
    saida = capsys.readouterr().out
    assert codigo == max([0] + [p["codigo"] for p in problemas])
    for p in problemas:
        assert (f"ALERT [{p['status']}] {p['carteira']}: "
                f"{p['leitura']}\n") in saida
    if not problemas:
        assert saida == (
            "OK [ok] last cycle 0.5h ago\n"
            "no issue write needed (healthy)\n"
            "Paper trading only; no real money is at stake in this "
            "alert.\n")
