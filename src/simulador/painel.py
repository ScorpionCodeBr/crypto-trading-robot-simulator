"""Unified read-only panel/report for every model (slice S13/R15).

One command, no mutation, no network:

    PYTHONPATH=src python -m simulador.painel [--state state] [--json]

Output is in Portuguese (the owner's language; code and docs stay in
English) and leads with the total value, then one row per model --
value, return, cash, positions, trades, fees paid, fees it would cost
to close everything now, maximum drawdown, funding -- then the gate
clocks (P1, P2, funding, regime-exit candidate) collected by the
existing mechanical collectors, then health (last cycle, age, largest
gap) and named warnings.

Honesty rules, all test-checked:

- Values come from the committed record only (estado.json,
  evolucao.csv, historico.csv). Closing fees use the last recorded
  price per coin, excluding funding rows (whose prices are historical
  settlement prices); a position with no recorded price makes the
  closing fee ``None`` ("n/d"), never zero.
- Models started on different dates, so the table's returns are NOT
  comparable with each other; the panel says so. The valid comparison
  is the P1 sample window, printed in the clocks section.
- Legacy residue is labelled, never rewritten: a model holding
  positions with zero recorded trades and zero recorded fees (the
  pre-P0.5 ``reversao`` case, see OPERACAO.md) is flagged as such.
- Short P&L carries the canonical partly-measured mark whenever any
  short is open or funding was recorded.
- A collector that cannot read its inputs reports "indisponível" with
  the reason instead of inventing a clock.

Paper trading only. Nothing here is a forecast or a promise of profit.
"""
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from simulador.config import DEFAULT_CONFIG
from simulador.portao import MARCA_PNL_SHORT_PROVISORIO

_ACOES_SEM_PRECO_ATUAL = ("funding", "funding_correcao")


