"""Generate state/registro_carteiras.json from the strategy code.

The wallet checker (``simulador.alerta_carteiras``) never imports the
strategy code -- a checker that imports the agent dies of exactly the
broken-strategy failure it exists to report -- so the expected sleeve
roster reaches it as a committed file instead. This script is the one
place that reads both: the roster and its order are ``agente.SLEEVES``
(candidates declared but never live are expected by nobody), an
existing entry's expected-since and every dated retirement are
preserved byte for byte in meaning, a sleeve already recorded is
expected since its own first row, and a sleeve not yet recorded since
now (the checker offers it two control cycles before alerting, so a
registration never false-positives its own birth). A test pins the
committed file to the code, so forgetting to run this after adding a
sleeve is red in CI, not a silent hole.

Retirements are never generated: retiring a wallet is a dated human
decision, written by hand into ``aposentadas`` with its effective
instant and reason, in the same change that switches the wallet off.

    PYTHONPATH=src python scripts/gerar_registro_carteiras.py [--check]

``--check`` writes nothing and exits 1 when the committed roster is
not the code's. Paper trading only.
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from simulador.agente import SLEEVES  # noqa: E402
from simulador.alerta_carteiras import REGISTRO_CARTEIRAS  # noqa: E402

ROTULO = ("paper trading only; expected sleeves generated from the "
          "strategy code by scripts/gerar_registro_carteiras.py; "
          "retirements are dated human decisions, never generated")


def _primeira_linha(estado: Path, nome: str) -> str | None:
    caminho = estado / "sleeves" / nome / "evolucao.csv"
    try:
        with caminho.open(newline="", encoding="utf-8") as f:
            for linha in csv.DictReader(f):
                return linha.get("quando") or None
    except OSError:
        return None
    return None


def gerar(estado: Path, agora: datetime) -> dict:
    caminho = estado / REGISTRO_CARTEIRAS
    anterior = (json.loads(caminho.read_text(encoding="utf-8"))
                if caminho.exists() else {})
    desde = {s["nome"]: s["esperada_desde"]
             for s in anterior.get("sleeves", [])}
    return {
        "rotulo": ROTULO,
        "sleeves": [
            {"nome": nome,
             "esperada_desde": desde.get(nome)
             or _primeira_linha(estado, nome)
             or agora.isoformat()}
            for nome in SLEEVES],
        "aposentadas": anterior.get("aposentadas", []),
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    estado = RAIZ / "state"
    dados = gerar(estado, datetime.now(timezone.utc))
    caminho = estado / REGISTRO_CARTEIRAS
    if "--check" in argv:
        atual = (json.loads(caminho.read_text(encoding="utf-8"))
                 if caminho.exists() else {})
        if [s.get("nome") for s in atual.get("sleeves", [])] != SLEEVES:
            print(f"{REGISTRO_CARTEIRAS}: roster is not agente.SLEEVES; "
                  f"run scripts/gerar_registro_carteiras.py")
            return 1
        print(f"{REGISTRO_CARTEIRAS}: {len(SLEEVES)} sleeves, the "
              f"code's roster exactly")
        return 0
    caminho.write_text(json.dumps(dados, indent=2, ensure_ascii=False)
                       + "\n", encoding="utf-8")
    print(f"wrote {caminho}: {len(dados['sleeves'])} sleeves, "
          f"{len(dados['aposentadas'])} dated retirement(s) preserved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
