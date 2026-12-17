"""Denominators, generated document and version stay in agreement."""
import re
from pathlib import Path

from simulador import __version__
from simulador.reguas import (PORTOES_DECLARADOS, ROBO_PRONTO_PARA_PORTAO,
                              SIMULADOR_V1, gerar_markdown, resumo)

RAIZ = Path(__file__).resolve().parents[1]


def test_slices_are_unique_named_and_verifiable():
    for fatias in (SIMULADOR_V1, ROBO_PRONTO_PARA_PORTAO):
        assert len({f.codigo for f in fatias}) == len(fatias)
        for f in fatias:
            assert f.nome and len(f.criterio) > 30, f.codigo
            assert f.estado in ("closed", "open", "blocked")
            if f.estado != "open":
                assert f.evidencia, f"{f.codigo}: closed/blocked needs evidence"


def test_percent_is_a_plain_count_and_blocked_is_not_closed():
    for fatias in (SIMULADOR_V1, ROBO_PRONTO_PARA_PORTAO):
        r = resumo(fatias)
        assert r["fechadas"] == sum(f.estado == "closed" for f in fatias)
        assert r["total"] == len(fatias)
        assert r["pct"] == round(100.0 * r["fechadas"] / r["total"], 1)


def test_clocks_and_owner_acts_are_gates_never_slices():
    nomes = " ".join(f.nome.lower() for f in
                     SIMULADOR_V1 + ROBO_PRONTO_PARA_PORTAO)
    for proibido in ("30 live days", "14 testnet days", "real-money decision",
                     "identity verification"):
        assert proibido not in nomes
    portoes = " ".join(n + d for n, d in PORTOES_DECLARADOS)
    for esperado in ("P1", "P2", "7 consecutive", "express",
                     "'workflow' scope"):
        assert esperado in portoes


def test_generated_document_matches_code():
    assert (RAIZ / "REGUAS.md").read_text(encoding="utf-8") == gerar_markdown()


def test_one_consistent_version():
    pyproject = (RAIZ / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'^version = "([^"]+)"', pyproject, re.M).group(1) \
        == __version__


def test_roadmaps_current_in_both_languages():
    for nome in ("ROADMAP.md", "ROADMAP.pt-BR.md"):
        texto = (RAIZ / nome).read_text(encoding="utf-8")
        assert "REGUAS.md" in texto and "2026-12-17" in texto
        assert "07/12/2026, 06:22" not in texto  # expired checkboxes gone