def _ler_csv(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    with caminho.open(newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r.get("quando")]


def _quando(texto: str) -> datetime:
    return datetime.fromisoformat(texto)


def _ultimos_precos(historico: list[dict]) -> dict:
    precos = {}
    for r in historico:
        if r.get("acao") in _ACOES_SEM_PRECO_ATUAL:
            continue
        try:
            preco = float(r.get("preco") or 0)
        except ValueError:
            continue
        if preco > 0:
            precos[r["moeda"]] = preco
    return precos


def _drawdown_max_pct(valores: list[float]) -> float:
    pico, pior = None, 0.0
    for v in valores:
        pico = v if pico is None else max(pico, v)
        if pico:
            pior = max(pior, 100.0 * (pico - v) / pico)
    return round(pior, 2)


def resumir_modelo(nome: str, pasta: Path, config=DEFAULT_CONFIG) -> dict:
    estado = json.loads((pasta / "estado.json").read_text(encoding="utf-8"))
    evolucao = _ler_csv(pasta / "evolucao.csv")
    historico = _ler_csv(pasta / "historico.csv")
    precos = _ultimos_precos(historico)
    posicoes = estado.get("posicoes", {})

    taxa_fechamento, sem_preco = 0.0, []
    for moeda, p in posicoes.items():
        if moeda not in precos:
            sem_preco.append(moeda)
            continue
        tipo = "short" if p.get("tipo") == "short" or p["qtd"] < 0 else "long"
        taxa_fechamento += config.custo_trade(
            abs(p["qtd"]) * precos[moeda], tipo)

    ultima = evolucao[-1] if evolucao else {}
    valor = float(ultima["valor_total_usd"]) if ultima else estado["caixa_usd"]
    taxas_pagas = float(ultima.get("taxas_acumuladas_usd") or 0.0)
    tempos = [_quando(r["quando"]) for r in evolucao]
    lacunas = [(b - a).total_seconds() / 3600
               for a, b in zip(tempos, tempos[1:])]
    avisos = []
    if posicoes and not estado.get("trades") and not taxas_pagas:
        avisos.append(
            "resíduo contábil pré-P0.5 rotulado: posições abertas sem "
            "trade/taxa registrados (a taxa foi descontada da "
            "quantidade, o valor não está inflado; contadores "
            "subestimam — OPERACAO.md). História não reescrita")
    # Per-position legacy label (2026-12-18 hidden-client finding):
    # the zero-counters detector above misses a model that later
    # traded (take_profit held 3 shorts its history never opened).
    # An open position whose coin has no opening row in its direction
    # ("compra" long, "short" short) is named, never rewritten.
    aberturas = {(r.get("moeda"), r.get("acao")) for r in historico}
    sem_abertura = sorted(
        moeda for moeda, p in posicoes.items()
        if (moeda, "short" if p.get("tipo") == "short" or p["qtd"] < 0
            else "compra") not in aberturas)
    if sem_abertura and not avisos:
        avisos.append(
            "resíduo legado rotulado: posição aberta sem linha de "
            "abertura no histórico (" + ", ".join(sem_abertura)
            + "); contadores podem subestimar aberturas, história "
            "não reescrita")
    if sem_preco:
        avisos.append("sem preço registrado para fechar: "
                      + ", ".join(sorted(sem_preco)))
    return {
        "modelo": nome,
        "valor_total_usd": round(valor, 2),
        "retorno_pct": round(100.0 * (valor / config.capital_inicial - 1), 2),
        "caixa_usd": round(estado["caixa_usd"], 2),
        "posicoes": len(posicoes),
        "shorts_abertos": sum(1 for p in posicoes.values()
                              if p.get("tipo") == "short" or p["qtd"] < 0),
        "trades": estado.get("trades", 0),
        "ciclos": estado.get("ciclos", 0),
        "taxas_pagas_usd": round(taxas_pagas, 2),
        "taxa_fechamento_usd": None if sem_preco else round(taxa_fechamento, 2),
        "drawdown_max_pct": _drawdown_max_pct(
            [float(r["valor_total_usd"]) for r in evolucao]),
        "funding_acumulado_usd": round(
            estado.get("funding_acumulado_usd", 0.0), 4),
        "primeiro_ciclo": evolucao[0]["quando"] if evolucao else None,
        "ultimo_ciclo": ultima.get("quando"),
        "maior_lacuna_horas": round(max(lacunas), 2) if lacunas else None,
        "avisos": avisos,
    }


def _coletar(rotulo, funcao):
    try:
        return funcao()
    except Exception as e:  # a missing input is a fact, not a crash
        return {"indisponivel": f"{rotulo}: {type(e).__name__}: {e}"}


def coletar_painel(state_dir: Path = Path("state"), agora=None) -> dict:
    agora = agora or datetime.now(timezone.utc)
    pastas = [("controle", state_dir)]
    sleeves = state_dir / "sleeves"
    if sleeves.is_dir():
        pastas += [(p.name, p) for p in sorted(sleeves.iterdir())
                   if (p / "estado.json").exists()]
    modelos = [resumir_modelo(n, p) for n, p in pastas]

    from simulador.evidencia_funding import coletar_evidencia_funding
    from simulador.evidencia_p1 import coletar_evidencia_p1
    from simulador.evidencia_p2 import coletar_evidencia_p2
    p1 = _coletar("P1", lambda: coletar_evidencia_p1(state_dir))
    p1_ok = bool(p1.get("avaliacao_controle", {}).get("aprovado"))
    relogios = {
        "p1": p1,
        "p2": _coletar("P2", lambda: coletar_evidencia_p2(
            state_dir / "testnet" / "registro.jsonl", p1_aprovado=p1_ok)),
        "funding": _coletar("funding",
                            lambda: coletar_evidencia_funding(state_dir)),
    }
    ultimos = [m["ultimo_ciclo"] for m in modelos if m["ultimo_ciclo"]]
    ultimo = max(ultimos) if ultimos else None
    idade_h = (round((agora - _quando(ultimo)).total_seconds() / 3600, 2)
               if ultimo else None)
    fechamento = [m["taxa_fechamento_usd"] for m in modelos]
    return {
        "gerado_em": agora.isoformat(),
        "valor_total_usd": round(sum(m["valor_total_usd"] for m in modelos), 2),
        "capital_inicial_total_usd": round(
            DEFAULT_CONFIG.capital_inicial * len(modelos), 2),
        "modelos": modelos,
        "taxas_pagas_total_usd": round(
            sum(m["taxas_pagas_usd"] for m in modelos), 2),
        "taxa_fechamento_total_usd": (None if None in fechamento
                                      else round(sum(fechamento), 2)),
        "relogios": relogios,
        "saude": {
            "ultimo_ciclo": ultimo,
            "idade_ultimo_ciclo_horas": idade_h,
            "ciclo_atrasado": bool(idade_h is not None and idade_h > 2.5),
            "maior_lacuna_horas": max(
                (m["maior_lacuna_horas"] or 0 for m in modelos), default=None),
        },
        "marca_pnl_short": (MARCA_PNL_SHORT_PROVISORIO if any(
            m["shorts_abertos"] or m["funding_acumulado_usd"]
            for m in modelos) else None),
    }


def _pct(v) -> str:
    return "n/d" if v is None else f"{v:+.2f}%"


def _usd(v) -> str:
    return "n/d" if v is None else f"US$ {v:,.2f}"


def formatar(p: dict) -> str:
    l = [f"VALOR TOTAL (fictício): {_usd(p['valor_total_usd'])} "
         f"de {_usd(p['capital_inicial_total_usd'])} iniciais "
         f"({len(p['modelos'])} modelos) | taxas pagas "
         f"{_usd(p['taxas_pagas_total_usd'])} + fechamento estimado "
         f"{_usd(p['taxa_fechamento_total_usd'])}",
         "",
         "Modelos (começaram em datas diferentes — retornos desta "
         "tabela NÃO são comparáveis entre si; a comparação válida é "
         "a janela da amostra P1, abaixo):",
         f"{'modelo':<34}{'valor':>11}{'ret.%':>8}{'caixa':>11}"
         f"{'pos':>5}{'trades':>7}{'taxas':>9}{'fechar':>9}"
         f"{'DD%':>7}{'funding':>10}"]
    for m in p["modelos"]:
        fechar = ("n/d" if m["taxa_fechamento_usd"] is None
                  else f"{m['taxa_fechamento_usd']:.2f}")
        l.append(f"{m['modelo']:<34}{m['valor_total_usd']:>11,.2f}"
                 f"{m['retorno_pct']:>8.2f}{m['caixa_usd']:>11,.2f}"
                 f"{m['posicoes']:>5}{m['trades']:>7}"
                 f"{m['taxas_pagas_usd']:>9.2f}{fechar:>9}"
                 f"{m['drawdown_max_pct']:>7.2f}"
                 f"{m['funding_acumulado_usd']:>10.4f}"
                 + (f"  ({m['shorts_abertos']} short)"
                    if m["shorts_abertos"] else ""))
    for m in p["modelos"]:
        for a in m["avisos"]:
            l.append(f"⚠️ {m['modelo']}: {a}")

    r = p["relogios"]
    l += ["", "Relógios do portão (tempo de mercado — código não acelera):"]
    p1 = r["p1"]
    if "indisponivel" in p1:
        l.append(f"- P1 indisponível ({p1['indisponivel']})")
    else:
        c = p1["teses"]["controle"]
        reg = p1.get("reguas", {})
        l.append(
            f"- P1 controle: {c['dias_ao_vivo']}/30 dias vivos, "
            f"{c['trades_fechados']}/30 trades fechados; amostra "
            f"{_pct(c.get('retorno_pct'))} vs buy-and-hold "
            f"{_pct(reg.get('buy_and_hold', {}).get('retorno_pct'))}"
            f" / DCA {_pct(reg.get('dca', {}).get('retorno_pct'))}; "
            f"aprovado={p1['avaliacao_controle']['aprovado']}")
        for b in p1["avaliacao_controle"].get("bloqueios", []):
            l.append(f"    bloqueio: {b}")
        cand = p1.get("comparacao_candidato") or {}
        if cand:
            l.append(f"- Candidato regime-exit: {cand.get('dias_ao_vivo')} "
                     f"dias, {cand.get('trades_fechados')} trades fechados; "
                     f"piso atingido={cand.get('piso_atingido')} "
                     f"(sem veredito antes de ≥30 dias e ≥30 fechados)")
    f = r["funding"]
    l.append(f"- Funding indisponível ({f['indisponivel']})"
             if "indisponivel" in f else
             f"- Funding (relógio vivo): {f['dias_consecutivos']}/7 dias "
             f"cobertos ({f['sequencia_horas']}h, "
             f"{f['ciclos_na_sequencia']} ciclos); elegível em "
             f"{f.get('elegivel_em')} se todo ciclo ficar coberto; "
             f"completar não liga shorts sozinho")
    p2 = r["p2"]
    l.append(f"- P2 indisponível ({p2['indisponivel']})"
             if "indisponivel" in p2 else
             f"- P2 testnet: {p2['evidencias']['dias_testnet']}/14 dias; "
             f"{p2.get('nota', '')}; aprovado={p2['avaliacao']['aprovado']}")

    s = p["saude"]
    l += ["", f"Saúde: último ciclo {s['ultimo_ciclo']} "
              f"(há {s['idade_ultimo_ciclo_horas']}h), maior lacuna "
              f"histórica {s['maior_lacuna_horas']}h"
              + ("  ⚠️ CICLO ATRASADO (>2,5h)" if s["ciclo_atrasado"] else "")]
    if p["marca_pnl_short"]:
        l.append(f"⚠️ P&L de short parcialmente medido: "
                 f"{p['marca_pnl_short']}")
    l.append("Dinheiro fictício apenas. Não é previsão nem promessa de lucro.")
    return "\n".join(l)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description="Painel único do simulador (só leitura)")
    ap.add_argument("--state", default="state")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    p = coletar_painel(Path(args.state))
    print(json.dumps(p, indent=2, ensure_ascii=False, default=str)
          if args.json else formatar(p))


if __name__ == "__main__":
    main()
