"""Hidden rigorous clients of 0.5.0 (2026-12-18): the defects the
three personas actually hit, each reproduced before the fix.

- Technical: NaN liquidity/volume/age passed the anti-scam filter
  APPROVED (every NaN comparison is False); infinity passed too;
  text crashed it. One malformed DEX pair killed the whole search.
  Snapshot shape (string item, missing coin, boolean price) crashed
  raw or passed. No --version.
- Hurried: --days 0/-5 exited 0 with 0.0 scores; empty --coins
  exited 0; --coins bitcoin,bitcoin printed bitcoin twice with two
  different synthetic scores; a mistyped snapshot path tracebacked.
- Manual-only: GOOD_FIRST_ISSUES sent newcomers to already-fixed
  work; ARCHITECTURE claimed no writes outside results/.

The live cycle is deliberately untouched: its --days and coin list
do not pass through the new reading-command validation.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from simulador import __version__  # noqa: E402
from simulador.antigolpe import avaliar_risco  # noqa: E402
from simulador.data import carregar_snapshot  # noqa: E402
from simulador import dex  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
BOM = dict(liquidez_usd=50_000, volume_24h=5_000, idade_par_dias=30,
           variacao_24h_pct=5, market_cap=1e6, fdv=1e6, tx_24h=100)


def _cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "simulador.main", *args], cwd=RAIZ,
        env={"PYTHONPATH": str(RAIZ / "src"), "PATH": "/usr/bin:/bin"},
        capture_output=True, text=True, timeout=60)


@pytest.mark.parametrize("campo", sorted(BOM))
@pytest.mark.parametrize("valor", [float("nan"), float("inf"),
                                   float("-inf"), "abc", True])
def test_antigolpe_recusa_nao_finito_por_nome(campo, valor):
    r = avaliar_risco({**BOM, campo: valor})
    assert not r["aprovado"]
    assert any(campo in m and "finite" in m
               for m in r["motivos_reprovacao"])


def test_antigolpe_bom_continua_aprovado_e_ausente_continua_alerta():
    assert avaliar_risco(BOM)["aprovado"]
    r = avaliar_risco({**BOM, "liquidez_usd": None})
    assert r["aprovado"] and r["alertas"]  # unknown warns, as before


def test_par_dex_malformado_nao_mata_a_busca(monkeypatch):
    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"pairs": [
                {"priceUsd": "abc"}, "string", {"liquidity": "x"},
                {"chainId": "solana", "priceUsd": "1.5",
                 "liquidity": {"usd": 50000}, "volume": {"h24": 5000}},
                {"priceUsd": "NaN", "liquidity": {"usd": "Infinity"}},
            ]}

    import types
    falso = types.SimpleNamespace(get=lambda url, timeout: Resp())
    monkeypatch.setitem(sys.modules, "requests", falso)
    pares = dex._buscar("https://example.invalid", 5)
    assert len(pares) == 2  # readable + non-finite (rejected by name)
    assert not avaliar_risco(pares[1].como_dicionario())["aprovado"]
    assert dex._buscar("https://example.invalid", 0) == []


@pytest.mark.parametrize("dados", [
    {"series": ["oops"]},
    {"series": [{"fonte": "s", "precos": [1] * 40}]},
    {"series": [{"moeda": 123, "fonte": "s", "precos": [1] * 40}]},
    {"series": [{"moeda": "x", "fonte": "s", "precos": [True] * 40}]},
    {"series": [{"moeda": "x", "fonte": "s", "precos": "40"}]},
    {"series": {"x": 1}},
])
def test_snapshot_malformado_recusa_nomeada(tmp_path, dados):
    p = tmp_path / "s.json"
    p.write_text(json.dumps(dados))
    with pytest.raises(ValueError):
        carregar_snapshot(p)


def test_version_e_erros_de_cli_sem_traceback():
    r = _cli("--version")
    assert r.returncode == 0 and __version__ in r.stdout
    assert f'version = "{__version__}"' in (RAIZ / "pyproject.toml").read_text()
    for args, trecho in (
            (("score", "--demo", "--days", "0"), "at least 1"),
            (("score", "--demo", "--days", "-5"), "at least 1"),
            (("score", "--demo", "--coins", ""), "empty"),
            (("score", "--demo", "--coins", "bitcoin,bitcoin"), "repeats"),
            (("backtest", "--snapshot", "/nonexistent.json"), "refused")):
        r = _cli(*args)
        assert r.returncode != 0, args
        assert trecho in (r.stdout + r.stderr), args
        assert "Traceback" not in (r.stdout + r.stderr), args


def test_ciclo_nao_passa_pela_validacao_de_leitura():
    fonte = (RAIZ / "src/simulador/main.py").read_text()
    ciclo = fonte.split("def _cmd_ciclo")[1].split("def _cmd_")[0]
    assert "validar_moedas=True" not in ciclo
    assert '"--days", type=int, default=40' in fonte  # cycle's own


def test_documentos_sem_frases_mortas():
    gfi = (RAIZ / "GOOD_FIRST_ISSUES.md").read_text()
    assert "Document the five sleeves" not in gfi and "0.2.0" not in gfi
    arq = (RAIZ / "ARCHITECTURE.md").read_text()
    assert "Twenty live models" in arq
    assert "No writes outside" not in arq.split("Rewritten")[0]
    assert "not yet measured" not in (RAIZ / "STRATEGY.md").read_text()
