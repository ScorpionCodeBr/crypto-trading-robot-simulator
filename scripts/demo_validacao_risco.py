"""Demo of the validation + shadow-risk diagnostics (fictitious only).

Default: synthetic series, offline, deterministic. With
``--snapshot data/recorded/<file>.json`` it runs the same diagnostics
on a recorded snapshot. Every number printed is an AUXILIARY past-data
diagnostic: not P1 evidence, no thesis is approved, swapped or retuned,
and live state is never read or written.

    PYTHONPATH=src python3 scripts/demo_validacao_risco.py
    PYTHONPATH=src python3 scripts/demo_validacao_risco.py --snapshot data/recorded/....json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from simulador.backtest import rodar_backtest  # noqa: E402
from simulador.custos_diagnostico import regua_por_modelo, tabela_markdown  # noqa: E402
from simulador.data import carregar_snapshot, gerar_dados_sinteticos  # noqa: E402
from simulador.monitoramento import (  # noqa: E402
    eventos_pos_trade, resumo_alertas, saude_do_ciclo,
)
from simulador.risco_sombra import (  # noqa: E402
    correlacao_e_volatilidade, exposicao_agregada, kelly_diagnostico,
    reproduzir_sombra,
)
from simulador.validacao import (  # noqa: E402
    ROTULO_AUXILIAR, decisoes_do_motor, detectar_lookahead,
    monte_carlo_trades, pbo_simplificado, retornos_fechados_das_decisoes,
    sensibilidade_custos, walk_forward_rolante,
)

VARIANTES = ("controle", "reversao", "score_baixo", "buy_and_hold", "dca")


def _dia_corte(series) -> int:
    """Day 80 on the usual 121-day snapshot, earlier on a short one.

    Measured 2026-12-18: a valid 40-day snapshot ran every diagnostic
    and then died with a traceback, because the lookahead cut was
    hard-coded at day 80 and the check rightly refuses a cut that
    leaves no future to poison. The cut now always leaves a future;
    a sample too short to have decided anything by then reads
    INCONCLUSIVE in the check itself, never clean.
    """
    return min(80, min(len(s.precos) for s in series) - 2)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", default="")
    args = ap.parse_args()
    if args.snapshot:
        try:
            series = carregar_snapshot(args.snapshot)
        except (OSError, ValueError) as erro:
            raise SystemExit(
                f"Refused: cannot read snapshot {args.snapshot}: "
                f"{erro}") from None
        origem = f"recorded snapshot {args.snapshot}"
    else:
        series = gerar_dados_sinteticos(
            ["bitcoin", "ethereum", "solana", "cardano", "chainlink"],
            dias=121, seed=42)
        origem = "SYNTHETIC series (demo only, seed 42)"
    print(f"# Validation + shadow risk demo — {origem}\n> {ROTULO_AUXILIAR}\n")

    try:
        resultados = {v: rodar_backtest(series, variante=v)
                      for v in VARIANTES}
    except ValueError as erro:
        # A snapshot the loader accepts can still be under the
        # engine's floor (31 closes to score plus one day to run):
        # measured 2026-12-18, every valid snapshot of 1-31 days
        # died here with a raw traceback.  The engine's own refusal,
        # by name, never a second floor invented in the demo.
        raise SystemExit(
            f"Refused: {erro}. No diagnostic was run and no number "
            "was invented; use a longer snapshot.") from None
    print("## Full cost ruler per model\n")
    print(tabela_markdown(regua_por_modelo(resultados)))

    print("\n## Rolling segments (frozen engine, controle)")
    rolante = walk_forward_rolante(series, "controle")
    print(json.dumps({k: rolante[k] for k in
                      ("segmentos", "segmentos_positivos",
                       "segmentos_negativos", "retorno_mediano_pct",
                       "amostra")}, indent=1, ensure_ascii=False))

    print("\n## Cost stress (controle): 1x / 2x / 5x / pessimistic shadow")
    print(json.dumps(sensibilidade_custos(series, "controle")["cenarios"],
                     indent=1))

    fechados = retornos_fechados_das_decisoes(resultados["controle"]["decisoes"])
    retornos = [f["retorno"] for f in fechados]
    print(f"\n## Monte Carlo of {len(retornos)} closed trades (controle)")
    print(json.dumps(monte_carlo_trades(retornos), indent=1, ensure_ascii=False))
    print("\n## Fractional Kelly diagnostic (never autopilot)")
    print(json.dumps(kelly_diagnostico(retornos), indent=1, ensure_ascii=False))

    corte = _dia_corte(series)
    print(f"\n## No-lookahead check (poison the future, cut at day {corte})")
    print(json.dumps(detectar_lookahead(
        lambda s: decisoes_do_motor(s, "controle"), series, dia_corte=corte),
        indent=1, ensure_ascii=False))

    por_variante = {}
    for v in VARIANTES[:3]:
        por_variante[v] = [s["retorno_pct"] for s in
                           walk_forward_rolante(series, v)["segmentos"]]
    print("\n## Simplified PBO across segments (refuses thin samples)")
    print(json.dumps(pbo_simplificado(por_variante), indent=1,
                     ensure_ascii=False))

    inicio = datetime(2026, 1, 1, tzinfo=timezone.utc)
    pontos = [(inicio + timedelta(days=i), v) for i, v in
              enumerate(resultados["controle"]["curva_patrimonio"])]
    print("\n## Shadow risk replay (controle curve; live untouched)")
    print(json.dumps(reproduzir_sombra(pontos), indent=1, ensure_ascii=False))
    pontos_bh = [(inicio + timedelta(days=i), v) for i, v in
                 enumerate(resultados["buy_and_hold"]["curva_patrimonio"])]
    print("\n## Shadow risk replay (buy-and-hold curve)")
    print(json.dumps(reproduzir_sombra(pontos_bh), indent=1,
                     ensure_ascii=False))

    corr = correlacao_e_volatilidade(series)
    print("\n## Correlation / volatility diagnostic")
    print(json.dumps({k: corr[k] for k in
                      ("janela_dias", "moedas", "correlacao_media",
                       "apostas_efetivas", "limites")}, indent=1,
                     ensure_ascii=False))
    carteiras = {v: {m: 400.0 for m in r["posicoes_finais"]}
                 for v, r in resultados.items()}
    exp = exposicao_agregada(carteiras)
    print("\n## Aggregate exposure (final positions at slice value, demo)")
    print(json.dumps({k: exp[k] for k in
                      ("bruto_total_usd", "moedas_efetivas",
                       "alertas_concentracao")}, indent=1, ensure_ascii=False))

    eventos = eventos_pos_trade(resultados["controle"]["decisoes"], "controle")
    print("\n## Monitoring: post-trade events + cycle health")
    print(json.dumps({k: resumo_alertas(eventos)[k]
                      for k in ("total", "por_severidade", "por_tipo")},
                     indent=1))
    # Hourly cycle that stopped 10h ago, with one 5h gap before that.
    agora = inicio + timedelta(days=1, hours=10)
    instantes = [inicio + timedelta(hours=h)
                 for h in (0, 1, 2, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
                           17, 18, 19, 20, 21, 22, 23, 24)]
    print(json.dumps(saude_do_ciclo(instantes, agora), indent=1,
                     ensure_ascii=False))
    print(f"\n> {ROTULO_AUXILIAR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
