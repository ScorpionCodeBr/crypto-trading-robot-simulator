"""The validation demo on a short valid snapshot (2026-12-18 hunt).

A 40-day snapshot ran every diagnostic and then died with a
traceback: the lookahead cut was hard-coded at day 80. The demo is a
reader's front door, so a valid input must finish and an unreadable
one must refuse by name. Fictitious money only.
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DEMO = RAIZ / "scripts" / "demo_validacao_risco.py"


def _modulo():
    spec = importlib.util.spec_from_file_location("demo_validacao", DEMO)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_cut_unchanged_on_the_usual_snapshot_and_safe_on_short_ones():
    from simulador.data import SeriePrecos
    corte = _modulo()._dia_corte
    def series(dias):
        return [SeriePrecos("a", [100.0] * dias, "sintetico")]
    assert corte(series(121)) == 80      # the published demo, unchanged
    assert corte(series(82)) == 80
    assert corte(series(40)) == 38
    assert corte(series(32)) == 30


def test_short_valid_snapshot_finishes_without_traceback(tmp_path):
    dados = json.loads((RAIZ / "data" / "recorded"
                        / "binance-20coins-121d-2026-12-15.json").read_text())
    dados["series"] = [{**s, "precos": s["precos"][-40:]}
                       for s in dados["series"][:5]]
    curto = tmp_path / "short40.json"
    curto.write_text(json.dumps(dados))
    r = subprocess.run([sys.executable, str(DEMO), "--snapshot", str(curto)],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    assert "cut at day 38" in r.stdout
    assert "Traceback" not in r.stderr


def test_missing_snapshot_refuses_by_name(tmp_path):
    r = subprocess.run(
        [sys.executable, str(DEMO), "--snapshot", str(tmp_path / "no.json")],
        capture_output=True, text=True, timeout=60)
    assert r.returncode != 0
    assert "Refused: cannot read snapshot" in (r.stdout + r.stderr)
    assert "Traceback" not in r.stderr
