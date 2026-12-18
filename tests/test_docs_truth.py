"""Roadmaps name exactly the slices the rulers leave open.

On 2026-12-18 both roadmaps still listed, in the present tense, a safe
push waiting on a workflow token and other slices REGUAS.md had since
closed or redefined.  This locks the one mechanically checkable claim:
the open-slice codes named in each roadmap are derived from
``simulador.reguas``, so closing or reopening a slice fails here until
both roadmaps follow.  Prose around the codes stays free.
"""
import re
from pathlib import Path

from simulador.reguas import ROBO_PRONTO_PARA_PORTAO, SIMULADOR_V1

RAIZ = Path(__file__).resolve().parents[1]
ANCORAS = (("ROADMAP.md", "Open slices today:"),
           ("ROADMAP.pt-BR.md", "Fatias abertas hoje:"))


def test_roadmaps_name_exactly_the_open_slices():
    abertas = {f.codigo for f in SIMULADOR_V1 + ROBO_PRONTO_PARA_PORTAO
               if f.estado != "closed"}
    for nome, ancora in ANCORAS:
        texto = (RAIZ / nome).read_text(encoding="utf-8")
        assert ancora in texto, f"{nome}: open-slice line missing"
        trecho = texto.split(ancora, 1)[1].split("`REGUAS.md`", 1)[0]
        citados = set(re.findall(r"\b[SR]\d{2}\b", trecho))
        assert citados == abertas, (
            f"{nome}: names {sorted(citados)}, rulers leave "
            f"{sorted(abertas)} open -- update the roadmap in the same "
            "change that moves a slice")
