"""Backtest --gravar-snapshot never writes over a record of the sample.

Proven on a copy of the live state before this fix: ``backtest
--demo --days 60 --gravar-snapshot state/estado.json`` exited 0 and
replaced the main wallet state with snapshot JSON; the same held for
``state/sleeves/buy_and_hold/estado.json`` and
``state/registro_carteiras.json``.  ``--gravar-snapshot`` had no
record fence -- the same defect class closed for ``--saida`` in
0.7.17/0.7.18/0.7.19 via
``simulador.autoavaliacao._recusar_saida_nos_registros``.  These run
the real CLI in demo mode (synthetic, offline) with its working
directory on a fake state tree.  Fictitious data only, no internet.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"

_HIST = (
    "quando,moeda,acao,preco,score,motivo,taxas_usd,valor_usd\n"
    "2026-12-06T00:00:00Z,cardano,compra,1.0,80.0,ok,14.8,1600.0\n"
)
_EVOL = (
    "quando,caixa_usd,valor_total_usd,retorno_pct,posicoes,"
    "trades_total,taxas_acumuladas_usd\n"
    "2026-12-06T00:00:00Z,8400.0,9985.2,-0.15,cardano,1,14.8\n"
)


def _estado(tmp_path: Path) -> Path:
    state = tmp_path / "state"
    (state / "sleeves" / "buy_and_hold").mkdir(parents=True)
    (state / "coorte_robo" / "controle").mkdir(parents=True)
    (state / "historico.csv").write_text(_HIST, encoding="utf-8")
    (state / "evolucao.csv").write_text(_EVOL, encoding="utf-8")
    (state / "estado.json").write_text('{"caixa_usd": 8400.0}',
                                       encoding="utf-8")
    (state / "registro_carteiras.json").write_text("[]",
                                                   encoding="utf-8")
    (state / "sleeves" / "buy_and_hold" / "estado.json").write_text(
        '{"caixa_usd": 2000.0}', encoding="utf-8")
    (state / "coorte_robo" / "controle" / "fita.csv").write_text(
        "quando,valor\n", encoding="utf-8")
    return state


_ALVOS = (
    "sleeves/buy_and_hold/estado.json",
    "sleeves/buy_and_hold/novo.json",
    "coorte_robo/controle/fita.csv",
    "registro_carteiras.json",
    "estado.json",
)


def _cli_backtest(tmp_path: Path, gravar_snapshot: Path):
    env = {**os.environ, "PYTHONPATH": str(SRC)}
    return subprocess.run(
        [sys.executable, "-m", "simulador.main", "backtest",
         "--demo", "--days", "60",
         "--gravar-snapshot", str(gravar_snapshot)],
        capture_output=True, text=True, env=env, timeout=120,
        cwd=tmp_path)


@pytest.mark.parametrize("alvo", _ALVOS)
def test_backtest_recusa_gravar_snapshot_sobre_registro_da_amostra(
        tmp_path: Path, alvo: str):
    state = _estado(tmp_path)
    destino = state / alvo
    antes = destino.read_bytes() if destino.exists() else None
    r = _cli_backtest(tmp_path, destino)
    assert r.returncode != 0
    saida = r.stdout + r.stderr
    assert "never a record of the sample" in saida
    assert "--gravar-snapshot is a new snapshot file" in saida
    depois = destino.read_bytes() if destino.exists() else None
    assert depois == antes


def test_backtest_gravar_snapshot_fora_dos_registros_segue_valendo(
        tmp_path: Path):
    state = _estado(tmp_path)
    destino = tmp_path / "snapshots" / "s.json"
    r = _cli_backtest(tmp_path, destino)
    assert r.returncode == 0, r.stdout + r.stderr
    assert destino.exists()
    dados = json.loads(destino.read_text(encoding="utf-8"))
    assert "series" in dados
    assert (state / "estado.json").read_text(
        encoding="utf-8") == '{"caixa_usd": 8400.0}'
    assert (state / "sleeves" / "buy_and_hold" / "estado.json"
            ).read_text(encoding="utf-8") == '{"caixa_usd": 2000.0}'
    assert (state / "registro_carteiras.json").read_text(
        encoding="utf-8") == "[]"
