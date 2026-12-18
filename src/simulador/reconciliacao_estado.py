"""History replayed against state, divergences named (slice S17).

Atomic writes (estado_atomico.py) stop a crash from truncating the
state; this read-only checker answers the other half: does the state
still agree with the history that supposedly produced it? It replays
the recorded long trades into quantities (buy: gross minus fee; sell:
net plus fee, the accounting agente.py and teses_torneio.py both use),
recounts trades and fees, and compares all three with ``estado.json``
and the last ``evolucao.csv`` row. Every disagreement is named with
both numbers; nothing is auto-fixed and no file is touched.

Honest limits, in the output itself:

- Cash and shorts ARE replayed since 2026-12-18 (buy -gross, short
  +(gross-fee), long sell +net, short close -buy-back, funding and
  its corrections at face value), with the residual printed next to
  a declared tolerance (cash is saved rounded to cents every cycle
  while funding carries 4 decimals, so up to half a cent per cycle
  of rounding is real, not a divergence). Where the history itself
  is missing an event -- a position with no recorded opening, a
  second short opened over a reproduced one (the unrecorded stops
  of the early sample), a sale of nothing -- the model is named
  NOT reproducible with the reason, never force-fitted: measured
  on the live state that day, 17 of 20 models reproduced to cents
  and the other three were exactly those early unrecorded events.
  A short close records `valor_usd` as |profit| in agente.py
  (take-profit/score), so the buy-back is rebuilt from the
  reproduced quantity x price + recorded fee; a short stop records
  the buy-back itself and is taken at face value.
- Quantities were rounded to 6 decimals when traded and row values to
  cents, so the comparison carries a declared tolerance (the larger
  of 1e-4 coins and US$ 1 of the last recorded price). Dust the engine
  deletes on a trim (at most its minimum trade size) is treated as
  closed, as the engine treats it.
- Legacy residue is labelled, not hidden: positions with no recorded
  trade at all (the pre-P0.5 case in OPERACAO.md) are reported as
  legacy, because history is not rewritten to make a checker green.

    PYTHONPATH=src python -m simulador.reconciliacao_estado [--state state]

Exit 0 only when every model reconciles; any named divergence exits
1 (2026-12-18: it printed DIVERGE and exited 0, so a script saw
success -- and no workflow, cycle or script in this repository calls
it, checked before the change).  The live record therefore exits 1
while its known early unrecorded events stand: a known divergence is
still a divergence, named above, never auto-fixed.  ``--json`` keeps
stdout pure JSON and names the exit on stderr.

Paper trading only.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

from simulador import __version__
from simulador.config import Config
from simulador.estado_atomico import loads_finito
from simulador.teses_torneio import TRADE_MINIMO_USD


def _ler_csv(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    with caminho.open(newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r.get("quando")]


def _numero(bruto) -> float | None:
    """A finite float, or None.  NaN compares False against every
    tolerance, so float() alone let a nan history row reconcile
    "ok" with a nan residual (2026-12-18 hunt); a malformed cell
    raised and killed the whole checker, every other model too."""
    try:
        valor = float(bruto or 0.0)
    except (TypeError, ValueError):
        return None
    return valor if math.isfinite(valor) else None


def reconciliar_modelo(nome: str, pasta: Path) -> dict:
    try:
        historico = _ler_csv(pasta / "historico.csv")
        evolucao = _ler_csv(pasta / "evolucao.csv")
    except (UnicodeDecodeError, csv.Error, OSError) as erro:
        return {"modelo": nome, "ok": False,
                "divergencias": [f"tape unreadable ({type(erro).__name__}: "
                                 f"{erro}); this model only, the rest "
                                 "of the record still reconciles"]}
    caminho_estado = pasta / "estado.json"
    if not caminho_estado.exists():
        return {"modelo": nome, "ok": False,
                "divergencias": ["estado.json ausente"]}
    bruto = caminho_estado.read_bytes()
    try:
        estado = loads_finito(bruto.decode("utf-8"))
        if not isinstance(estado, dict):
            raise ValueError("not a JSON object")
    except (ValueError, UnicodeDecodeError, RecursionError) as erro:
        return {"modelo": nome, "ok": False,
                "divergencias": [f"estado.json unreadable or non-finite "
                                 f"({erro})"],
                "sha256_estado": hashlib.sha256(bruto).hexdigest()}
    posicoes = estado.get("posicoes", {})
    if not isinstance(posicoes, dict) or any(
            not isinstance(v, dict) or _numero(v.get("qtd")) is None
            for v in posicoes.values()):
        return {"modelo": nome, "ok": False,
                "divergencias": ["posicoes is not a map of finite "
                                 "quantities; refusing to reconcile "
                                 "against it"],
                "sha256_estado": hashlib.sha256(bruto).hexdigest()}

    quantidades: dict[str, float] = {}
    ultimos_precos: dict[str, float] = {}
    aberturas: set[str] = set()
    divergencias, rotulos, irreproduzivel = [], [], []
    trades = 0
    taxas = 0.0
    caixa = Config().capital_inicial
    poeira_destruida = 0.0
    for r in historico:
        acao, moeda = r.get("acao"), r.get("moeda")
        preco, valor, taxa = (_numero(r.get("preco")),
                              _numero(r.get("valor_usd")),
                              _numero(r.get("taxas_usd")))
        if preco is None or valor is None or taxa is None:
            divergencias.append(
                f"linha de {r.get('quando')} ({acao} {moeda}) tem "
                "numero ilegivel ou nao finito (preco="
                f"{r.get('preco')!r}, valor_usd={r.get('valor_usd')!r}, "
                f"taxas_usd={r.get('taxas_usd')!r}); nao reproduzida, "
                "nunca aprovada em silencio")
            irreproduzivel.append(f"linha nao finita/ilegivel em "
                                  f"{r.get('quando')}")
            continue
        taxas += taxa
        if moeda and preco > 0 and acao not in ("funding", "funding_correcao"):
            ultimos_precos[moeda] = preco
        if acao in ("compra", "venda", "short"):
            trades += 1
        if acao in ("funding", "funding_correcao"):
            caixa += valor
            continue
        if acao not in ("compra", "venda", "short") or not moeda or preco <= 0:
            continue
        qtd = quantidades.get(moeda, 0.0)
        if acao == "compra":
            aberturas.add(moeda)
            if qtd < 0:
                irreproduzivel.append(
                    f"compra de {moeda} sobre short reproduzido aberto "
                    f"em {r.get('quando')} (fechamento nao registrado)")
                qtd = 0.0
            quantidades[moeda] = qtd + (valor - taxa) / preco
            caixa -= valor
        elif acao == "short":
            aberturas.add(moeda)
            if qtd != 0.0:
                irreproduzivel.append(
                    f"short de {moeda} aberto sobre posicao reproduzida "
                    f"({qtd:.6f}) em {r.get('quando')}: o fechamento "
                    "anterior nao esta no historico (stops antigos so "
                    "moviam o caixa)")
            quantidades[moeda] = -(valor - taxa) / preco
            caixa += valor - taxa
        elif qtd < 0:
            # Short close. A stop records the buy-back; take-profit
            # and score closes record |profit| as valor_usd, so the
            # buy-back is rebuilt from quantity x price + fee.
            motivo = r.get("motivo") or ""
            caixa -= (valor if "short stop" in motivo
                      else round(-qtd * preco + taxa, 2))
            quantidades[moeda] = 0.0
        elif qtd > 0:
            restante = qtd - (valor + taxa) / preco
            caixa += valor
            if restante * preco < -0.10:
                # Before 2026-12-18 any negative remainder was
                # "dust" (`restante * preco <= minimo`), so a sale
                # larger than the position passed in silence.
                divergencias.append(
                    f"venda de {moeda} excede a posicao reproduzida "
                    f"em US$ {-restante * preco:.2f} "
                    f"({r.get('quando')})")
                quantidades[moeda] = 0.0
            elif restante * preco <= TRADE_MINIMO_USD + 0.01:
                if restante * preco > 0.10:
                    poeira_destruida += restante * preco
                quantidades[moeda] = 0.0
            else:
                quantidades[moeda] = restante
        else:
            divergencias.append(
                f"venda de {moeda} sem posicao reproduzida "
                f"({r.get('quando')}, US$ {valor:.2f}): abertura "
                "nao registrada ou venda fantasma")
            irreproduzivel.append(f"venda de {moeda} sem abertura")

    shorts = sorted(m for m, p in posicoes.items()
                    if float(p.get("qtd", 0.0)) < 0)
    legado = bool(posicoes) and trades == 0
    if legado:
        rotulos.append("resíduo legado pré-P0.5: posições sem nenhum "
                       "trade registrado (OPERACAO.md); história não "
                       "reescrita, quantidades não reproduzíveis")
        irreproduzivel.append("residuo legado sem nenhum trade")
    else:
        for moeda in sorted(posicoes):
            if moeda not in aberturas:
                divergencias.append(
                    f"posicao em {moeda} sem nenhuma abertura "
                    "registrada no historico (legado parcial: o "
                    "modelo tem historico, esta posicao nao)")
                irreproduzivel.append(f"{moeda} sem abertura registrada")
        for moeda in sorted(set(quantidades) | set(posicoes)):
            if moeda in posicoes and moeda not in aberturas:
                continue    # already named above, not double-counted
            reproduzida = quantidades.get(moeda, 0.0)
            registrada = float(posicoes.get(moeda, {}).get("qtd", 0.0))
            preco = ultimos_precos.get(moeda, 0.0)
            tolerancia = max(1e-4, 1.0 / preco if preco else 0.0)
            if abs(reproduzida - registrada) > tolerancia:
                divergencias.append(
                    f"quantidade diverge em {moeda}: histórico reproduz "
                    f"{reproduzida:.6f}, estado registra {registrada:.6f}")
    shorts_nao = [m for m in shorts if m not in aberturas]
    caixa_registrada = _numero(estado.get("caixa_usd"))
    if caixa_registrada is None:
        divergencias.append(f"caixa_usd ilegivel ou nao finita: "
                            f"{estado.get('caixa_usd')!r}")
        caixa_registrada = 0.0
    residuo = round(caixa_registrada - caixa, 2)
    # Cash is saved rounded to cents each cycle; funding carries 4
    # decimals and some gross values were unrounded, so half a cent
    # per recorded cycle is the honest worst-case rounding band.
    tolerancia_caixa = round(0.02 + 0.005 * len(evolucao), 2)
    if not irreproduzivel and abs(residuo) > tolerancia_caixa:
        divergencias.append(
            f"caixa diverge: historico reproduz US$ {caixa:.2f}, "
            f"estado registra US$ {caixa_registrada:.2f} (residuo "
            f"US$ {residuo:+.2f}, tolerancia US$ {tolerancia_caixa:.2f})")
    _trades_estado = _numero(estado.get("trades", 0))
    if _trades_estado is None or int(_trades_estado) != trades:
        divergencias.append(
            f"trades divergem: histórico tem {trades}, estado registra "
            f"{estado.get('trades')}")
    if evolucao:
        taxas_evolucao = _numero(evolucao[-1].get("taxas_acumuladas_usd"))
        if taxas_evolucao is None:
            divergencias.append("taxas_acumuladas_usd da ultima evolucao "
                                "ilegivel ou nao finita")
        elif abs(round(taxas, 2) - taxas_evolucao) > 0.01:
            divergencias.append(
                f"taxas divergem: histórico soma US$ {taxas:.2f}, última "
                f"evolução registra US$ {taxas_evolucao:.2f}")
    return {
        "modelo": nome, "ok": not divergencias,
        "divergencias": divergencias, "rotulos": rotulos,
        "shorts_nao_reproduzidos": shorts_nao,
        "caixa_reproduzida_usd": round(caixa, 2),
        "caixa_residuo_usd": residuo,
        "caixa_tolerancia_usd": tolerancia_caixa,
        "caixa_reproduzivel": not irreproduzivel,
        "nao_reproduzivel_porque": irreproduzivel,
        "poeira_destruida_usd": round(poeira_destruida, 2),
        "trades_no_historico": trades,
        "taxas_no_historico_usd": round(taxas, 2),
        "sha256_estado": hashlib.sha256(bruto).hexdigest(),
        "limites": ("caixa/shorts reproduzidos onde o historico tem "
                    "os eventos; evento ausente = nao reproduzivel "
                    "nomeado, nunca ajustado a forca; tolerancia de "
                    "caixa e a faixa de arredondamento declarada"),
    }


def reconciliar_estado(state_dir: Path = Path("state")) -> dict:
    pastas = [("controle", state_dir)]
    sleeves = state_dir / "sleeves"
    if sleeves.is_dir():
        pastas += [(p.name, p) for p in sorted(sleeves.iterdir())
                   if (p / "estado.json").exists()]
    modelos = {n: reconciliar_modelo(n, p) for n, p in pastas}
    return {"modelos": modelos,
            "ok": all(m["ok"] for m in modelos.values()),
            "dinheiro_ficticio": True}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description="Histórico x estado, divergências nomeadas (só leitura)")
    ap.add_argument("--state", default="state")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--version", action="version",
                    version=f"crypto-trading-robot-simulator {__version__}")
    args = ap.parse_args(argv)
    if not Path(args.state).is_dir():
        # A mistyped path is not an unborn sample: the panel
        # already refuses it by name, and a calm "still not
        # born" / empty verdict at exit 0 sent a hidden client
        # (2026-12-18) looking for a birth that had happened.
        raise SystemExit(
            f"Recusado: a pasta de estado {args.state!r} não "
            "existe (caminho errado, ou rodou fora da raiz do "
            "repositório?); nenhum número foi inventado.")
    resultado = reconciliar_estado(Path(args.state))
    divergentes = [m["modelo"] for m in resultado["modelos"].values()
                   if not m["ok"]]
    aviso = (f"⚠️ Reconciliação divergente em "
             f"{', '.join(divergentes)}: exit 1 (um verificador que "
             "diverge não sai 0; divergência conhecida continua "
             "divergência nomeada, nada foi corrigido nem alterado).")
    if args.json:
        print(json.dumps(resultado, indent=2, ensure_ascii=False))
        if divergentes:
            print(aviso, file=sys.stderr)
            raise SystemExit(1)
        return
    for m in resultado["modelos"].values():
        marca = "ok" if m["ok"] else "DIVERGE"
        print(f"- {m['modelo']}: {marca} "
              f"({m.get('trades_no_historico', '?')} trades, taxas US$ "
              f"{m.get('taxas_no_historico_usd', '?')})")
        for d in m["divergencias"]:
            print(f"    divergência: {d}")
        for r in m.get("rotulos", []):
            print(f"    rótulo: {r}")
        if m.get("caixa_reproduzivel") is not None:
            print(f"    caixa: reproduzida US$ "
                  f"{m.get('caixa_reproduzida_usd')} residuo US$ "
                  f"{m.get('caixa_residuo_usd'):+} "
                  f"(tolerancia {m.get('caixa_tolerancia_usd')})"
                  + ("" if m["caixa_reproduzivel"] else
                     "; NAO reproduzivel: "
                     + "; ".join(m["nao_reproduzivel_porque"])))
        if m.get("shorts_nao_reproduzidos"):
            print("    shorts não reproduzidos: "
                  + ", ".join(m["shorts_nao_reproduzidos"]))
    print("Dinheiro fictício apenas; nada foi alterado.")
    if divergentes:
        print(aviso)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
