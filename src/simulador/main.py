"""Simulator CLI — paper trading, no real money.

Legacy usage (still works):
    python3 -m simulador.main --demo
    python3 -m simulador.main --coins bitcoin,ethereum,solana --days 90

Subcommands:
    python3 -m simulador.main score --demo
    python3 -m simulador.main backtest --demo --walk-forward
    python3 -m simulador.main dex --busca SOL
    python3 -m simulador.main dex --token <endereco>
    python3 -m simulador.main relatorio --demo
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

# Lets it run as `python3 -m simulador.main` from src/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from simulador.agente import (
    carregar_estado, rodar_ciclo,
)
from simulador.autoavaliacao import (
    _recusar_saida_nos_registros, gerar_autoavaliacao)
from simulador.antigolpe import avaliar_risco
from simulador.backtest import rodar_backtest, rodar_comparacao, rodar_walk_forward
from simulador.config import Config
from simulador.portfolio import Carteira
from simulador.portao import MARCA_PNL_SHORT_PROVISORIO
from simulador.relatorio_financeiro import gerar_relatorio_financeiro, resumir_financeiro
from simulador.relatorio_financeiro import _ler_csv as _ler_csv_fin
from simulador.data import (buscar_precos_binance, buscar_precos_coingecko,
                            carregar_snapshot, gerar_dados_sinteticos,
                            salvar_snapshot)
from simulador.dex import buscar_pares_por_busca, buscar_pares_por_token
from simulador.relatorio import FRASE_DEMO, MARCA_DEMO, gerar_relatorio
from simulador.scoring import pontuar
from simulador.validacao import avaliar_sinais_futuros
from simulador import __version__

# One line per subcommand, the single source for the top-level
# --help, the unknown-subcommand error and the subparsers themselves.
# The clean-clone demo (2026-12-18) found --help hiding every
# subcommand behind the legacy flags, and a wrong subcommand
# answered without naming a single right one.
SUBCOMANDOS = {
    "score": "show the coins' scores (--detalhe for components, --json for machines)",
    "backtest": "backtest one thesis against buy-and-hold and DCA",
    "sinais-futuros": "measure realised returns after historical signals, net of round-trip spot costs",
    "dex": "search DEX pairs and run the anti-scam filter",
    "relatorio": "generate the HTML report (results/relatorio.html)",
    "ciclo": "one cycle of the 24/7 agent (paper trading, fictitious money)",
    "autoavaliacao": "the agent's report to itself (thesis, wins and mistakes)",
    "relatorio-financeiro": "financial report from the recorded history",
    "portao-p1": "collect gate P1 live evidence from state/ and judge it",
    "portao-p2": "collect gate P2 testnet evidence (P2 has not started)",
    "funding-evidencia": "count the gate P0.3 funding-verification streak",
    "funding-coletar": "import real settled funding into state/",
}


def _epilogo_subcomandos() -> str:
    linhas = ["subcommands (run '<subcommand> --help' for its options):"]
    linhas += [f"  {nome:<22s} {texto}"
               for nome, texto in SUBCOMANDOS.items()]
    linhas += ["",
               "With no subcommand, the legacy CLI runs: scores + backtest",
               "(add --demo for labelled synthetic data, no internet)."]
    return "\n".join(linhas)


MOEDAS_PADRAO = "bitcoin,ethereum,solana,cardano,chainlink,binancecoin,ripple,dogecoin,avalanche-2,polkadot,tron,litecoin,near,sui,uniswap,aptos,arbitrum,stellar,hedera-hashgraph,cosmos"


def _dias_positivos(texto: str) -> int:
    """--days for the reading commands: 0 or negative used to exit 0
    with a table of 0.0 scores (hidden clients, 2026-12-18). No
    upper ceiling is invented -- long windows are legitimate
    research and their measured cost is in SPEED.md (a 100,000-day
    demo backtest did not finish in 60 s; that is the caller's
    declared choice, not a silent truncation). The live cycle's
    own --days is deliberately untouched."""
    try:
        dias = int(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"must be a whole number of days, got {texto!r}") from None
    if dias < 1:
        raise argparse.ArgumentTypeError(
            f"must be at least 1, got {dias}")
    return dias


def _moedas_da_linha(coins: str) -> list[str]:
    """Coins for the reading commands, refused by name when empty
    or duplicated: '--coins bitcoin,bitcoin' printed bitcoin twice
    with two DIFFERENT synthetic scores, and an empty list exited 0
    (hidden clients, 2026-12-18). The live cycle does not pass
    through here."""
    moedas = [c.strip() for c in coins.split(",") if c.strip()]
    if not moedas:
        raise SystemExit("Refused: --coins is empty; name at least "
                         "one coin, e.g. --coins bitcoin,ethereum.")
    repetidas = sorted({m for m in moedas if moedas.count(m) > 1})
    if repetidas:
        raise SystemExit(
            f"Refused: --coins repeats {repetidas}; one coin, one "
            "series -- a duplicate would be scored and sized twice.")
    return moedas


def _carregar_series(coins: str, days: int, demo: bool,
                     silencioso: bool = False, validar_moedas: bool = False):
    # silencioso is for the named machine path (score --json): the
    # JSON itself carries the demo label, so chatter on stdout would
    # only break the parser.
    diz = (lambda *a, **k: None) if silencioso else print
    moedas = (_moedas_da_linha(coins) if validar_moedas
              else [c.strip() for c in coins.split(",") if c.strip()])
    if demo:
        diz(f"{MARCA_DEMO}. No internet, no real money.\n"
            f"{FRASE_DEMO}\n")
        return gerar_dados_sinteticos(moedas, dias=days), moedas
    diz("Fetching prices from Binance (public API, no login, no key)...\n")
    series = buscar_precos_binance(moedas, dias=days)
    if series:
        # Gate P0.2: never mix price sources inside one cycle. If
        # Binance answered for some coins, the missing ones are
        # skipped this cycle (recorded as absent) instead of being
        # filled from CoinGecko — a score computed on one source is
        # not comparable to a score computed on another, and a
        # mixed cycle could never be re-run or audited as one
        # measurement. CoinGecko is a whole-cycle fallback only.
        faltando = [m for m in moedas if m not in {s.moeda for s in series}]
        if faltando:
            diz(f"Binance did not return {faltando}; skipping those coins "
                  "this cycle (no source mixing, gate P0.2).\n")
        return series, moedas
    diz("Binance returned nothing; CoinGecko as whole-cycle fallback...\n")
    return buscar_precos_coingecko(moedas, dias=days), moedas


def _fmt_num(valor, casas: int = 2, sufixo: str = "") -> str:
    """A missing number is a dash for a human, never a raw None."""
    return "—" if valor is None else f"{valor:.{casas}f}{sufixo}"


def _mostrar_scores(series, detalhe: bool = False) -> list[dict]:
    """Aligned table, not a raw Python dict dump (the clean-clone demo
    got 20 lines of ~350 characters with None and components). No
    code in this repository parsed that dump — checked 2026-12-18 —
    and machines now have a named path instead: ``score --json``.
    Components appear only with --detalhe."""
    scores = [pontuar(s) for s in series]
    print("=== Scores (last day) ===")
    if not scores:
        print("No coin scored (no price series).")
        return scores
    largura = max(len("Coin"), *(len(str(s.get("moeda", ""))) for s in scores))
    print(f"{'Coin':<{largura}s}  {'Score':>6s}  {'Trend':>9s}  "
          f"{'7d momentum':>12s}  {'Volatility':>11s}")
    for s in scores:
        print(f"{str(s.get('moeda', '')):<{largura}s}  "
              f"{_fmt_num(s.get('score'), 1):>6s}  "
              f"{_fmt_num(s.get('tendencia_pct'), 2, '%'):>9s}  "
              f"{_fmt_num(s.get('momentum_7d_pct'), 2, '%'):>12s}  "
              f"{_fmt_num(s.get('volatilidade_diaria_pct'), 2, '%'):>11s}"
              + (f"  ({s['motivo']})" if s.get("motivo") else ""))
        if detalhe and s.get("componentes"):
            c = s["componentes"]
            print(f"{'':<{largura}s}  trend {_fmt_num(c.get('tendencia'), 1)} | "
                  f"momentum {_fmt_num(c.get('momentum'), 1)} | "
                  f"volume {_fmt_num(c.get('volume'), 1)} | "
                  f"volatility {_fmt_num(c.get('volatilidade'), 1)} | "
                  f"stability {_fmt_num(c.get('estabilidade'), 1)} | "
                  f"liquidity adjustment {_fmt_num(c.get('ajuste_liquidez'), 1)} | "
                  f"sharp drops (30d): {s.get('quedas_bruscas_30d', '—')} | "
                  f"24h volume: "
                  + (f"US$ {s['volume_24h_usd']:,.0f}"
                     if s.get("volume_24h_usd") is not None else "not provided")
                  + " | liquidity: "
                  + (f"US$ {s['liquidez_usd']:,.0f}"
                     if s.get("liquidez_usd") is not None else "not provided"))
    return scores


def _tem_pnl_short(resultado: dict) -> bool:
    """Gate P0.3: does this result's return/value contain short P&L?
    Flag from the backtest, with the trade list as fallback for
    older result dicts."""
    return bool(resultado.get("pnl_short_provisorio")
                or any(getattr(t, "tipo", None) == "short"
                       for t in resultado.get("trades", [])))


def _mostrar_backtest(resultado: dict) -> None:
    print("\n=== Backtest (fictitious money) ===")
    print(f"Initial capital: US$ {resultado['capital_inicial']:,.2f}")
    print(f"Final value:     US$ {resultado['valor_final']:,.2f}")
    print(f"Return:          {resultado['retorno_pct']}%")
    if "sintetico" in (resultado.get("fontes_preco") or {}).values():
        # Next to the number, not only at the top of the run: the
        # fixed-seed demo return is the number that sticks.
        print(f"⚠️ {MARCA_DEMO}. {FRASE_DEMO}")
    if _tem_pnl_short(resultado):
        print(f"⚠️ {MARCA_PNL_SHORT_PROVISORIO}")
    print(f"Max drawdown:    {resultado['drawdown_max_pct']}%")
    print(f"Sharpe:          {_fmt_num(resultado.get('sharpe'))}")
    print(f"Sortino:         {_fmt_num(resultado.get('sortino'))}")
    win = resultado.get('win_rate_pct')
    print(f"Win rate:        {f'{win}%' if win is not None else '— (no closed trades)'}")
    cagr = resultado.get('cagr_pct')
    print(f"CAGR:            {f'{cagr}%' if cagr is not None else '— (period shorter than 1 year)'}")
    print(f"Trades:          {resultado['num_trades']}")
    print("Final positions: "
          + (", ".join(resultado["posicoes_finais"]) or "none"))


def _cmd_score(args) -> None:
    series, _ = _carregar_series(args.coins, args.days, args.demo,
                                 silencioso=getattr(args, "json", False),
                                 validar_moedas=True)
    if getattr(args, "json", False):
        import json as _json
        print(_json.dumps({
            "demo": bool(args.demo),
            "synthetic_data": any(s.fonte == "sintetico" for s in series),
            "price_sources": {s.moeda: s.fonte for s in series},
            "scores": [pontuar(s) for s in series],
            "warning": "Simulation. Not a forecast or investment advice.",
        }, indent=2, ensure_ascii=False))
        return
    _mostrar_scores(series, detalhe=getattr(args, "detalhe", False))


def _cmd_backtest(args) -> None:
    if getattr(args, "gravar_snapshot", ""):
        # Before any fetch or record, in both branches below (the
        # normal one and --ate): --gravar-snapshot had no record
        # fence.  Proven on a copy of the live state: `backtest
        # --demo --days 60 --gravar-snapshot state/estado.json`
        # (and the same flag on a sleeve state and on the wallet
        # registry) exited 0 and replaced those records with
        # snapshot JSON -- the same defect class closed for --saida
        # in 0.7.17/0.7.18/0.7.19.
        try:
            _recusar_saida_nos_registros(
                args.gravar_snapshot, Path("state"), "backtest",
                frase_saida="--gravar-snapshot is a new snapshot file")
        except ValueError as e:   # named refusal, never a traceback
            raise SystemExit(f"Backtest refused: {e}") from None
    if args.snapshot:
        # Gate P0.1: re-run on the recorded closes, exactly as published.
        try:
            series = carregar_snapshot(args.snapshot)
        except (OSError, ValueError) as e:
            # A mistyped path or a malformed snapshot is a named
            # refusal, not a traceback (hidden clients, 2026-12-18).
            raise SystemExit(f"Snapshot refused: {e}") from None
        print(f"Recorded snapshot: {args.snapshot} "
              f"({len(series)} coins, {len(series[0].precos)} closed "
              f"daily closes each)\n")
    elif args.ate:
        # Gate P1.2: a disjoint historical regime, recorded so it can
        # be re-run exactly. Binance only — a historical window from
        # a second source would not be comparable (P0.2).
        from datetime import datetime, timedelta, timezone
        try:
            fim = datetime.strptime(args.ate, "%Y-%m-%d").replace(
                tzinfo=timezone.utc)
        except ValueError:
            raise SystemExit(
                f"Refused: --ate {args.ate!r} is not a UTC date as "
                "YYYY-MM-DD (e.g. 2026-06-30); nothing was fetched "
                "or recorded.") from None
        ate_ms = int((fim + timedelta(days=1)).timestamp() * 1000) - 1
        moedas = [c.strip() for c in args.coins.split(",") if c.strip()]
        print(f"Fetching {args.days} closed daily closes ending "
              f"{args.ate} (UTC) from Binance...\n")
        series = buscar_precos_binance(moedas, dias=args.days,
                                       ate_ms=ate_ms)
        faltando = [m for m in moedas
                    if m not in {s.moeda for s in series}]
        if faltando or any(len(s.precos) != args.days for s in series):
            raise SystemExit(
                f"Historical window incomplete (missing/short: "
                f"{faltando}); refusing to record a partial regime.")
        if args.gravar_snapshot:
            inicio = fim - timedelta(days=args.days - 1)
            salvar_snapshot(
                series, args.gravar_snapshot,
                datetime.now(timezone.utc).isoformat(),
                janela=(f"{inicio.date().isoformat()}..{args.ate} UTC, "
                        f"{args.days} closed daily closes, Binance"))
            print(f"Snapshot recorded: {args.gravar_snapshot}\n")
    else:
        series, _ = _carregar_series(args.coins, args.days, args.demo, validar_moedas=True)
        if args.gravar_snapshot:
            from datetime import datetime, timezone
            salvar_snapshot(series, args.gravar_snapshot,
                            datetime.now(timezone.utc).isoformat())
            print(f"Snapshot recorded: {args.gravar_snapshot}\n")
    # Gate P0.1/P0.4: one engine (agente.rodar_ciclo), three numbers —
    # thesis vs buy-and-hold vs DCA, same period, same fees.
    try:
        comp = rodar_comparacao(
            series, Config(), variante=args.variante,
            execucao_atrasada=args.execucao_atrasada)
    except ValueError as e:   # e.g. a mistyped --variante, named
        raise SystemExit(f"Backtest refused: {e}") from None
    resultado = comp["tese"]
    print(f"Variant: {resultado['variante']} ({resultado['versao']}) | "
          f"engine: {resultado['motor']} | period: {comp['periodo_dias']} days")
    _fontes = resultado.get("fontes_preco") or {}
    _unicas = sorted(set(_fontes.values()))
    print("Price sources (gate P0.2): "
          + (f"{_unicas[0]} (all {len(_fontes)} coins)"
             if len(_unicas) == 1
             else ", ".join(f"{m}: {f}" for m, f in sorted(_fontes.items()))
             or "not recorded"))
    _mostrar_backtest(resultado)
    print(f"Execution model: {resultado['modelo_execucao']}")
    print("\n=== Three numbers, same period (gate P0.4) ===")
    for nome, r in (("Thesis", comp["tese"]),
                    ("Buy-and-hold", comp["buy_and_hold"]),
                    ("DCA (weekly)", comp["dca"])):
        print(f"{nome:14s} final US$ {r['valor_final']:,.2f} | "
              f"return {r['retorno_pct']}% | max drawdown "
              f"{r['drawdown_max_pct']}% | trades {r['num_trades']} | "
              f"fees US$ {r['taxas_total_usd']:,.2f}")
        if _tem_pnl_short(r):
            print(f"⚠️ {nome}: {MARCA_PNL_SHORT_PROVISORIO}")
    if args.walk_forward:
        wf = rodar_walk_forward(
            series, Config(), variante=args.variante,
            execucao_atrasada=args.execucao_atrasada)
        print("\n=== Walk-forward (70% train / 30% test) ===")
        print(f"Train: {wf['treino']['retorno_pct']}% | Test: {wf['teste']['retorno_pct']}%")
        if _tem_pnl_short(wf["treino"]) or _tem_pnl_short(wf["teste"]):
            print(f"⚠️ {MARCA_PNL_SHORT_PROVISORIO}")
        print(f"Overfitting warning: {'YES' if wf['aviso_overfitting'] else 'not detected'}")



def _cmd_sinais_futuros(args) -> None:
    """Read-only forward-outcome study; never writes the paper state."""
    if args.snapshot and args.demo:
        raise SystemExit("Refused: --snapshot and --demo are mutually exclusive.")
    if args.snapshot:
        try:
            series = carregar_snapshot(args.snapshot)
        except (OSError, ValueError) as e:
            raise SystemExit(f"Snapshot refused: {e}") from None
    else:
        series, _ = _carregar_series(
            args.coins, args.days, args.demo,
            silencioso=args.json, validar_moedas=True)
    try:
        horizontes = tuple(
            int(x.strip()) for x in args.horizontes.split(",") if x.strip())
        resultado = avaliar_sinais_futuros(
            series, Config(), horizontes=horizontes)
    except (TypeError, ValueError) as e:
        raise SystemExit(f"Forward signal study refused: {e}") from None
    if args.json:
        import json as _json
        print(_json.dumps({
            "synthetic_data": bool(args.demo),
            "price_sources": {s.moeda: s.fonte for s in series},
            "study": resultado,
        }, indent=2, ensure_ascii=False))
        return

    def fmt(value, decimals=3):
        return "not available" if value is None else f"{value:.{decimals}f}%"

    print("Forward signal study — descriptive only, not a forecast or P1 evidence")
    print(f"Daily closes: {resultado['periodo_fechamentos_diarios']} | "
          f"assets: {len(resultado['ativos'])} | source: {resultado['fonte_precos']}")
    for h, bloco in resultado["horizontes"].items():
        base, regra = bloco["todos_os_sinais"], bloco["regra_controle"]
        print(f"\nHorizon: {h} day(s)")
        print(f"  All signals: n={base['observacoes']} | "
              f"net mean={fmt(base['retorno_liquido_medio_pct'])} | "
              f"net win rate={fmt(base['acerto_liquido_pct'], 2)}")
        print(f"  Current controle entry: n={regra['observacoes']} | "
              f"net mean={fmt(regra['retorno_liquido_medio_pct'])} | "
              f"net median={fmt(regra['retorno_liquido_mediano_pct'])} | "
              f"net win rate={fmt(regra['acerto_liquido_pct'], 2)}")
        if not regra["amostra_descritiva_suficiente"]:
            print("  INSUFFICIENT DESCRIPTIVE SAMPLE for the current entry rule.")
        print("  Momentum buckets (net mean / n):")
        for faixa in bloco["faixas_momentum"]:
            print(f"    {faixa['faixa_momentum_7d']}: "
                  f"{fmt(faixa['retorno_liquido_medio_pct'])} / "
                  f"{faixa['observacoes']}")
    print("\nMethod: signal at close t; proxy entry at close t+1; "
          "exit at close t+1+h; spot fee + slippage on both sides.")
    print("Limits: no intraday OHLC, stops, depth or portfolio simulation; "
          "cross-asset observations are correlated; multiple comparisons "
          "are descriptive only.")



def _cmd_dex(args) -> None:
    if args.token:
        pares = buscar_pares_por_token(args.token, limite=args.limite)
    elif args.busca:
        pares = buscar_pares_por_busca(args.busca, limite=args.limite)
    else:
        raise SystemExit("Refused: dex needs --busca <text> or "
                         "--token <address>; nothing was searched.")
    if not pares:
        print("No pair found (or network unavailable).")
        return
    for par in pares:
        risco = avaliar_risco(par.como_dicionario())
        print(f"\n{par.par} — {par.chain} / {par.dex}")
        print(f"  Price: US$ {par.preco_usd} | Liquidity: US$ {par.liquidez_usd:,.0f} "
              f"| 24h volume: US$ {par.volume_24h:,.0f}")
        idade = ("unknown (the source sent no creation time)"
                 if par.idade_par_dias is None
                 else f"{par.idade_par_dias} days")
        print(f"  Market cap: US$ {par.market_cap:,.0f} | Pair age: {idade}")
        print("  Anti-scam: "
              + ("passed the filter" if risco["aprovado"]
                 else "did NOT pass the filter")
              + f" | risk level: {risco['risco']}")
        for motivo in risco["motivos_reprovacao"]:
            print(f"    - REJECTED: {motivo}")
        for alerta in risco["alertas"]:
            print(f"    - Warning: {alerta}")
        print(f"    {risco['aviso']}")


def _cmd_relatorio_financeiro(args) -> None:
    from pathlib import Path as _Path
    from simulador.autoavaliacao import _ler_estado
    historico, evolucao = _Path(args.historico), _Path(args.evolucao)
    try:
        caminho = gerar_relatorio_financeiro(historico, evolucao, args.saida)
        # The terminal must tell the same story as the HTML: the old
        # summary was recomputed WITHOUT the wallet state, so a legacy
        # open short lost its provisional-P&L mark here while the HTML
        # carried it, and missing files printed a calm US$ 10,000,
        # 0.0% with no word that nothing was found.
        r = resumir_financeiro(
            _ler_csv_fin(historico), _ler_csv_fin(evolucao),
            estado=_ler_estado(evolucao.parent / "estado.json"))
    except ValueError as e:   # named refusal, never a traceback
        raise SystemExit(f"Financial report refused: {e}") from None
    except OSError as e:      # e.g. --saida pointing at a directory
        raise SystemExit(
            f"Financial report refused: could not write {args.saida} "
            f"({e.strerror or e}); --saida is the HTML file to create, "
            "not a folder. Nothing was changed.") from None
    print(f"Financial report generated: {caminho}")
    for caminho_csv, rotulo in ((historico, "history"),
                                (evolucao, "evolution")):
        if not caminho_csv.exists():
            print(f"⚠️ No {rotulo} file was found at {caminho_csv}: "
                  "the numbers below are empty/initial capital, not a "
                  "record (the HTML says the same).")
    # The reconciled cycles and fees lines too, not only the counts:
    # measured 2026-12-18, a history cycle with no evolution row and
    # fees of US$ 1.00 against US$ 999.00 recorded were named in the
    # HTML and dropped here, so the hurried terminal reader saw a
    # calm "Cycles: 2 ... Total fees: US$ 1.00".
    print(r["linha_ciclos"])
    print(f"Cycles: {r['ciclos']} | Buys: {r['compras']} | Sells: {r['vendas']} | "
          f"Idle: {r['parado']}")
    print(f"Initial capital: US$ {r['capital_inicial']:,.2f} | "
          f"Final value: US$ {r['valor_final_usd']:,.2f} | "
          f"Gain/loss: US$ {r['ganho_perda_usd']:,.2f} ({r['retorno_pct']}%) | "
          f"Total fees: US$ {r['taxas_totais_usd']:,.2f}")
    if r.get("pnl_short_provisorio"):
        print(f"⚠️ {MARCA_PNL_SHORT_PROVISORIO}")
    print(r["linha_taxas"])
    print(r["linha_caixa"])
    if r.get("linha_retorno_registrado"):
        print(f"⚠️ {r['linha_retorno_registrado']}")


def _pasta_de_estado(state: str) -> Path:
    """``--state`` for the reading gate commands, refused by name.

    The module CLIs learned this in 0.7.5 and these subcommands did
    not (hidden clients of 0.7.7): a mistyped or file ``--state``
    read as a calm 0-day sample at exit 0, byte-identical to an
    empty one, so a reader went looking for a sample that existed
    somewhere else.  An existing empty folder is still an unborn
    sample and reads as one; only the path is judged here, never a
    collector number.
    """
    pasta = Path(state)
    if not pasta.is_dir():
        raise SystemExit(
            f"Refused: the state folder {state!r} does not exist or "
            "is not a folder (wrong path, or run outside the "
            "repository root?); no number was invented.")
    return pasta


def _coletar_ou_recusar(rotulo: str, coletar):
    """A collector's named refusal, never its traceback: corrupt
    gate evidence (a NaN total, measured 2026-12-18) used to escape
    these commands as a raw Python traceback, while the panel and
    the cohort report already refused the same class by name."""
    import csv as _csv
    try:
        return coletar()
    except (ValueError, OSError, _csv.Error) as e:
        raise SystemExit(f"{rotulo} refused: {e}") from None


def _cmd_portao_p1(args) -> None:
    # Verdict first (2026-12-18): the verdict used to sit under
    # hundreds of lines of JSON, and the trailing verdict meant
    # stdout was not parseable JSON either -- no consumer in this
    # repository parses it (workflows, scripts and tests checked),
    # and machines now have the named --json path.  Presentation
    # only: the collector, every number and the gate are untouched,
    # and the blocks below are the evaluation's own words.
    import json as _json
    from simulador.evidencia_p1 import coletar_evidencia_p1
    pasta = _pasta_de_estado(args.state)
    resultado = _coletar_ou_recusar(
        "Gate P1", lambda: coletar_evidencia_p1(pasta))
    if getattr(args, "json", False):
        print(_json.dumps(resultado, indent=2, ensure_ascii=False,
                          allow_nan=False))
        return
    controle = resultado["teses"]["controle"]
    avaliacao = resultado["avaliacao_controle"]
    print(f"Gate P1 (controle): {controle['dias_ao_vivo']} live days, "
          f"{controle['trades_fechados']} closed trades since the P0 "
          "closure; verdict: "
          + ("APPROVED" if avaliacao["aprovado"]
             else "not approved yet (what is still missing, in the "
                  "gate's own words, right below)"))
    for bloqueio in avaliacao.get("bloqueios", []):
        print(f"- {bloqueio}")
    if controle.get("marca_pnl_short"):
        print(f"⚠️ {MARCA_PNL_SHORT_PROVISORIO}")
    print("\nEvidence (JSON, the same numbers; --json for machines):")
    print(_json.dumps(resultado, indent=2, ensure_ascii=False))


def _cmd_portao_p2(args) -> None:
    # Verdict first and a named --json, as P1 learned in 0.7.6: this
    # verdict still sat under the JSON evidence, and the trailing
    # verdict meant stdout was not parseable either (no workflow,
    # script or test in this repository parses it -- checked
    # 2026-12-18).  Presentation only: collectors and numbers
    # untouched, the blocks below in the gate's own words.
    import json as _json
    from simulador.evidencia_p1 import coletar_evidencia_p1
    from simulador.evidencia_p2 import coletar_evidencia_p2
    pasta = _pasta_de_estado(args.state)

    def _coletar():
        p1 = coletar_evidencia_p1(pasta)["avaliacao_controle"]["aprovado"]
        return p1, coletar_evidencia_p2(
            pasta / "testnet" / "registro.jsonl", p1_aprovado=p1)

    p1, resultado = _coletar_ou_recusar("Gate P2", _coletar)
    if getattr(args, "json", False):
        print(_json.dumps(resultado, indent=2, ensure_ascii=False,
                          allow_nan=False))
        return
    print(f"Gate P2 (testnet): {resultado['evidencias']['dias_testnet']} "
          f"testnet day(s); P1 {'approved' if p1 else 'not approved yet'}; "
          "verdict: "
          + ("APPROVED" if resultado["avaliacao"]["aprovado"]
             else "not approved yet (what is still missing, in the "
                  "gate's own words, right below)")
          + " — preparation only, no mainnet, no real money")
    for bloqueio in resultado["avaliacao"].get("bloqueios", []):
        print(f"- {bloqueio}")
    print("\nEvidence (JSON, the same numbers; --json for machines):")
    print(_json.dumps(resultado, indent=2, ensure_ascii=False,
                      allow_nan=False))


def _cmd_funding_evidencia(args) -> None:
    # Verdict first and a named --json, same 0.7.6 P1 lesson and the
    # same check for consumers (none parses this stdout).  The clock,
    # the streak and every number are the collector's, untouched.
    import json as _json
    from simulador.evidencia_funding import coletar_evidencia_funding
    pasta = _pasta_de_estado(args.state)
    resultado = _coletar_ou_recusar(
        "Gate P0.3 funding evidence",
        lambda: coletar_evidencia_funding(pasta))
    if getattr(args, "json", False):
        print(_json.dumps(resultado, indent=2, ensure_ascii=False,
                          allow_nan=False))
        return
    print(f"Gate P0.3 funding, LIVE clock: "
          f"{resultado['dias_consecutivos']} of 7 consecutive covered "
          f"day(s) ({resultado['sequencia_horas']}h, "
          f"{resultado['ciclos_na_sequencia']} cycles), "
          + ("7-day clock complete" if resultado["elegivel_7_dias"]
             else "7-day clock not complete yet")
          + (f", completes {resultado['elegivel_em']} if every coming "
             f"cycle stays covered" if resultado["elegivel_em"] else "")
          + "; new shorts stay suspended until a dated verification "
            "decision (PORTAO.md).")
    for rotulo, chave in (("OKX settled proxy", "liquidado_okx_proxy"),
                          ("Binance official archive",
                           "liquidado_binance_oficial")):
        d = resultado.get(chave)
        if d:
            print(f"Settled-data coverage ({rotulo}): "
                  f"{d['dias_completos_consecutivos']} consecutive "
                  f"complete day(s), {d['dias_completos_total']} total, "
                  f"latest {d['ultimo_dia_completo']} — data coverage "
                  f"only; backfill never advances the live clock.")
    print("\nEvidence (JSON, the same numbers; --json for machines):")
    print(_json.dumps(resultado, indent=2, ensure_ascii=False,
                      allow_nan=False))


def _cmd_funding_coletar(args) -> None:
    """Imports real settled funding (OKX proxy + Binance official
    archive) into state/funding_liquidado.csv. Backfill is settled
    data collected later, labelled as such in every row; it never
    flips funding_verificado or reopens shorts."""
    import json as _json
    from datetime import datetime, timezone
    from simulador.funding_liquidado import coletar_liquidado
    resumo = coletar_liquidado(Path(args.state) / "funding_liquidado.csv",
                               datetime.now(timezone.utc),
                               coleta="backfill")
    print(_json.dumps(resumo, indent=2, ensure_ascii=False))


def _rodar_uma_tese(series, config, estado_path, historico_path, evolucao_path,
                    variante: str, funding_rates: dict, agora: str,
                    funding_fontes: dict | None = None,
                    funding_liquidado: list | None = None) -> dict:
    """Runs one cycle of ONE thesis (controle or sleeve) and persists its state.

    Each thesis has its own virtual wallet and its own
    state/history/evolution files — the theses never mix.
    """
    # Idempotency (ciclo_idempotente.py, 2026-12-18): a journal left
    # by a crash mid-persistence is finished exactly once before
    # anything new is decided, and the same hourly cycle arriving
    # twice is refused below instead of charging funding again and
    # shifting DCA's clock. A normal cycle writes what it always
    # wrote, plus the ultimo_ciclo_em marker (equivalence tested).
    from simulador.ciclo_idempotente import (
        aplicar_journal, gravar_journal, mensagem_recusa_ciclo,
        recusa_ciclo, recuperar_ciclo_pendente, ultimo_ciclo_em)
    _recuperado = recuperar_ciclo_pendente(
        estado_path, historico_path, evolucao_path, config)
    if _recuperado is not None:
        print(f"ALERT: [{variante}] a crashed cycle "
              f"({_recuperado['quando']}) was finished exactly once "
              "from its journal; no buy or funding was duplicated")
    estado = carregar_estado(estado_path)
    _historico_antes = (_ler_csv_fin(historico_path)
                        if historico_path.exists() else [])
    _linhas_evolucao = _ler_csv_fin(evolucao_path) if evolucao_path.exists() else []
    _ultimo = ultimo_ciclo_em(estado, _linhas_evolucao, _historico_antes)
    _recusa = recusa_ciclo(agora, _ultimo)
    if _recusa:
        # Same refusal, same untouched files; the words fit the case
        # (item 13) and now the field does too (named queue
        # 2026-12-18): a last cycle in the future is not a duplicate,
        # so it no longer returns duplicado_ignorado True under an
        # alert saying the opposite.  Nothing in production reads
        # that field -- _uma_carteira discards this return whole, and
        # the skip already happened above -- so no skip can break; a
        # real duplicate keeps it exactly, and ciclo_recusado is the
        # field for "it was skipped", whichever refusal it was.
        print(f"ALERT: [{variante}] {mensagem_recusa_ciclo(agora, _ultimo)}")
        return {"quando": agora,
                "duplicado_ignorado": _recusa == "duplicado",
                "ciclo_recusado": True, "recusa": _recusa,
                "ultimo_ciclo_em": _ultimo.isoformat(), "variante": variante}
    carteira = Carteira(config)
    if estado.get("caixa_usd") is not None:
        carteira.caixa_usd = estado["caixa_usd"]
        carteira.posicoes = estado.get("posicoes", {})
        carteira.funding_acumulado_usd = estado.get("funding_acumulado_usd", 0.0)
        carteira.cooldowns = estado.get("cooldowns", {})
    shorts_abertos = [m for m, p in carteira.posicoes.items()
                      if p.get("qtd", 0) < 0]
    _posicoes_antes = {m: dict(p) for m, p in carteira.posicoes.items()}
    _caixa_inicio = carteira.caixa_usd
    ciclo_atual = estado.get("ciclos", 0) + 1
    # Risk governor (gate P0.5): judge this wallet's value history
    # before deciding. Ruler sleeves ignore the verdict inside
    # rodar_ciclo; alerts are recorded in the history below.
    from datetime import datetime as _dt
    from simulador.governador import avaliar_governador, pontos_da_evolucao
    _precos_antes = {s.moeda: s.preco_execucao for s in series if s.preco_execucao is not None}
    _valor_inicio = carteira.valor_total(_precos_antes)
    governador = avaliar_governador(
        pontos_da_evolucao(_linhas_evolucao),
        carteira.valor_total(_precos_antes),
        _dt.fromisoformat(agora), config)
    decisoes = rodar_ciclo(series, carteira, config, funding_rates=funding_rates,
                           funding_fontes=funding_fontes,
                           variante=variante, agora=agora, ciclo=ciclo_atual,
                           governador=governador)
    _fontes = {s.moeda: s.fonte for s in series}
    for _alerta in governador["alertas"]:
        decisoes.append({"quando": agora, "moeda": "", "acao": "alerta",
                         "preco": 0.0, "score": 0.0, "motivo": _alerta,
                         "taxas_usd": 0.0, "valor_usd": 0.0,
                         "fonte_preco": "sem_serie"})
    # Gate P0.3 re-measurement (2026-12-17): settlements charged as
    # zero before the first hourly accrual, one auditable correction
    # row each, idempotent through this wallet's own history. Later
    # settlements are already accrued hourly and are never corrected
    # again (no double count). No ledger, no correction.
    if funding_liquidado:
        from simulador.funding_liquidado import calcular_correcoes
        _correcoes, _resumo_corr = calcular_correcoes(
            _historico_antes, _posicoes_antes, funding_liquidado, agora)
        for _c in _correcoes:
            carteira.caixa_usd += _c["valor_usd"]
            carteira.funding_acumulado_usd = round(
                carteira.funding_acumulado_usd + _c["valor_usd"], 4)
            _c["fonte_preco"] = _fontes.get(_c["moeda"], "sem_serie")
            decisoes.append(_c)
        if _correcoes:
            print(f"[{variante}] Settled-funding corrections: "
                  f"{_resumo_corr}")
    # Per coin, not only when every source failed: a cycle missing
    # one open short's rate must not count as covered (2026-12-17).
    _sem_rate = [m for m in shorts_abertos
                 if (funding_rates or {}).get(m) is None]
    if _sem_rate:
        for _m in _sem_rate:
            decisoes.append({"quando": agora, "moeda": _m, "acao": "funding",
                             "preco": 0.0, "score": 0.0,
                             "motivo": "Funding not calculated this cycle (Binance futures API and OKX fallback unavailable); nothing charged",
                             "taxas_usd": 0.0, "valor_usd": 0.0,
                             "fonte_preco": _fontes.get(_m, "sem_serie")})
    for d in decisoes:
        print(f"[{variante}] {d['quando']} | {d['moeda']} | {d['acao']} | score {d['score']} | "
              f"price US$ {d['preco']} | fees US$ {d['taxas_usd']} | {d['motivo']}")
    # Accumulated trades and fees over the whole history, from the
    # copy already read this cycle plus this cycle's rows -- the same
    # sums the old code got by re-reading the file twice after
    # appending (CSV round-trips Python floats exactly).
    _todas = _historico_antes + decisoes
    trades_total = (sum(1 for _l in _todas
                        if _l.get("acao") in ("compra", "venda", "short"))
                    if _todas or historico_path.exists()
                    else len(carteira.trades))
    taxas_acumuladas = 0.0
    historico_tem_short = False
    for _linha in _todas:
        if _linha.get("acao") in ("short", "funding"):
            historico_tem_short = True
        _bruta = _linha.get("taxas_usd")
        if _bruta in (None, ""):
            continue
        # A corrupt fee refuses this wallet by name, before the
        # journal (2026-12-18 seams): NaN/infinity crashed the
        # journal unnamed every cycle, text was silently read as
        # zero and a negative fee wrote negative accumulated fees
        # into the evolution the panel then refused. Nothing has
        # been written yet, so the evidence stands as it was.
        try:
            _taxa = float(_bruta) if not isinstance(_bruta, bool) else math.nan
        except (TypeError, ValueError, OverflowError):
            _taxa = math.nan
        if not math.isfinite(_taxa) or _taxa < 0:
            raise RuntimeError(
                f"[{variante}] history fee at "
                f"{_linha.get('quando') or 'a row with no timestamp'} "
                f"is not a finite, non-negative number ({_bruta!r}); "
                "refusing this wallet's cycle instead of writing "
                "invented accumulated fees")
        taxas_acumuladas += _taxa
    precos = {s.moeda: s.preco_execucao for s in series if s.preco_execucao is not None}
    # Journal first, files second, journal deleted last: a crash
    # anywhere in persistence is finished exactly once next cycle,
    # never bought or charged twice (ciclo_idempotente.py).
    _journal = {
        "versao": 1, "quando": agora, "ciclo": ciclo_atual,
        "decisoes": decisoes,
        "carteira": {"caixa_usd": carteira.caixa_usd,
                     "posicoes": carteira.posicoes,
                     "funding_acumulado_usd": carteira.funding_acumulado_usd,
                     "cooldowns": carteira.cooldowns},
        "trades_total": trades_total,
        "taxas_acumuladas": taxas_acumuladas,
        "precos": precos, "capital_inicial": config.capital_inicial}
    _caminho_journal = gravar_journal(estado_path, _journal)
    evolucao = aplicar_journal(_journal, estado_path, historico_path,
                               evolucao_path, config,
                               historico_antes=_historico_antes,
                               evolucao_antes=_linhas_evolucao)
    _caminho_journal.unlink()
    print(f"[{variante}] Fictitious stablecoin cash ({config.stablecoin.upper()}): US$ {carteira.caixa_usd:,.2f} | "
          f"Fictitious total value: US$ {carteira.valor_total(precos):,.2f} | "
          f"Return: {evolucao['retorno_pct']}% | Accumulated fees: US$ {evolucao['taxas_acumuladas_usd']:.2f} | "
          f"Accumulated funding: US$ {carteira.funding_acumulado_usd:+.4f} | "
          f"Positions: {list(carteira.posicoes)}")
    # Gate P0.3: the total value/return above contain short P&L
    # (open short position, or a short/funding row already in the
    # history) with no funding term — say so next to the numbers.
    if historico_tem_short or any(
            p.get("qtd", 0) < 0 for p in carteira.posicoes.values()):
        print(f"[{variante}] ⚠️ {MARCA_PNL_SHORT_PROVISORIO}")
    # Shadow order intents (ruler R02, 2026-12-17): only now, after
    # the cycle has decided, traded and persisted, reconstruct one
    # canonical intent per trade actually made (decision rows + the
    # before/after book), record the offline guard's verdict, and
    # touch nothing else. The live path still trades directly --
    # refactoring it mid-sample would break the P1 measurement -- so
    # this tape is the equivalence oracle that refactor must later
    # reproduce, not a claim that the strategy already emits intents.
    # Fail-open like every shadow: an alert, never a dead cycle.
    try:
        from simulador.intencoes_sombra import registrar_intencoes_sombra
        _sombra = registrar_intencoes_sombra(
            estado_path.parent / "intencoes_sombra.csv",
            modelo=variante, ciclo=ciclo_atual, agora=agora,
            decisoes=decisoes, posicoes_antes=_posicoes_antes,
            posicoes_depois={m: dict(p)
                             for m, p in carteira.posicoes.items()},
            caixa_inicio_usd=_caixa_inicio, config=config,
            valor_atual_usd=_valor_inicio if _valor_inicio > 0 else None)
        if _sombra["gravadas"] or _sombra["divergencias"]:
            print(f"[{variante}] Shadow intents: {_sombra}")
    except Exception as _e:  # noqa: BLE001 -- shadow must not end the sample
        print(f"ALERT: [{variante}] shadow intents failed "
              f"({type(_e).__name__}: {_e}); cycle continues, the "
              "wallet and history above are already persisted")
    return evolucao


def _cmd_ciclo(args) -> None:
    """One cycle of the 24/7 agent: decides, trades (fictitiously) and saves the state.

    Runs the controle thesis (the current one, already running) and, in the
    same cycle and at the same prices, the sleeves defined in SLEEVES — each
    with its own virtual wallet of US$ 10,000 and its files in state/sleeves/<name>/.
    """
    # Synthetic data never enters a cycle (hidden defect found by
    # reading, 2026-12-18): 'ciclo --demo' used to load generated
    # prices and then run the whole live path on them -- real funding
    # fetched and recorded, shadow tapes, controle and every sleeve
    # decided, traded and persisted into state/, self-assessment
    # rewritten; only the cohort was skipped. One curious command in
    # a clone would have polluted the pre-registered P1 sample with
    # a random walk. A cycle writes live state by definition, so the
    # demo is refused here, before any loading, network or write --
    # not redirected to some other state tree a reader might later
    # mistake for the sample. The synthetic-source check after the
    # load below closes the same hole for any future loader.
    if getattr(args, "demo", False):
        raise SystemExit(
            "Refused: 'ciclo --demo' would run generated prices "
            "through the live cycle and persist them into state/ "
            "(controle, sleeves, funding and shadow tapes), "
            "polluting the pre-registered sample. Nothing was "
            "fetched, decided, traded or written. For labelled "
            "synthetic data use '--demo' with no subcommand, or "
            "'score --demo', 'backtest --demo' or 'relatorio --demo'.")
    from datetime import datetime, timezone as _tz
    from pathlib import Path as _Path
    from simulador.agente import SLEEVES
    series, _ = _carregar_series(args.coins, args.days, args.demo)
    if not series:
        # CoinGecko rate-limited all coins: not an agent error,
        # just wait for the next cycle. Exits without failing the workflow.
        print("No prices this cycle (CoinGecko limit). Nothing was traded; trying again next cycle.")
        return
    if any(s.fonte == "sintetico" for s in series):
        raise SystemExit(
            "Refused: synthetic price series reached the live cycle; "
            "nothing was fetched, decided, traded or written. A "
            "cycle persists into state/, so it only ever runs on "
            "real market data (see 'ciclo --demo' above).")
    config = Config()
    agora = datetime.now(_tz.utc).isoformat()
    # Funding for open shorts: real Binance rate (when the
    # server's region can reach the futures API). A short can stay open
    # indefinitely — and funding is also charged forever.
    # If Binance does not respond, nothing is charged and the cycle records
    # "Funding not calculated" in the history, instead of inventing a rate.
    # The fetch is done once and shared between controle and the sleeves.
    from simulador.data import buscar_funding_rates_com_fonte as _buscar_funding
    funding_rates, funding_fontes = _buscar_funding(list(config.short_moedas))
    if funding_rates:
        print(f"Funding rates this cycle: {funding_rates} "
              f"(sources: {funding_fontes})")
    # Gate P0.3 fix (2026-12-17): record the fetched rate for EVERY
    # shortable coin every cycle (the old applied-rows-only rule
    # deadlocked once the last short closed), and keep the settled
    # ledger current (OKX settled proxy + official Binance archive
    # when a new month is published). A collection failure is
    # printed and never fails the cycle; the observation row for a
    # missing rate says so instead of skipping it.
    from simulador.funding_liquidado import (
        coletar_liquidado, ler_liquidado, registrar_observacoes)
    registrar_observacoes(_Path("state/funding_observacoes.csv"), agora,
                          funding_rates, funding_fontes)
    _ledger = _Path("state/funding_liquidado.csv")
    print(f"Settled funding: {coletar_liquidado(_ledger, datetime.now(_tz.utc))}")
    try:
        funding_liquidado = ler_liquidado(_ledger)
    except Exception as _e:  # noqa: BLE001 -- a torn ledger is not the sample
        print(f"ALERT: settled-funding ledger unreadable "
              f"({type(_e).__name__}: {_e}); no correction this cycle, "
              "every wallet still runs")
        funding_liquidado = []
    # Shadow breakers (2026-12-17 integration, sombra_ciclo.py): judge
    # the data, record what would have been refused, block NOTHING --
    # activating inside a pre-registered sample is a dated decision.
    # A shadow failure alerts and never kills the cycle it observes.
    try:
        from simulador.sombra_ciclo import registrar_qualidade_sombra
        print("Shadow data quality: " + str(registrar_qualidade_sombra(
            series, _Path("state/qualidade_sombra.csv"), agora)))
    except Exception as _e:  # noqa: BLE001 -- shadow must not end the sample
        print(f"ALERT: shadow data quality failed ({type(_e).__name__}: "
              f"{_e}); cycle continues, nothing was blocked")
    # Shadow top-of-book (2026-12-17, livro_sombra.py): faithful
    # execution's spread/depth were declared assumptions because no
    # book was collected. One keyless request, gaps as rows, nothing
    # fed back into scores, decisions, fees or wallets -- calibrating
    # from this tape is a dated decision for a new sample. Fail-open.
    try:
        from simulador.livro_sombra import registrar_livro_sombra
        print("Shadow book: " + str(registrar_livro_sombra(
            series, _Path("state/livro_sombra.csv"), agora)))
    except Exception as _e:  # noqa: BLE001 -- shadow must not end the sample
        print(f"ALERT: shadow book failed ({type(_e).__name__}: {_e}); "
              "cycle continues, nothing was decided from it")
    # One wallet, not the whole hour (2026-12-18 seams): the cohort
    # isolates a thesis and every shadow fails open, but a corrupt
    # live wallet raised straight through here -- every later sleeve,
    # the cohort and the self-assessment lost the cycle, and the
    # workflow's save step then skipped the hour whole, every hour
    # until a human fixed one file. Each wallet now loses only
    # itself, loudly; the failures are re-raised at the end, after
    # everything else persisted, so the run stays red and nothing is
    # hidden (the save step commits the valid wallets of a red cycle).
    _falhas: list[str] = []

    def _uma_carteira(nome, estado, historico, evolucao):
        try:
            _rodar_uma_tese(series, config, estado, historico, evolucao,
                            nome, funding_rates, agora, funding_fontes,
                            funding_liquidado)
        except Exception as _e:  # noqa: BLE001 -- named below, re-raised
            _falhas.append(f"{nome} ({type(_e).__name__}: {_e})")
            print(f"ALERT: [{nome}] wallet failed this cycle "
                  f"({type(_e).__name__}: {_e}); only this wallet loses "
                  "the cycle, every other wallet still runs")

    # Controle thesis: the usual files (state/estado.json etc.).
    _uma_carteira("controle", _Path(args.estado), _Path(args.historico),
                  _Path("state/evolucao.csv"))
    # Sleeves: parallel theses, each in its own files.
    for nome in SLEEVES:
        base = _Path("state/sleeves") / nome
        _uma_carteira(nome, base / "estado.json", base / "historico.csv",
                      base / "evolucao.csv")
    # Self-assessment: the agent writes a report to itself,
    # with the thesis's wins and mistakes so far. It goes to state/, which the
    # workflow commits back to the repository.
    # Shadow risk (daily-loss limit / kill switch): records what it
    # would have done per model, touches no wallet. Same rule as above.
    try:
        from simulador.sombra_ciclo import registrar_risco_sombra
        print("Shadow risk: " + str(registrar_risco_sombra(_Path("state"), agora)))
    except Exception as _e:  # noqa: BLE001
        print(f"ALERT: shadow risk failed ({type(_e).__name__}: {_e}); "
              "cycle continues, no wallet was touched")
    # Simulated robot cohort (2026-12-18, owner's dated order;
    # ROBOT_COHORT.md): a NEW, separate, dated sample -- 12 theses
    # plus the rulers through the intent-first robot path
    # (intencao_primeiro emission, per-thesis pre-trade limits,
    # faithful simulated execution on the book this cycle already
    # collected). Only now, after the live P1 sample has decided,
    # traded and persisted, behind its own fail-safe, with no network
    # call of its own: the live path above is not edited, the P1 flags
    # stay False, and a cycle with and without the cohort is proven
    # identical outside state/coorte_robo/ (test_coorte_equivalencia).
    # Fictitious money, simulated fills, shorts suspended.
    try:
        import os as _os
        if _os.environ.get("SIMULADOR_COORTE_ROBO") != "0" and not args.demo:
            from simulador.coorte_robo import rodar_coorte
            print("Simulated robot cohort: " + str(rodar_coorte(
                series, config, agora, funding_rates, funding_fontes,
                _Path("state"))))
            # New hypothesis, independent birth and tape. The dated
            # 12-thesis ROBOT_COHORT manifest is left untouched; this
            # one-candidate sidecar uses the same book, guards, simulated
            # execution and same-window rulers, but its own directory,
            # capital, version and pre-registration. It is diagnostic,
            # never part of P1 and never changes a live strategy.
            try:
                from simulador.coorte_robo import (
                    CRITERIOS_DUAL_MOMENTUM,
                    REGUAS_COORTE,
                    TESES_DUAL_MOMENTUM,
                )
                print("Dual-momentum experiment: " + str(rodar_coorte(
                    series, config, agora, funding_rates, funding_fontes,
                    _Path("state"),
                    coorte_nome="coorte_dual_momentum",
                    teses=TESES_DUAL_MOMENTUM,
                    reguas=REGUAS_COORTE,
                    criterios=CRITERIOS_DUAL_MOMENTUM,
                    pre_registro="DUAL_MOMENTUM_EXPERIMENT.md "
                                 "(2026-12-31, frozen before first cycle)",
                    universo_comparacoes=13,
                )))
            except Exception as _e:  # noqa: BLE001 -- sidecar is fail-open
                print("ALERT: dual-momentum experiment failed "
                      f"({type(_e).__name__}: {_e}); main cohort and live "
                      "P1 cycle already persisted, no state was rolled back")
    except Exception as _e:  # noqa: BLE001 -- cohort must not end the sample
        print(f"ALERT: simulated robot cohort failed ({type(_e).__name__}: "
              f"{_e}); live cycle already persisted, nothing was touched")
    auto = gerar_autoavaliacao(_Path(args.historico), _Path("state/evolucao.csv"))
    print(f"Self-assessment updated: {auto}")
    if _falhas:
        raise SystemExit(
            f"ALERT: {len(_falhas)} wallet(s) failed this cycle: "
            + "; ".join(_falhas)
            + ". Every other wallet, the shadow tapes, the cohort and "
              "the self-assessment persisted; this run stays red until "
              "the named wallet is fixed, and no state was invented "
              "for it.")


def _cmd_autoavaliacao(args) -> None:
    # The manual command, unlike the live cycle (which must degrade
    # to a named problem and never end), refuses a missing input
    # before writing: a mistyped --historico used to exit 0 in
    # silence while overwriting state/autoavaliacao.md with an
    # empty-history assessment (hidden clients, 2026-12-18).
    for caminho_csv, rotulo in ((args.historico, "history"),
                                (args.evolucao, "evolution")):
        if not Path(caminho_csv).exists():
            raise SystemExit(
                f"Refused: no {rotulo} file at {caminho_csv} (wrong "
                "path, or run outside the repository root?); the "
                f"existing {args.saida} was left untouched.")
    # Existing is not a record (hidden clients of 0.7.7): a folder,
    # an empty file and a wrong header all passed the check above
    # and overwrote the existing assessment at exit 0 with an
    # empty-history reading -- the very harm the missing-file
    # refusal exists for.  The manual command names the columns it
    # needs, as the manual financial report already does; inside
    # the live cycle the same files still degrade to a named
    # problem and never end it.
    from simulador.autoavaliacao import _ler_csv_nomeado
    for caminho_csv, rotulo, colunas in (
            (args.historico, "history", ("quando", "acao")),
            (args.evolucao, "evolution", ("quando", "valor_total_usd"))):
        linhas, problema = _ler_csv_nomeado(Path(caminho_csv), rotulo)
        faltam = [c for c in colunas
                  if not linhas or c not in linhas[0]]
        if problema or not linhas or faltam:
            detalhe = problema or (
                f"the {rotulo} at {caminho_csv} holds no record this "
                "report can read (no rows, or a header without "
                + ", ".join(faltam) + ")")
            raise SystemExit(
                f"Refused: {detalhe}; the existing {args.saida} was "
                "left untouched.")
    try:
        caminho = gerar_autoavaliacao(args.historico, args.evolucao,
                                      args.saida)
    except ValueError as e:   # e.g. --saida over the record it reads
        raise SystemExit(f"Refused: {e}") from None
    except OSError as e:      # e.g. --saida pointing at a directory
        raise SystemExit(
            f"Refused: could not write {args.saida} "
            f"({e.strerror or e}); --saida is the file to create, "
            "not a folder.") from None
    print(f"Self-assessment generated: {caminho}")


def _cmd_relatorio(args) -> None:
    # Before loading anything: this was the last report whose
    # --saida had no record fence.  Proven 2026-12-24 on a copy of
    # the live state: `relatorio --demo --days 60 --saida
    # state/sleeves/buy_and_hold/estado.json` and the same flag on
    # state/registro_carteiras.json replaced both records with HTML
    # at exit 0 -- the same defect class the health panel closed in
    # 0.7.17 and the self-assessment/financial reports in 0.7.18.
    # This report reads no state file, but a record of the sample is
    # a record no matter which report is asked to overwrite it.
    try:
        _recusar_saida_nos_registros(args.saida, Path("state"),
                                     "backtest report")
    except ValueError as e:   # named refusal, never a traceback
        raise SystemExit(f"Report refused: {e}") from None
    series, _ = _carregar_series(args.coins, args.days, args.demo, validar_moedas=True)
    scores = [pontuar(s) for s in series]
    resultado = rodar_backtest(series, Config())
    wf = rodar_walk_forward(series, Config()) if args.walk_forward else None
    try:
        caminho = gerar_relatorio(scores, resultado, wf,
                                  caminho=args.saida, demo=args.demo)
    except OSError as e:      # e.g. --saida pointing at a directory
        raise SystemExit(
            f"Report refused: could not write {args.saida} "
            f"({e.strerror or e}); --saida is the HTML file to create, "
            "not a folder. Nothing was changed.") from None
    print(f"Report generated: {caminho}")
    _mostrar_backtest(resultado)


def _legado(args) -> None:
    """v0.1 behavior: scores + backtest, no subcommand."""
    series, _ = _carregar_series(args.coins, args.days, args.demo, validar_moedas=True)
    _mostrar_scores(series, detalhe=getattr(args, "detalhe", False))
    _mostrar_backtest(rodar_backtest(series, Config()))
    print("\n⚠️ Simulation. Not a forecast or investment advice.")


def main() -> None:
    # Compatibility: with no subcommand, uses the legacy CLI — but
    # its --help lists every subcommand, and a word that is not one
    # is answered with the valid list instead of a bare argparse error.
    if len(sys.argv) < 2 or sys.argv[1] not in SUBCOMANDOS:
        parser = argparse.ArgumentParser(
            description="Trader simulator — paper trading, fictitious money",
            epilog=_epilogo_subcomandos(),
            formatter_class=argparse.RawTextHelpFormatter)
        parser.add_argument("--coins", default=MOEDAS_PADRAO)
        parser.add_argument("--days", type=_dias_positivos, default=90)
        parser.add_argument("--demo", action="store_true",
                            help="labelled synthetic data, no internet")
        parser.add_argument("--detalhe", action="store_true",
                            help="show each score's components")
        parser.add_argument("--version", action="version",
                            version=f"crypto-trading-robot-simulator {__version__}")
        if len(sys.argv) >= 2 and not sys.argv[1].startswith("-"):
            parser.error(
                f"unknown subcommand {sys.argv[1]!r}. Valid subcommands: "
                + ", ".join(SUBCOMANDOS)
                + ". Run with --help for what each one does, or with no "
                  "subcommand for scores + backtest.")
        _legado(parser.parse_args())
        return

    parser = argparse.ArgumentParser(description="Trader simulator — paper trading")
    parser.add_argument("--version", action="version",
                        version=f"crypto-trading-robot-simulator {__version__}")
    sub = parser.add_subparsers(dest="comando", required=True)
    comum = argparse.ArgumentParser(add_help=False)
    comum.add_argument("--version", action="version",
                       version=f"crypto-trading-robot-simulator {__version__}")

    p = sub.add_parser("score", help=SUBCOMANDOS["score"], parents=[comum])
    p.add_argument("--coins", default=MOEDAS_PADRAO)
    p.add_argument("--days", type=_dias_positivos, default=90)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--detalhe", action="store_true",
                   help="show each score's components")
    p.add_argument("--json", action="store_true",
                   help="machine-readable JSON only (demo label inside)")
    p.set_defaults(func=_cmd_score)

    p = sub.add_parser("backtest", help=SUBCOMANDOS["backtest"], parents=[comum])
    p.add_argument("--coins", default=MOEDAS_PADRAO)
    p.add_argument("--days", type=_dias_positivos, default=90)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--walk-forward", action="store_true", help="splits into train/test")
    p.add_argument("--execucao-atrasada", action="store_true",
                   help="score through yesterday's close and fill at today's close (daily proxy)")
    p.add_argument("--variante", default="controle",
                   help="thesis variant (agente.VARIANTES), default controle")
    p.add_argument("--snapshot", default="",
                   help="re-run on recorded closes (gate P0.1), no fetch")
    p.add_argument("--gravar-snapshot", default="",
                   help="record the fetched closes to this JSON path")
    p.add_argument("--ate", default="",
                   help="historical window: last closed UTC day "
                        "(YYYY-MM-DD) of a disjoint regime (gate P1.2)")
    p.set_defaults(func=_cmd_backtest)

    p = sub.add_parser("sinais-futuros", help=SUBCOMANDOS["sinais-futuros"], parents=[comum])
    p.add_argument("--coins", default=MOEDAS_PADRAO)
    p.add_argument("--days", type=_dias_positivos, default=365)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--snapshot", default="",
                   help="study a recorded daily-close snapshot (read-only)")
    p.add_argument("--horizontes", default="1,3,7,14",
                   help="comma-separated forward horizons in days")
    p.add_argument("--json", action="store_true",
                   help="machine-readable output")
    p.set_defaults(func=_cmd_sinais_futuros)

    p = sub.add_parser("dex", help=SUBCOMANDOS["dex"], parents=[comum])
    p.add_argument("--busca", default="")
    p.add_argument("--token", default="")
    p.add_argument("--limite", type=_dias_positivos, default=5)
    p.set_defaults(func=_cmd_dex)

    p = sub.add_parser("relatorio", help=SUBCOMANDOS["relatorio"], parents=[comum])
    p.add_argument("--coins", default=MOEDAS_PADRAO)
    p.add_argument("--days", type=_dias_positivos, default=90)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--walk-forward", action="store_true")
    p.add_argument("--saida", default="results/relatorio.html")
    p.set_defaults(func=_cmd_relatorio)

    p = sub.add_parser("ciclo", help=SUBCOMANDOS["ciclo"], parents=[comum])
    p.add_argument("--coins", default=MOEDAS_PADRAO)
    p.add_argument("--days", type=int, default=40)
    p.add_argument("--demo", action="store_true",
                   help="refused: a cycle writes live state, so it "
                        "never runs on synthetic data")
    p.add_argument("--estado", default="state/estado.json")
    p.add_argument("--historico", default="state/historico.csv")
    p.set_defaults(func=_cmd_ciclo)

    p = sub.add_parser("autoavaliacao", help=SUBCOMANDOS["autoavaliacao"], parents=[comum])
    p.add_argument("--historico", default="state/historico.csv")
    p.add_argument("--evolucao", default="state/evolucao.csv")
    p.add_argument("--saida", default="state/autoavaliacao.md")
    p.set_defaults(func=_cmd_autoavaliacao)

    p = sub.add_parser("relatorio-financeiro", help=SUBCOMANDOS["relatorio-financeiro"], parents=[comum])
    p.add_argument("--historico", default="state/historico.csv")
    p.add_argument("--evolucao", default="state/evolucao.csv")
    p.add_argument("--saida", default="results/relatorio_financeiro.html")
    p.set_defaults(func=_cmd_relatorio_financeiro)

    p = sub.add_parser("portao-p1", help=SUBCOMANDOS["portao-p1"], parents=[comum])
    p.add_argument("--state", default="state")
    p.add_argument("--json", action="store_true",
                   help="machine-readable JSON only (no verdict lines)")
    p.set_defaults(func=_cmd_portao_p1)

    p = sub.add_parser("portao-p2", help=SUBCOMANDOS["portao-p2"], parents=[comum])
    p.add_argument("--state", default="state")
    p.add_argument("--json", action="store_true",
                   help="machine-readable JSON only (no verdict lines)")
    p.set_defaults(func=_cmd_portao_p2)

    p = sub.add_parser("funding-evidencia", help=SUBCOMANDOS["funding-evidencia"], parents=[comum])
    p.add_argument("--state", default="state")
    p.add_argument("--json", action="store_true",
                   help="machine-readable JSON only (no verdict lines)")
    p.set_defaults(func=_cmd_funding_evidencia)

    p = sub.add_parser("funding-coletar", help=SUBCOMANDOS["funding-coletar"], parents=[comum])
    p.add_argument("--state", default="state")
    p.set_defaults(func=_cmd_funding_coletar)

    args = parser.parse_args()
    args.func(args)
    if not getattr(args, "json", False):
        print("\n⚠️ Simulation. Not a forecast or investment advice.")


if __name__ == "__main__":
    main()
