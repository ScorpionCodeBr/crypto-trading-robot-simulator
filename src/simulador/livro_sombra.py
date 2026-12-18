"""Real top-of-book, recorded in shadow every cycle (slice S14 limit).

Faithful execution (execucao_simulada.py) prices spread and depth
from DECLARED ASSUMPTIONS -- a flat 0.04% spread and "deep enough"
by default -- because, as REGUAS.md said honestly, "no book is
collected yet". An assumption nobody measures can flatter or punish
every coin equally and invisibly: a liquid coin's real spread is
usually far below 0.04%, a thin coin's can be above it, and the
shadow cannot tell them apart.

This module starts the measurement, and only the measurement:

- One public, keyless request per cycle for the best bid/ask (and
  their quantities) of every coin in the cycle, from the same public
  data host the prices came from. No key, no account, no order.
- Shadow in the strict sense: nothing here feeds a score, a decision,
  a fee or a wallet, so the running pre-registered sample is
  untouched. Calibrating faithful execution from this tape -- and
  ever switching it on -- is a dated decision for a new sample.
- Fail-open and single-attempt: a timeout, a 429/418 or a malformed
  answer records the gap and stops. The shadow never retries inside
  a provider's closed window (rede.py), never delays the cycle by
  more than its timeout, and never kills the sample it observes.
- Gaps are rows, not absences (the funding deadlock lesson of
  2026-12-17): a coin missing from the answer, or a book that cannot
  be a market (non-positive, crossed, non-finite), is written with
  its state and reason, so coverage can be counted mechanically
  instead of guessed from what happens to be present.
- Only when the cycle's prices came from that same source. A demo or
  fallback cycle must not quietly open a network call to a venue its
  prices did not come from, and a book stamped next to synthetic
  prices would be fiction wearing a measurement's clothes.

The book has no venue timestamp on this endpoint, so ``quando`` is
the cycle's own instant and the note says so: this is the book as
seen at collection, not a claim about the venue's clock. Collection
happens after funding is recorded and before the theses run, so the
spread is as close to the execution instant as a shadow can get
without being part of execution.

    PYTHONPATH=src python -m simulador.livro_sombra [--state state]

prints, per coin, cycles covered and the median/worst measured
spread against the 0.04% assumption -- diagnosis only. Paper
trading only; fictitious money.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from pathlib import Path

from simulador.data import SIMBOLOS_BINANCE
from simulador.rede import decidir as _decidir_rede

# The assumption this tape exists to check (execucao_simulada.
# CondicoesMercado.spread_pct). Duplicated as a NUMBER on purpose:
# importing faithful execution here would import it into the live
# cycle, which ATIVO_NO_VIVO=False forbids. A test pins the two equal.
SPREAD_SUPOSTO_PCT = 0.0004

_URL = "https://data-api.binance.vision/api/v3/ticker/bookTicker"
_TIMEOUT_S = 10
_CAMPOS = ["quando", "moeda", "simbolo", "estado", "bid", "ask", "mid",
           "spread_pct", "spread_bps", "bid_qtd", "ask_qtd",
           "profundidade_topo_usd", "preco_execucao_ciclo",
           "desvio_mid_vs_execucao_pct", "fonte", "motivo"]
_NOTA = ("sombra: livro visto na coleta (sem relogio da bolsa neste "
         "endpoint); nao alimenta score, decisao, taxa ou carteira")


def _numero(bruto) -> float | None:
    if isinstance(bruto, bool):     # bidPrice=true was a US$ 1 bid
        return None
    try:
        valor = float(bruto)
    except (TypeError, ValueError, OverflowError):
        return None
    return valor if math.isfinite(valor) else None


# One request asks for at most the cycle's coins; this bounds the
# work done on an absurd answer and refuses it whole, by name.
MAX_LINHAS_LIVRO = 10_000


def _buscar(simbolos: list[str], http_get=None) -> tuple[dict, str]:
    """One attempt. Returns ({symbol: row}, error-or-empty).

    429/418 stop the source for the cycle with no retry: the cycle's
    prices and funding already matter more than a shadow spread, and
    retrying a shadow inside a closed window is how a measurement
    becomes the thing that breaks the sample.
    """
    if http_get is None:
        import requests
        http_get = requests.get
    try:
        resp = http_get(_URL, params={"symbols": json.dumps(
            simbolos, separators=(",", ":"))}, timeout=_TIMEOUT_S)
        decisao = _decidir_rede(resp.status_code,
                                getattr(resp, "headers", {}), 0)
        if decisao.acao != "seguir":
            return {}, (f"{decisao.motivo}; sombra nao tenta de novo "
                        "neste ciclo")
        resp.raise_for_status()
        dados = resp.json()
    except Exception as e:  # noqa: BLE001 -- the gap is a row, per above
        # Measured 2026-12-18: a 500/timeout escaped instead of being
        # recorded, so the cycle had no book row at all -- an absence
        # coverage cannot count, exactly what this module forbids.
        return {}, (f"livro indisponivel ({type(e).__name__}: {e}); "
                    "lacuna registrada, nada inventado")
    if isinstance(dados, dict):        # single-symbol shape, tolerated
        dados = [dados]
    if not isinstance(dados, list):
        return {}, "resposta do livro nao e uma lista; nada inventado"
    if len(dados) > MAX_LINHAS_LIVRO:
        return {}, (f"livro com {len(dados)} linhas para "
                    f"{len(simbolos)} simbolos, above the declared "
                    f"ceiling ({MAX_LINHAS_LIVRO}); recusado inteiro")
    livro: dict = {}
    for d in dados:
        if not isinstance(d, dict):
            continue
        simbolo = str(d.get("symbol"))
        # A duplicated symbol is ambiguous, never "the last row
        # wins" (measured 2026-12-18: a second BTC row at 10,000
        # replaced the real book, and the cohort reads ok rows as
        # its mid). None marks it refused; other coins still answer.
        livro[simbolo] = None if simbolo in livro else d
    return livro, ""


def registrar_livro_sombra(series, caminho: Path, agora: str,
                           http_get=None) -> dict:
    """Record this cycle's top of book, or say why there is none."""
    elegiveis = [s for s in series if s.fonte == "binance"
                 and s.moeda in SIMBOLOS_BINANCE]
    if not elegiveis:
        return {"gravadas": 0, "ok": 0, "lacunas": 0,
                "motivo": ("sem serie da fonte do livro neste ciclo "
                           "(demo/fallback): nenhuma chamada feita")}
    # Identity is the wallets' guard, not the exact instant a retry
    # never repeats (fitas_idempotentes.py) -- and it is judged
    # before the network, so a refused cycle makes no request
    # either. Any wallet behind still gets its book, under its own
    # instant, which is the instant the cohort keys on.
    from simulador.fitas_idempotentes import recusa_observacao
    recusa = recusa_observacao(caminho, agora)
    if recusa:
        # Same skip, same words, and the refusal as a field too --
        # a future record is not a duplicate here either, and nobody
        # should have to parse the motivo to tell them apart.
        return {"gravadas": 0, "ok": 0, "lacunas": 0,
                "observacao_recusada": True, "recusa": recusa["recusa"],
                "motivo": recusa["motivo"]}

    livro, erro = _buscar([SIMBOLOS_BINANCE[s.moeda] for s in elegiveis],
                          http_get=http_get)
    linhas = []
    for serie in elegiveis:
        simbolo = SIMBOLOS_BINANCE[serie.moeda]
        base = {c: "" for c in _CAMPOS}
        base.update(quando=agora, moeda=serie.moeda, simbolo=simbolo,
                    fonte="binance", motivo=_NOTA,
                    preco_execucao_ciclo=(serie.preco_execucao
                                          if serie.preco_execucao else ""))
        bruto = livro.get(simbolo)
        if not erro and simbolo in livro and bruto is None:
            base.update(estado="recusado",
                        motivo=("simbolo duplicado na resposta do livro; "
                                "ambiguo, recusado, nunca a ultima linha"))
            linhas.append(base)
            continue
        if erro or bruto is None:
            base.update(estado="ausente",
                        motivo=erro or "moeda ausente da resposta do livro")
            linhas.append(base)
            continue
        bid, ask = _numero(bruto.get("bidPrice")), _numero(bruto.get("askPrice"))
        bid_qtd = _numero(bruto.get("bidQty"))
        ask_qtd = _numero(bruto.get("askQty"))
        if (bid is None or ask is None or bid <= 0 or ask < bid
                or bid_qtd is None or ask_qtd is None
                or bid_qtd <= 0 or ask_qtd <= 0):
            # Zero quantity at the touch is a phantom book (US$ 0 of
            # depth pricing a spread), not a market: measured
            # 2026-12-18 estado=ok, which the cohort then trades at.
            base.update(estado="recusado",
                        motivo=("livro que nao pode ser mercado "
                                f"(bid={bruto.get('bidPrice')!r}, "
                                f"ask={bruto.get('askPrice')!r}, "
                                f"bid_qtd={bruto.get('bidQty')!r}, "
                                f"ask_qtd={bruto.get('askQty')!r}); "
                                "recusado, nunca corrigido"))
            linhas.append(base)
            continue
        mid = (bid + ask) / 2.0
        spread = (ask - bid) / mid
        base.update(
            estado="ok", bid=bid, ask=ask, mid=round(mid, 10),
            spread_pct=round(spread, 10),
            spread_bps=round(spread * 10_000, 4),
            bid_qtd=bid_qtd, ask_qtd=ask_qtd,
            # Dollars resting at the touch on the thinner side: a
            # floor for depth, never the whole book.
            profundidade_topo_usd=round(min(bid * bid_qtd,
                                            ask * ask_qtd), 2),
            desvio_mid_vs_execucao_pct=(
                round((mid - serie.preco_execucao)
                      / serie.preco_execucao, 10)
                if serie.preco_execucao else ""))
        linhas.append(base)

    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = not caminho.exists() or caminho.stat().st_size == 0
    with caminho.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=_CAMPOS)
        if novo:
            w.writeheader()
        w.writerows(linhas)
    ok = sum(1 for l in linhas if l["estado"] == "ok")
    return {"gravadas": len(linhas), "ok": ok,
            "lacunas": len(linhas) - ok,
            "spread_mediano_bps": (
                round(statistics.median(
                    l["spread_bps"] for l in linhas
                    if l["estado"] == "ok"), 4) if ok else None),
            "motivo": erro or "sombra: nada bloqueado, nada decidido"}


