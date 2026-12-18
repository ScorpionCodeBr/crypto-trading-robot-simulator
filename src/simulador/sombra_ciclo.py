"""Shadow breakers and shadow risk, actually recorded every cycle.

Integration fix of 2026-12-17. The parallel fronts built data circuit
breakers (qualidade_dados.py) and shadow risk limits (risco_sombra.py)
as tested libraries, but nothing called them: a shadow that never
runs records nothing, and slices S16/S18 would have been closed on a
demo. This module wires both into the hourly cycle in shadow mode
only:

- ``registrar_qualidade_sombra`` judges the cycle's series with
  ``modo="sombra"`` -- it blocks NOTHING, changes no decision and
  therefore cannot break the running P1 sample -- and appends what
  the breakers WOULD have refused to ``state/qualidade_sombra.csv``
  (one summary row per cycle, plus one row per coin that was not
  clean; the per-coin "staleness unknown" alert every cycle would
  drown the signal, so clean coins are counted, not listed).
- ``registrar_risco_sombra`` evaluates each model's shadow daily-loss
  limit and kill switch on its recorded evolution, keeping the shadow
  state per model in ``state/risco_sombra.json`` (incremental: only
  the newest cycle is judged, a repeated cycle is skipped, a shadow
  kill never re-arms itself). The live wallets are never touched.

Turning either one active would change which trades happen inside a
pre-registered sample: that is a dated owner decision for a new
sample, never a side effect of this wiring. A failure in here must
not kill the cycle either -- main.py catches, prints an alert and
lets the sample continue, because the shadow exists to observe the
sample, not to endanger it. Paper trading only.
"""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from simulador.estado_atomico import escrever_json_atomico
from simulador.qualidade_dados import OK, avaliar_ciclo
from simulador.risco_sombra import avaliar_risco_sombra, estado_sombra_inicial

_CAMPOS = ["quando", "moeda", "estado", "modo", "bloqueou", "motivos",
           "alertas"]


def registrar_qualidade_sombra(series, caminho: Path, agora: str) -> dict:
    qualidade = avaliar_ciclo(series, modo="sombra",
                              agora=datetime.fromisoformat(agora))
    linhas = qualidade.linhas_log()
    sujas = [l for l in linhas if l["estado"] != OK or l["moeda"] == "_ciclo"]
    limpas = sum(1 for l in linhas if l["estado"] == OK
                 and l["moeda"] != "_ciclo")
    resumo = {"moeda": "_resumo", "estado": OK, "modo": "sombra",
              "bloqueou": False,
              "motivos": (f"{limpas} moedas limpas, "
                          f"{len(qualidade.por_moeda) - limpas} teriam sido "
                          "recusadas/quarentenadas; sombra bloqueia nada"),
              "alertas": ""}
    # Same cycle again (fitas_idempotentes.py): the exact instant
    # was never the retry's shape -- every invocation mints a fresh
    # agora, so a cycle every wallet refuses still doubled this
    # tape. Identity is the wallets' own guard, read from a bounded
    # tail; any wallet behind records the observation.
    from simulador.fitas_idempotentes import recusa_observacao
    recusa = recusa_observacao(caminho, agora)
    if recusa:
        # The field fits the case now (named queue 2026-12-18): a
        # future record returned duplicado_ignorado True beside a
        # motivo saying "not simply a duplicate".  This return is
        # only printed in production and the skip already happened,
        # so nothing that decides can break; a real duplicate keeps
        # its field, observacao_recusada says "skipped" either way.
        return {"limpas": limpas,
                "recusadas_ou_quarentena": len(qualidade.por_moeda) - limpas,
                "pausaria_ciclo": qualidade.pausar_ciclo,
                "pausaria_entradas": qualidade.pausar_entradas,
                "modo": "sombra",
                "duplicado_ignorado": recusa["recusa"] == "duplicado",
                "observacao_recusada": True, "recusa": recusa["recusa"],
                "motivo": recusa["motivo"]}
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = not caminho.exists() or caminho.stat().st_size == 0
    with caminho.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=_CAMPOS)
        if novo:
            w.writeheader()
        for linha in [resumo, *sujas]:
            w.writerow({"quando": agora,
                        **{c: linha.get(c, "") for c in _CAMPOS[1:]}})
    # Coins only: the "_ciclo" summary row rides along in `sujas` for
    # the log, and counting it inflated the refused-coin number by one
    # whenever the cycle itself had a motive (found 2026-12-17).
    return {"limpas": limpas,
            "recusadas_ou_quarentena": len(qualidade.por_moeda) - limpas,
            "pausaria_ciclo": qualidade.pausar_ciclo,
            "pausaria_entradas": qualidade.pausar_entradas, "modo": "sombra"}


def _pontos(pasta: Path) -> list[tuple[datetime, float]]:
    caminho = pasta / "evolucao.csv"
    if not caminho.exists():
        return []
    with caminho.open(newline="", encoding="utf-8") as f:
        return sorted((datetime.fromisoformat(r["quando"]),
                       float(r["valor_total_usd"]))
                      for r in csv.DictReader(f) if r.get("quando"))


def registrar_risco_sombra(state_dir: Path, agora: str) -> dict:
    caminho = state_dir / "risco_sombra.json"
    # Recovery, not a bare loads (2026-12-18): the write below is
    # atomic WITH backups, but the read ignored them, so one
    # corrupt shadow file alerted every cycle forever.
    from simulador.estado_atomico import carregar_com_recuperacao
    registro, _origem = carregar_com_recuperacao(caminho)
    pastas = [("controle", state_dir)]
    sleeves = state_dir / "sleeves"
    if sleeves.is_dir():
        pastas += [(p.name, p) for p in sorted(sleeves.iterdir())
                   if (p / "estado.json").exists()]
    eventos_novos = []
    for nome, pasta in pastas:
        pontos = _pontos(pasta)
        if not pontos:
            continue
        anterior = registro.get(nome, {})
        if anterior.get("ultimo_ciclo") == pontos[-1][0].isoformat():
            continue  # same cycle again: the shadow already judged it
        resultado = avaliar_risco_sombra(
            pontos, pontos[-1][1], pontos[-1][0],
            anterior.get("estado") or estado_sombra_inicial())
        registro[nome] = {
            "estado": resultado["estado"],
            "ultimo_ciclo": pontos[-1][0].isoformat(),
            "drawdown_pico_pct": resultado["drawdown_pico_pct"],
            "perda_24h_pct": resultado["perda_24h_pct"],
            "nota": "sombra: registra o que teria feito; carteira viva "
                    "intacta, ligar exige decisao datada",
        }
        eventos_novos += [{"modelo": nome, **e}
                          for e in resultado["eventos"]]
    escrever_json_atomico(caminho, registro)
    return {"modelos": len(registro), "eventos_novos": eventos_novos,
            "quando": agora}
