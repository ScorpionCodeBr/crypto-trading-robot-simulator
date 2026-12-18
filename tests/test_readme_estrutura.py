"""The manuals describe the package that exists (2026-12-18).

A clean-clone demo that day found the structure list naming 11
modules in English and 10 in Portuguese while `src/simulador/` held
51, the prerequisites after the command block they gate, and an
unquoted `.[dev]` that breaks in zsh.  These tests keep the list
honest mechanically: every module appears in both structure
sections, no module that does not exist is named there, the count
matches, and the quickstart states what you need before it tells
you to clone.  They read files only; no network.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MODULOS = {p.name for p in (RAIZ / "src" / "simulador").glob("*.py")
           if p.name != "__init__.py"}
MANUAIS = (("README.md", "## Structure", "modules"),
           ("README.pt-BR.md", "## Estrutura", "módulos"))


def _secao(texto: str, titulo: str) -> str:
    inicio = texto.index(titulo)
    fim = texto.index("\n## ", inicio + 1)
    return texto[inicio:fim]


def test_estrutura_lista_todos_os_modulos_e_so_eles():
    for nome, titulo, palavra in MANUAIS:
        secao = _secao((RAIZ / nome).read_text(encoding="utf-8"), titulo)
        citados = set(re.findall(r"`(\w+\.py)`", secao))
        # The test file itself is cited by path, not as a module.
        citados = {c for c in citados if not c.startswith("test_")}
        assert citados == MODULOS, (
            f"{nome}: missing {sorted(MODULOS - citados)}, "
            f"stale {sorted(citados - MODULOS)} -- update the "
            "structure section in the same change that adds or "
            "removes a module")
        assert f"{len(MODULOS)} {palavra}" in secao


def test_pre_requisitos_antes_do_bloco_e_dev_com_aspas():
    for nome, _, _ in MANUAIS:
        texto = (RAIZ / nome).read_text(encoding="utf-8")
        clone = texto.index("git clone")
        antes = texto[:clone]
        assert "Python 3.10" in antes.split("## ")[-1], nome
        assert "**git**" in antes.split("## ")[-1], nome
        assert 'pip install -e ".[dev]"' in texto, nome
        assert "pip install -e .[dev]" not in texto, nome
        # The editable install makes the prefix redundant; the manual
        # must not demand it command by command again.
        assert "PYTHONPATH=src python3 -m simulador.painel" not in texto


def test_coorte_mencionada_com_honestidade_e_comando():
    en = (RAIZ / "README.md").read_text(encoding="utf-8")
    pt = (RAIZ / "README.pt-BR.md").read_text(encoding="utf-8")
    for texto in (en, pt):
        assert "python3 -m simulador.relatorio_coorte" in texto
        assert "ROBOT_COHORT.md" in texto
    assert "no model has proved anything" in en
    assert "nenhum modelo provou nada" in pt
    assert "12 teses" in pt and "não** é a P1" in pt
