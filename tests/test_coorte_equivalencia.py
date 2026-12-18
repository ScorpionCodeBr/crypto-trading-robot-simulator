"""P1 untouched, proved: one full live cycle with and without the cohort.

The same fixture cycle (series, funding, book, instant all frozen)
runs in two empty trees, cohort on and cohort off by its environment
switch. Outside ``state/coorte_robo/`` the trees must be identical,
byte for byte, except the wall-clock stamps the live code writes for
itself (``atualizado_em``, the self-assessment's "Updated at") --
the same criterion the speed front proved. A cohort forced to
explode must leave the live cycle persisted and the self-assessment
written. Offline; fictitious money.
"""
import datetime as _datetime
import json
import os
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from _coorte_fixture import gravar_livro, series

from simulador import main as main_mod

AGORA = _datetime.datetime(2026, 12, 19, tzinfo=_datetime.timezone.utc)


class _RelogioFixo(_datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return AGORA


def _rodar_ciclo(raiz: Path, *, coorte: bool, explodir: bool = False):
    raiz.mkdir(parents=True, exist_ok=True)
    ss = series()
    args = SimpleNamespace(coins="fixture", days=40, demo=False,
                           estado="state/estado.json",
                           historico="state/historico.csv")

    def livro_fixture(series_, caminho, agora, http_get=None):
        gravar_livro(Path(caminho).parent, series_, agora)
        return {"gravadas": len(series_), "ok": len(series_), "lacunas": 0}

    remendos = [
        patch.object(main_mod, "_carregar_series",
                     lambda *a: (series(), [s.moeda for s in ss])),
        patch("simulador.data.buscar_funding_rates_com_fonte",
              lambda moedas: ({}, {})),
        patch("simulador.funding_liquidado.coletar_liquidado",
              lambda *a, **k: {"fixture": True}),
        patch("simulador.livro_sombra.registrar_livro_sombra", livro_fixture),
        patch.object(_datetime, "datetime", _RelogioFixo),
        patch.dict(os.environ,
                   {} if coorte else {"SIMULADOR_COORTE_ROBO": "0"}),
    ]
    if explodir:
        def explode(*a, **k):
            raise RuntimeError("fixture explosion")
        remendos.append(patch("simulador.coorte_robo.rodar_coorte", explode))
    if coorte:
        os.environ.pop("SIMULADOR_COORTE_ROBO", None)
    anterior = Path.cwd()
    try:
        os.chdir(raiz)
        for remendo in remendos:
            remendo.start()
        try:
            main_mod._cmd_ciclo(args)
        finally:
            for remendo in reversed(remendos):
                remendo.stop()
    finally:
        os.chdir(anterior)


def _arvore(raiz: Path) -> dict:
    saida = {}
    for caminho in sorted(raiz.rglob("*")):
        if not caminho.is_file() or caminho.suffix == ".lock":
            continue
        relativo = caminho.relative_to(raiz).as_posix()
        texto = caminho.read_text(encoding="utf-8", errors="ignore")
        texto = re.sub(r'"atualizado_em": "[^"]*"',
                       '"atualizado_em": "<relogio>"', texto)
        texto = re.sub(r"Updated at: .*", "Updated at: <relogio>", texto)
        saida[relativo] = texto
    return saida


def test_cycle_with_and_without_the_cohort_is_identical_outside_it(tmp_path):
    com, sem = tmp_path / "com", tmp_path / "sem"
    _rodar_ciclo(sem, coorte=False)
    _rodar_ciclo(com, coorte=True)
    arvore_com, arvore_sem = _arvore(com), _arvore(sem)
    da_coorte = {k for k in arvore_com if k.startswith("state/coorte_robo/")}
    assert da_coorte                       # the cohort really ran
    assert "state/coorte_robo/manifesto.json" in da_coorte
    assert {k: v for k, v in arvore_com.items() if k not in da_coorte} \
        == arvore_sem
    # And the live sample in the cohort tree is a real, persisted cycle.
    estado = json.loads((com / "state/estado.json").read_text())
    assert estado["ciclos"] == 1
    assert (com / "state/autoavaliacao.md").exists()


def test_cohort_exploding_never_ends_the_live_cycle(tmp_path, capsys):
    _rodar_ciclo(tmp_path / "x", coorte=True, explodir=True)
    saida = capsys.readouterr().out
    assert "ALERT: simulated robot cohort failed" in saida
    assert json.loads((tmp_path / "x/state/estado.json").read_text()
                      )["ciclos"] == 1
    assert (tmp_path / "x/state/autoavaliacao.md").exists()
    assert (tmp_path / "x/state/sleeves/buy_and_hold/estado.json").exists()


def test_demo_cycle_never_births_the_cohort(tmp_path):
    raiz = tmp_path / "demo"
    raiz.mkdir()
    args = SimpleNamespace(coins="fixture", days=40, demo=True,
                           estado="state/estado.json",
                           historico="state/historico.csv")
    anterior = Path.cwd()
    try:
        os.chdir(raiz)
        with patch.object(main_mod, "_carregar_series",
                          lambda *a: (series(fonte="sintetico"), [])), \
                patch("simulador.data.buscar_funding_rates_com_fonte",
                      lambda moedas: ({}, {})), \
                patch("simulador.funding_liquidado.coletar_liquidado",
                      lambda *a, **k: {}), \
                patch.object(_datetime, "datetime", _RelogioFixo):
            main_mod._cmd_ciclo(args)
    finally:
        os.chdir(anterior)
    assert not (raiz / "state/coorte_robo").exists()
