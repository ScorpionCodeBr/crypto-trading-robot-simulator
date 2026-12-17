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

- Shorts and funding are NOT replayed into cash. The history records
  their rows, but cash also moved through corrections whose rules
  changed over the sample (gate P0.3); a cash replay that pretended to
  be exact would fabricate divergences. Open shorts are listed as
  not-replayed, never silently passed.
- Quantities were rounded to 6 decimals when traded and row values to
  cents, so the comparison carries a declared tolerance (the larger
  of 1e-4 coins and US$ 1 of the last recorded price). Dust the engine
  deletes on a trim (at most its minimum trade size) is treated as
  closed, as the engine treats it.
- Legacy residue is labelled, not hidden: positions with no recorded
  trade at all (the pre-P0.5 case in OPERACAO.md) are reported as
  legacy, because history is not rewritten to make a checker green.

    PYTHONPATH=src python -m simulador.reconciliacao_estado [--state state]

Paper trading only.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

from simulador.teses_torneio import TRADE_MINIMO_USD


def _ler_csv(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    with caminho.open(newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r.get("quando")]


def reconciliar_modelo(nome: str, pasta: Path) -> dict:
    historico = _ler_csv(pasta / "historico.csv")
    evolucao = _ler_csv(pasta / "evolucao.csv")
    caminho_estado = pasta / "estado.json"
    if not caminho_estado.exists():
        return {"modelo": nome, "ok": False,
                "divergencias": ["estado.json ausente"]}
    bruto = caminho_estado.read_bytes()
    estado = json.loads(bruto.decode("utf-8"))
    posicoes = estado.get("posicoes", {})

    quantidades: dict[str, float] = {}
    ultimos_precos: dict[str, float] = {}
    trades = 0
    taxas = 0.0
    for r in historico:
        taxas += float(r.get("taxas_usd") or 0.0)
        acao, moeda = r.get("acao"), r.get("moeda")
        preco = float(r.get("preco") or 0.0)
        if moeda and preco > 0 and acao not in ("funding", "funding_correcao"):
            ultimos_precos[moeda] = preco
        if acao in ("compra", "venda", "short"):
            trades += 1
        if acao not in ("compra", "venda") or not moeda or preco <= 0:
            continue
        valor = float(r.get("valor_usd") or 0.0)
        taxa = float(r.get("taxas_usd") or 0.0)
        if acao == "compra":
            quantidades[moeda] = (quantidades.get(moeda, 0.0)
                                  + (valor - taxa) / preco)
        else:
            restante = quantidades.get(moeda, 0.0) - (valor + taxa) / preco
            quantidades[moeda] = (0.0 if restante * preco
                                  <= TRADE_MINIMO_USD + 0.01 else restante)

    divergencias, rotulos = [], []
    shorts = sorted(m for m, p in posicoes.items()
                    if float(p.get("qtd", 0.0)) < 0)
    legado = bool(posicoes) and trades == 0
    if legado:
        rotulos.append("resíduo legado pré-P0.5: posições sem nenhum "
                       "trade registrado (OPERACAO.md); história não "
                       "reescrita, quantidades não reproduzíveis")
    else:
        for moeda in sorted(set(quantidades) | set(posicoes)):
            if moeda in shorts:
                continue
            reproduzida = quantidades.get(moeda, 0.0)
            registrada = float(posicoes.get(moeda, {}).get("qtd", 0.0))
            preco = ultimos_precos.get(moeda, 0.0)
            tolerancia = max(1e-4, 1.0 / preco if preco else 0.0)
            if abs(reproduzida - registrada) > tolerancia:
                divergencias.append(
                    f"quantidade diverge em {moeda}: histórico reproduz "
                    f"{reproduzida:.6f}, estado registra {registrada:.6f}")
    if int(estado.get("trades", 0)) != trades:
        divergencias.append(
            f"trades divergem: histórico tem {trades}, estado registra "
            f"{estado.get('trades')}")
    if evolucao:
        taxas_evolucao = float(evolucao[-1].get("taxas_acumuladas_usd") or 0.0)
        if abs(round(taxas, 2) - taxas_evolucao) > 0.01:
            divergencias.append(
                f"taxas divergem: histórico soma US$ {taxas:.2f}, última "
                f"evolução registra US$ {taxas_evolucao:.2f}")
    return {
        "modelo": nome, "ok": not divergencias,
        "divergencias": divergencias, "rotulos": rotulos,
        "shorts_nao_reproduzidos": shorts,
        "trades_no_historico": trades,
        "taxas_no_historico_usd": round(taxas, 2),
        "sha256_estado": hashlib.sha256(bruto).hexdigest(),
        "limites": ("caixa não reproduzida (funding/correções mudaram de "
                    "regra na amostra); shorts listados, nunca aprovados "
                    "em silêncio"),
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
    args = ap.parse_args(argv)
    resultado = reconciliar_estado(Path(args.state))
    if args.json:
        print(json.dumps(resultado, indent=2, ensure_ascii=False))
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
        if m.get("shorts_nao_reproduzidos"):
            print("    shorts não reproduzidos: "
                  + ", ".join(m["shorts_nao_reproduzidos"]))
    print("Dinheiro fictício apenas; nada foi alterado.")


if __name__ == "__main__":
    main()