def resumo_livro(caminho: Path) -> dict:
    """Measured spread per coin vs the assumption. Diagnosis only:
    a median from a handful of cycles calibrates nothing, and the
    cycle count travels with every number so nobody has to guess."""
    if not caminho.exists():
        return {"ciclos": 0, "moedas": {},
                "nota": "nenhum livro coletado ainda"}
    with caminho.open(newline="", encoding="utf-8") as f:
        linhas = [r for r in csv.DictReader(f) if r.get("quando")]
    # One pass, not one rescan per coin (the tape grows hourly for
    # years), and a spread that is not a finite non-negative number
    # is a gap: measured 2026-12-18, "NaN" made the median NaN and
    # text crashed the summary outright.
    por_moeda: dict[str, list] = {}
    for r in linhas:
        por_moeda.setdefault(r.get("moeda", ""), []).append(r)
    moedas: dict[str, dict] = {}
    for moeda in sorted(por_moeda):
        proprias = por_moeda[moeda]
        spreads = []
        for r in proprias:
            valor = _numero(r.get("spread_pct")) \
                if r.get("estado") == "ok" else None
            if valor is not None and valor >= 0:
                spreads.append(valor)
        moedas[moeda] = {
            "ciclos": len(proprias), "ok": len(spreads),
            "lacunas": len(proprias) - len(spreads),
            "spread_mediano_bps": (round(statistics.median(spreads)
                                         * 10_000, 4) if spreads else None),
            "spread_pior_bps": (round(max(spreads) * 10_000, 4)
                                if spreads else None),
            "mediano_vs_suposto": (
                round(statistics.median(spreads) / SPREAD_SUPOSTO_PCT, 3)
                if spreads else None),
        }
    return {"ciclos": len({r["quando"] for r in linhas}), "moedas": moedas,
            "spread_suposto_bps": SPREAD_SUPOSTO_PCT * 10_000,
            "nota": ("diagnostico: calibrar a execucao fiel exige "
                     "decisao datada e amostra nova; dinheiro ficticio")}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description="Livro em sombra: spread medido x suposto (so leitura)")
    ap.add_argument("--state", default="state")
    from simulador import __version__
    ap.add_argument("--version", action="version",
                    version=f"crypto-trading-robot-simulator {__version__}")
    args = ap.parse_args(argv)
    if not Path(args.state).is_dir():
        # The reader CLI the 0.7.5 wrong-path round missed (hidden
        # clients of 0.7.7): a mistyped --state read as "nenhum
        # livro coletado ainda" at exit 0, identical to a real
        # uncollected book.  An existing empty folder still says so.
        raise SystemExit(
            f"Recusado: a pasta de estado {args.state!r} não existe "
            "ou não é uma pasta (caminho errado, ou rodou fora da "
            "raiz do repositório?); nenhum número foi inventado.")
    try:
        resumo = resumo_livro(Path(args.state) / "livro_sombra.csv")
    except (ValueError, OSError, csv.Error) as e:
        # A tape that is not UTF-8 CSV was a raw traceback.
        raise SystemExit(
            f"Livro em sombra recusado: a fita em {args.state} não "
            f"pôde ser lida como CSV UTF-8 ({type(e).__name__}: {e}); "
            "corrija a evidência, não o resumo.") from None
    print(json.dumps(resumo, indent=2, ensure_ascii=False,
                     allow_nan=False))


if __name__ == "__main__":
    main()
