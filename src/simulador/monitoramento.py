"""Lean monitoring: structured events and cycle health, no dashboard stack.

An hourly fictitious cycle does not need a metrics server, a dashboard
and an alert manager. It needs (a) every trade and limit event as one
JSON object a human or a loop can grep, and (b) an honest answer to
"is the cycle alive?" — including the dead-man case where the cycle
simply stopped and nobody was told.

Pure functions: events are built and serialised here; WHERE they are
written or sent is the caller's decision (this module touches no file,
no network, no live state).

Health thresholds are ours: cadence is hourly and the largest gap
measured in the live sample up to 2026-12-17 was 1.74h, so >2.5h
without a cycle is late (beyond observed jitter) and >6h is presumed
dead (six missed cycles is not jitter, it is a stopped system).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

SEVERIDADES = ("info", "alerta", "critico")
CADENCIA_ESPERADA_HORAS = 1.0
ATRASADO_HORAS = 2.5
MORTO_HORAS = 6.0

_ACOES_TRADE = ("compra", "venda", "short")


def evento(tipo: str, severidade: str = "info", modelo: str = "",
           quando: datetime | str | None = None, **dados) -> dict:
    """One structured event. Unknown severity is an error, not a guess."""
    if severidade not in SEVERIDADES:
        raise ValueError(f"severity {severidade!r} not in {SEVERIDADES}")
    if isinstance(quando, datetime):
        quando = quando.isoformat()
    return {"quando": quando or datetime.now(timezone.utc).isoformat(),
            "tipo": tipo, "severidade": severidade, "modelo": modelo,
            "dados": dados}


def eventos_pos_trade(decisoes: list[dict], modelo: str = "") -> list[dict]:
    """Post-trade events from one cycle's (or one run's) decisions.

    Stops and shadow-relevant closes are alerts, ordinary trades and
    funding are info, "parado" rows are not events (the CSV already
    keeps them; alerting on standing still is noise).
    """
    eventos = []
    for d in decisoes:
        acao = d.get("acao")
        if acao in _ACOES_TRADE:
            motivo = str(d.get("motivo", ""))
            eh_stop = "stop" in motivo.lower()
            eventos.append(evento(
                "stop" if eh_stop else "trade",
                "alerta" if eh_stop else "info", modelo,
                quando=d.get("quando") or None, moeda=d.get("moeda"),
                acao=acao, preco=d.get("preco"),
                valor_usd=d.get("valor_usd"), taxas_usd=d.get("taxas_usd"),
                motivo=motivo))
        elif acao == "funding":
            eventos.append(evento(
                "funding", "info", modelo, quando=d.get("quando") or None,
                moeda=d.get("moeda"), valor_usd=d.get("valor_usd"),
                motivo=str(d.get("motivo", ""))))
    return eventos


def eventos_de_sombra(eventos_sombra: list[dict], modelo: str = "") -> list[dict]:
    """Shadow risk events in the same envelope (kill = critical)."""
    saida = []
    for e in eventos_sombra:
        critico = e.get("tipo") == "sombra_kill_switch"
        dados = {k: v for k, v in e.items()
                 if k not in ("tipo", "quando", "sombra")}
        saida.append(evento(e.get("tipo", "sombra"),
                            "critico" if critico else "alerta", modelo,
                            quando=e.get("quando"), sombra=True, **dados))
    return saida


def saude_do_ciclo(instantes: list[datetime], agora: datetime,
                   cadencia_horas: float = CADENCIA_ESPERADA_HORAS) -> dict:
    """Is the hourly cycle alive? Gaps, missed cycles, dead-man status.

    No timestamps at all is ``sem_dados`` — never "healthy". A future
    timestamp is flagged as clock trouble instead of a negative age.
    """
    if not instantes:
        return {"status": "sem_dados", "ciclos": 0,
                "leitura": "no cycle timestamps: health is unknown, "
                           "not good"}
    ordenados = sorted(instantes)
    ultimo = ordenados[-1]
    idade_h = (agora - ultimo).total_seconds() / 3600
    lacunas = [(b - a).total_seconds() / 3600
               for a, b in zip(ordenados, ordenados[1:], strict=False)]
    maior = max(lacunas) if lacunas else None
    # Missed = whole cadences skipped inside gaps beyond 1.5x cadence.
    perdidos = sum(max(0, round(g / cadencia_horas) - 1)
                   for g in lacunas if g > 1.5 * cadencia_horas)
    if idade_h < 0:
        status, leitura = "relogio", (
            f"last cycle is {-idade_h:.1f}h in the FUTURE: clock or "
            "timezone trouble, do not trust ages until fixed")
    elif idade_h > MORTO_HORAS:
        status, leitura = "morto", (
            f"no cycle for {idade_h:.1f}h (> {MORTO_HORAS}h): presumed "
            "stopped — this is the alert that must reach a human")
    elif idade_h > ATRASADO_HORAS:
        status, leitura = "atrasado", (
            f"last cycle {idade_h:.1f}h ago (> {ATRASADO_HORAS}h, beyond "
            "observed jitter)")
    else:
        status, leitura = "ok", f"last cycle {idade_h:.1f}h ago"
    return {"status": status, "leitura": leitura,
            "ciclos": len(ordenados), "ultimo_ciclo": ultimo.isoformat(),
            "idade_horas": round(idade_h, 2),
            "maior_lacuna_horas": round(maior, 2) if maior else None,
            "ciclos_perdidos_estimados": perdidos,
            "cadencia_esperada_horas": cadencia_horas}


def evento_de_saude(saude: dict, modelo: str = "",
                    agora: datetime | None = None) -> dict | None:
    """Health as an event — only when there is something to act on."""
    if saude["status"] == "ok":
        return None
    severidade = "critico" if saude["status"] in ("morto", "sem_dados") \
        else "alerta"
    return evento(f"ciclo_{saude['status']}", severidade, modelo,
                  quando=agora, **{k: v for k, v in saude.items()
                                   if k != "status"})


def resumo_alertas(eventos: list[dict]) -> dict:
    """Counts by severity/type plus the actionable (non-info) events."""
    por_severidade: dict[str, int] = {}
    por_tipo: dict[str, int] = {}
    for e in eventos:
        por_severidade[e["severidade"]] = por_severidade.get(e["severidade"], 0) + 1
        por_tipo[e["tipo"]] = por_tipo.get(e["tipo"], 0) + 1
    return {"total": len(eventos), "por_severidade": por_severidade,
            "por_tipo": por_tipo,
            "acionaveis": [e for e in eventos if e["severidade"] != "info"]}


def serializar_jsonl(eventos: list[dict]) -> str:
    """One JSON object per line; the caller decides where it goes."""
    return "".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n"
                   for e in eventos)


def instantes_de_linhas(linhas: list[dict], campo: str = "quando"
                        ) -> list[datetime]:
    """Timestamps from evolucao/historico-shaped rows; bad rows skipped
    and countable by the caller (len in vs len out), never invented."""
    saida = []
    for linha in linhas:
        texto = str(linha.get(campo, ""))
        try:
            quando = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        except ValueError:
            continue
        if quando.tzinfo is None:
            quando = quando.replace(tzinfo=timezone.utc)
        saida.append(quando)
    return saida


