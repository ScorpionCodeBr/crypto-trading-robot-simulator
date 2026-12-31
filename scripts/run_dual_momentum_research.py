"""Read-only historical research for dual_momentum_risco-v1.

All five snapshots are pre-existing development samples. Outputs are
exploratory, not independent holdout evidence, P1 evidence or a promotion.
No state file, cohort wallet or live strategy is written.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from simulador.backtest import rodar_comparacao, rodar_walk_forward
from simulador.config import Config
from simulador.data import carregar_snapshot
from simulador.validacao import config_custos_estressados

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOTS = (
    "data/recorded/binance-20coins-121d-ate-2025-08-17.json",
    "data/recorded/binance-20coins-121d-ate-2025-12-16.json",
    "data/recorded/binance-20coins-121d-ate-2026-04-16.json",
    "data/recorded/binance-20coins-121d-ate-2026-08-15.json",
    "data/recorded/binance-20coins-121d-2026-12-15.json",
)
VARIANTE = "dual_momentum_risco"
FATORES_CUSTO = (1.0, 2.0, 5.0)


def _metricas(modelo: dict) -> dict:
    return {
        "valor_final_usd": round(float(modelo["valor_final"]), 2),
        "retorno_pct": float(modelo["retorno_pct"]),
        "drawdown_max_pct": float(modelo["drawdown_max_pct"]),
        "sharpe": modelo["sharpe"],
        "trades": int(modelo["num_trades"]),
        "trades_fechados": int(modelo["trades_fechados"]),
        "taxas_usd": float(modelo["taxas_total_usd"]),
        "execucao_atrasada": bool(modelo["execucao_atrasada"]),
    }


def _exigir_finito(valor, rotulo: str) -> float:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) \
            or not math.isfinite(valor):
        raise ValueError(f"{rotulo}: métrica não finita ou ausente: {valor!r}")
    return float(valor)


def avaliar_snapshot(caminho: str) -> dict:
    arquivo = ROOT / caminho
    bruto = arquivo.read_bytes()
    series = carregar_snapshot(arquivo)
    if len({len(s.precos) for s in series}) != 1:
        raise ValueError(f"{caminho}: séries com tamanhos diferentes")
    if len({s.fonte for s in series}) != 1:
        raise ValueError(f"{caminho}: fontes de preço diferentes")
    config = Config()
    cenarios = {}

    for fator in FATORES_CUSTO:
        cfg = config if fator == 1.0 else config_custos_estressados(config, fator)
        comparacao = rodar_comparacao(
            series, cfg, variante=VARIANTE, execucao_atrasada=True)
        tese = _metricas(comparacao["tese"])
        bh = _metricas(comparacao["buy_and_hold"])
        dca = _metricas(comparacao["dca"])
        cenarios[f"custos_{fator:g}x"] = {
            "tese": tese,
            "buy_and_hold": bh,
            "dca": dca,
            "diferenca_vs_bh_pp": round(
                tese["retorno_pct"] - bh["retorno_pct"], 2),
            "diferenca_vs_dca_pp": round(
                tese["retorno_pct"] - dca["retorno_pct"], 2),
        }

    wf = rodar_walk_forward(
        series, config, variante=VARIANTE, execucao_atrasada=True)
    base = cenarios["custos_1x"]
    diferenca_wf = _exigir_finito(
        wf["diferenca_retorno_pct"], f"{caminho} walk-forward difference")
    base_tese = base["tese"]
    # These are historical research screens, not an approval gate. The
    # P1 gate still judges its own corrected-engine sample and registered
    # independent windows; this candidate's development snapshots are
    # knowingly not untouched holdouts.
    criterios = {
        "retorno_positivo": base_tese["retorno_pct"] > 0,
        "supera_buy_and_hold": base["diferenca_vs_bh_pp"] > 0,
        "supera_dca": base["diferenca_vs_dca_pp"] > 0,
        "drawdown_abaixo_20_pct": base_tese["drawdown_max_pct"] < 20,
        "sharpe_acima_0_5": (
            base_tese["sharpe"] is not None
            and _exigir_finito(base_tese["sharpe"], "Sharpe") > 0.5),
        "walk_forward_teste_nao_mais_10pp_abaixo_treino": diferenca_wf >= -10.0,
    }
    return {
        "snapshot": caminho,
        "sha256": hashlib.sha256(bruto).hexdigest(),
        "fechamentos_diarios": len(series[0].precos),
        "ativos": len(series),
        "fonte": series[0].fonte,
        "mecanismo": (
            "daily signal using closes through t-1; fill proxy at close t; "
            "thesis and both rulers use identical delayed execution mode"),
        "custos": cenarios,
        "walk_forward": {
            "treino_retorno_pct": wf["treino"]["retorno_pct"],
            "teste_retorno_pct": wf["teste"]["retorno_pct"],
            "diferenca_retorno_pct": diferenca_wf,
            "treino_30d_pct": wf["retorno_treino_30d_pct"],
            "teste_30d_pct": wf["retorno_teste_30d_pct"],
            "aviso_overfitting": wf["aviso_overfitting"],
        },
        "criterios_exploratorios_1x": criterios,
        "passou_todos_criterios_exploratorios_1x": all(criterios.values()),
        "rotulo": (
            "EXPLORATORY DEVELOPMENT SAMPLE; not an untouched holdout, "
            "not P1 evidence, not a strategy promotion or real-money approval"),
        "limites": [
            "daily next-close execution proxy, not intraday OHLC or order-book fills",
            "marked final portfolio value does not subtract a separate hypothetical close fee",
            "historical windows were already inspected during project development",
            "survivorship and universe-selection bias may remain",
            "cost multipliers stress fees/slippage only, not liquidity or impact",
        ],
    }


def main() -> None:
    resultados = [avaliar_snapshot(p) for p in SNAPSHOTS]
    relatorio = {
        "experimento": VARIANTE,
        "versao": "dual_momentum_risco-v1",
        "data_pre_registro": "2026-12-31",
        "dinheiro_ficticio": True,
        "status": "exploratory",
        "janelas": resultados,
    }
    saida = ROOT / "results" / "dual_momentum_historico.json"
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(
        json.dumps(relatorio, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8")
    print(json.dumps(relatorio, indent=2, ensure_ascii=False, allow_nan=False))
    print(f"\nRelatório gravado em {saida.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
