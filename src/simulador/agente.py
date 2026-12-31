"""The simulator's 24/7 agent — paper trading, no real money.

The agent runs in cycles, from time to time (in the cloud, every 1 hour
via GitHub Actions, free). In each cycle it:

1. Fetches real prices (Binance, no key; CoinGecko as fallback).
2. Scores each coin (score 0-100).
3. Applies the frozen score threshold and observed 7-day momentum entry filter; momentum is past return, not a forecast.
4. Sells if the score plummets or the stop triggers. A stop also
   starts a 3-cycle cooldown for that coin: no re-entry right after
   the stop, in either direction (long or short).
5. Saves everything in `state/estado.json` and `state/historico.csv`, so
   you can follow what it did and why.

Binance fees (the same ones the real robot will pay — PLANO_FUTURO.md
section 4). The simulator uses exactly these fees, so its performance
predicts the robot's:
- Long (spot): taker 0.1% (standard Binance spot fee, no BNB discount).
- Short (USDT futures): taker 0.05% (standard Binance futures fee).
- Slippage: 0.05% conservative provision per trade.
- Gas: US$ 0 — on Binance there is no gas per trade (it only existed on the DEX).
In other words, each buy costs ~0.15% and each short ~0.10%. The 2% threshold is an observed 7-day-momentum filter, not an estimate of future return; the forward-outcome study measures whether it has predictive value after costs.

Funding (gate P0.3, portao.py): the short's funding rate is paid
every 8h and has never been measured (the futures endpoint is
unreachable from the cloud region), so historical short P&L is
provisional and NEW shorts are suspended in code
(`config.funding_verificado = False`) until a funding source is
verified applied every cycle for at least 7 consecutive days.

This is NOT financial advice and does NOT promise profit. It is a laboratory.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path

from .config import DEFAULT_CONFIG, Config
from .data import SeriePrecos
from .estado_atomico import carregar_com_recuperacao, escrever_json_atomico
from .portfolio import Carteira, numero_finito, preco_valido
from .portao import shorts_novos_permitidos
from .scoring import pontuar
from .texto_recusa import (
    TETO_MOTIVO_RECUSA,
    nome_inerte_no_teto,
    recusa_do_valor,
)

# Agent rules (visible and changeable here, not hidden). Buy/sell
# score thresholds live ONLY in VARIANTES below (frozen per thesis,
# gate P0.5) — there is no global SCORE_COMPRA/SCORE_VENDA; the old
# constants (75/50) contradicted controle-v2 (60/55) and were dead
# code that docs quoted as if they were the live rule.
# Parallel theses (sleeves): the same cycle runs several theses at the
# same time, each with its own virtual wallet (US$ 10,000), to
# compare in practice which is best — instead of betting on just one.
# History: on 06/12/2026 the sleeves were controle (score >= 75, short),
# take_profit (controle + 10% take-profit), reversao (mean reversion),
# entrada_antecipada (buy >= 65, sell < 45) and so_long (no shorts).
# On 09/12/2026 the owner ordered the three losing theses replaced:
# live, controle was -2.24%, take_profit -0.99% and entrada_antecipada
# -1.50% (3 days — not a verdict by itself), and the shorts were losing
# because the market turned up sharply (BTC ~US$ 44.8k -> ~US$ 50.8k).
# The new theses below were picked by a 120-day real-data backtest with
# the real agent engine (harness in the goal's hidden files; numbers in
# RELATORIO_TESE.md, "Troca de teses — 09/12/2026"). Honest caveat:
# NO candidate beat the old controle thesis in that backtest (+4.92%);
# the swap was ordered anyway, so the three adopted are the best of the
# candidates tested — trend-following longs and restricted shorts —
# while the dip-buy idea was tested and REFUTED (0% win rate) and was
# NOT adopted. The sleeve NAMES were kept so state/history continue;
# wallets and open positions were preserved — only future decisions change.
# FROZEN 2026-12-15 (gate portao-v1, see portao.py and PORTAO.md):
# theses are immutable and versioned ("versao" below; the three
# redefined on 09/12/2026 are -v2, the rest -v1). A swap never mutates
# a variant in place and never keeps the old name over new rules: it
# creates the next version with its own wallet, and only when
# portao.troca_de_tese_permitida passes (>= 30 closed trades, >= 14
# comparison days, candidate ahead by > 2 p.p. with the current thesis
# negative, candidate backtest positive in >= 2 periods, P0 passed).
# Until then these parameters do not change for performance reasons.
# Optional per-variant parameters (defaults preserve the current
# behavior when absent):
# - "score_maximo_short": highest score that still opens a short
#   (default: config.score_maximo_short, 50).
# - "momentum_minimo_short_pct": the 7-day momentum must be BELOW
#   this to open a short (default: -5.0).
# - "momentum_minimo_compra_pct": the 7-day momentum must be ABOVE
#   this to buy (default: None = no filter; the dip-buy thesis uses
#   it to only buy the dip when the fall is losing strength).
# - "max_por_moeda_pct": per-coin buy slice as a fraction of the
#   initial capital (default: config.max_por_moeda_pct, 4%). The
#   20% stablecoin reserve floor still caps total exposure at 80%
#   whatever the slice; a larger slice only concentrates the same
#   envelope in fewer qualifying coins.
# - "regime_momentum_mediano_minimo_pct": new buys only while the
#   median 7-day momentum across scored coins is at/above this
#   (default: None = no regime gate).
# - "regime_saida_momentum_mediano_pct": open longs are sold when
#   the median 7-day momentum falls below this (default: None =
#   no regime exit; an unmeasured median never forces a sale).
VARIANTES = {
    # Trend follower, long only: buys with score >= 60 (and 7d momentum
    # >= +2%, a historical-momentum entry filter), sells below 55, takes
    # the gain at +10%, never shorts. Best candidate in the backtest
    # (full -0.67%, train +0.60%, test -1.28%, 24 trades).
    "controle": {"versao": "controle-v2", "score_compra": 60.0, "score_venda": 55.0, "inverter": False,
                 "take_profit_pct": 0.10, "permitir_short": False},
    # Trend follower + restricted short: same long rules as controle
    # (buy >= 60, sell < 50, take-profit 10%), but it may also short —
    # ONLY in a strong fall (score <= 35 AND 7d momentum < -10%), so it
    # never sells short into a bottom the way the old thesis did.
    "take_profit": {"versao": "take_profit-v2", "score_compra": 60.0, "score_venda": 50.0, "inverter": False,
                    "take_profit_pct": 0.10, "permitir_short": True,
                    "score_maximo_short": 35.0, "momentum_minimo_short_pct": -10.0},
    "reversao": {"versao": "reversao-v1", "score_compra": 35.0, "score_venda": 65.0, "inverter": True,
                 "take_profit_pct": 0.0, "permitir_short": False},
    # Classic long rules (buy >= 75, sell < 50) + restricted short only
    # (score <= 35 AND 7d momentum < -10%), no take-profit. The only new
    # candidate with a positive walk-forward test (+0.37%) and the lowest
    # drawdown (8.50%) in the backtest.
    "entrada_antecipada": {"versao": "entrada_antecipada-v2", "score_compra": 75.0, "score_venda": 50.0, "inverter": False,
                           "take_profit_pct": 0.0, "permitir_short": True,
                           "score_maximo_short": 35.0, "momentum_minimo_short_pct": -10.0},
    "so_long": {"versao": "so_long-v1", "score_compra": 75.0, "score_venda": 50.0, "inverter": False,
                "take_profit_pct": 0.0, "permitir_short": False},
    # --- Parallel models added 2026-12-11 (local only, upload frozen
    # until the 2026-12-17 decision). Two kinds: RULERS (benchmarks the
    # theses must beat, running live instead of computed offline) and
    # extra strategy variants testing one distinct hypothesis each.
    # Ruler: buy every coin once at max_por_moeda_pct (20 x 4% = 80%,
    # same envelope as the theses), never sell, no stop. Pure exposure.
    "buy_and_hold": {"versao": "buy_and_hold-v1", "modo": "buy_and_hold"},
    # Ruler: dollar-cost averaging — buys a fixed slice of every coin
    # once a week regardless of score, never sells, no stop. The day-10
    # gate requires beating DCA; now DCA exists as a live ruler.
    "dca": {"versao": "dca-v1", "modo": "dca"},
    # The pre-swap controle thesis (06/12 rules: buy >= 75, sell < 50,
    # no take-profit, short score <= 50 and 7d momentum < -5%), kept
    # running as a frozen control so the 09/12 swap can be judged
    # against its counterfactual live, not only in backtest.
    "tese_antiga": {"versao": "tese_antiga-v1", "score_compra": 75.0, "score_venda": 50.0, "inverter": False,
                    "take_profit_pct": 0.0, "permitir_short": True},
    # Loose entry: buy >= 50 (the long side barely traded at 60/75 —
    # score max was 73.1 in the first 5 days). Tests whether entering
    # earlier and more often beats waiting for a strong score.
    "score_baixo": {"versao": "score_baixo-v1", "score_compra": 50.0, "score_venda": 45.0, "inverter": False,
                    "take_profit_pct": 0.10, "permitir_short": False},
    # Strong momentum only: same as controle but the 7d momentum must
    # be >= +5% to buy. Tests whether filtering for real strength
    # beats buying every score >= 60.
    "momentum_forte": {"versao": "momentum_forte-v1", "score_compra": 60.0, "score_venda": 55.0, "inverter": False,
                       "take_profit_pct": 0.10, "permitir_short": False,
                       "momentum_minimo_compra_pct": 5.0},
    # CANDIDATE ONLY — not in SLEEVES, never runs live, not adopted.
    # Pre-registered 2026-12-15 in PORTAO.md ("Candidate
    # controle_v3_candidato") BEFORE any backtest of it was run:
    # same entry as controle-v2 (buy >= 60, long only, same caps,
    # reserve, fees and momentum filter), wider exit hysteresis
    # (sell < 45 instead of < 55) and no take-profit, testing whether
    # churn (272 trades, US$ 164.11 fees in the rally diagnostic) and
    # the +10% cap caused the rally undercapture (+5.34% vs
    # buy-and-hold +19.59%). One candidate, no parameter grid; if it
    # fails the registered criteria it is discarded, not retuned.
    "controle_v3_candidato": {"versao": "controle_v3_candidato-v1",
                              "score_compra": 60.0, "score_venda": 45.0,
                              "inverter": False, "take_profit_pct": 0.0,
                              "permitir_short": False},
    # CANDIDATE ONLY — not in SLEEVES, never runs live, not adopted.
    # Pre-registered 2026-12-15 in PORTAO.md ("Candidate
    # controle_posicao_candidato") BEFORE any backtest of it was
    # run, after controle_v3_candidato was discarded: identical to
    # controle-v2 (buy >= 60, sell < 55, take-profit +10%, long
    # only, same reserve/fees/momentum filter) except the per-coin
    # slice is 8% of initial capital instead of 4%, testing
    # position sizing — with only a few coins qualifying at once,
    # 4% slices leave most of the 80% envelope in cash while the
    # buy-and-hold ruler is 80% invested, which is where the rally
    # gain is missed. One candidate, no parameter grid; if it
    # fails the registered criteria it is discarded, not retuned.
    "controle_posicao_candidato": {"versao": "controle_posicao_candidato-v1",
                                   "score_compra": 60.0, "score_venda": 55.0,
                                   "inverter": False, "take_profit_pct": 0.10,
                                   "permitir_short": False,
                                   "max_por_moeda_pct": 0.08},
    # CANDIDATE ONLY — not in SLEEVES, never runs live, not adopted.
    # Pre-registered 2026-12-15 in PORTAO.md ("Candidate
    # controle_regime_candidato") BEFORE any backtest of it was run,
    # after controle_posicao_candidato was discarded: identical to
    # that candidate (8% per-coin slice, buy >= 60, sell < 55,
    # take-profit +10%, long only, same reserve/fees/momentum
    # filter) except new buys additionally require a favourable
    # market regime — the median 7-day momentum across the scored
    # monitored coins must be >= 0%. It tests conditional exposure:
    # the 8% slice captured more of the rally but deepened the
    # worst falling block past the 20% drawdown line, so size is
    # kept only where the broad market is rising and new entries
    # pause where it is falling (sells, stops and take-profit run
    # normally). One candidate, no parameter grid; if it fails the
    # registered criteria it is discarded, not retuned.
    "controle_regime_candidato": {"versao": "controle_regime_candidato-v1",
                                  "score_compra": 60.0, "score_venda": 55.0,
                                  "inverter": False, "take_profit_pct": 0.10,
                                  "permitir_short": False,
                                  "max_por_moeda_pct": 0.08,
                                  "regime_momentum_mediano_minimo_pct": 0.0},
    # LIVE COMPARISON SLEEVE — qualified in backtest and added to
    # SLEEVES 2026-12-15 by the owner's delegated decision ("make
    # the best technical choice"); paper only, own fictional
    # wallet, the current thesis is NOT replaced. Success/failure
    # criteria for the live comparison are pre-registered in
    # PORTAO.md before its first live cycle.
    # Pre-registered 2026-12-15 in PORTAO.md ("Candidate
    # controle_saida_regime_candidato") BEFORE any backtest of it
    # was run, after controle_regime_candidato was discarded:
    # identical to that candidate (8% per-coin slice, buy >= 60,
    # sell < 55, take-profit +10%, long only, new buys only while
    # the median 7-day momentum is >= 0%) except the regime also
    # drives the EXIT — when the median 7-day momentum falls below
    # 0%, every open long is sold that cycle whatever its own
    # score. It tests the exit/risk side: pausing entries did not
    # contain the deep falling block's drawdown (26.37%) because
    # positions already open rode the fall; cutting exposure when
    # the regime turns is the missing half. One candidate, no
    # parameter grid; if it fails the registered criteria it is
    # discarded, not retuned.
    "controle_saida_regime_candidato": {
        "versao": "controle_saida_regime_candidato-v1",
        "score_compra": 60.0, "score_venda": 55.0,
        "inverter": False, "take_profit_pct": 0.10,
        "permitir_short": False,
        "max_por_moeda_pct": 0.08,
        "regime_momentum_mediano_minimo_pct": 0.0,
        "regime_saida_momentum_mediano_pct": 0.0},
}
SLEEVES = ["take_profit", "reversao", "entrada_antecipada", "so_long",
           "buy_and_hold", "dca", "tese_antiga", "score_baixo", "momentum_forte",
           "controle_saida_regime_candidato"]
# Tournament theses added 2026-12-17 (teses_torneio.py, THESES.md):
# nine structurally different long-only hypotheses, appended AFTER
# the eleven live models above, whose rules, order and wallets are
# untouched. Each new sleeve is born by code on its first cycle
# (own fictional US$ 10,000, birth row in its history); no state
# file is created or edited by hand.
from .teses_torneio import SLEEVES_TORNEIO, VARIANTES_TORNEIO  # noqa: E402

VARIANTES.update(VARIANTES_TORNEIO)
SLEEVES = SLEEVES + SLEEVES_TORNEIO
# Binance fees (same as the real robot) live ONLY in config.py
# (Config.taxa_spot_pct / taxa_futures_pct / slippage_pct / gas_usd,
# gate P0.5): agente used to duplicate them as module constants, so
# changing the config would have changed the cash deducted by
# portfolio.py but not the fees recorded here — recorded fees must
# equal deducted fees. The minimum observed-momentum filter is likewise
# config.ganho_minimo_pct.


def aplicar_funding(carteira: Carteira, precos: dict, rates: dict,
                    horas: float = 1.0,
                    fontes: dict | None = None) -> list[dict]:
    """Applies funding to the open shorts this cycle.

    Funding is Binance futures' periodic fee, charged every
    8h on the position value: funding = value × rate × (hours / 8).
    Positive rate: the short RECEIVES (long pays short) — the cash increases.
    Negative rate: the short PAYS — the cash decreases.
    A short can stay open indefinitely, and funding
    too: it is charged/received forever, every 8h, while
    the position exists. That is why it enters the cash every cycle, instead
    of only at closing. `horas` is the time since the previous cycle
    (1h, the agent's interval).
    Returns one decision per short (acao="funding") for the history.
    """
    decisoes: list[dict] = []
    if not numero_finito(horas) or horas < 0:
        # Measured 2026-12-18: NaN hours turned the cash NaN and
        # negative hours ran funding backwards. No clock, no charge.
        return decisoes
    for moeda, pos in carteira.posicoes.items():
        if not numero_finito(pos.get("qtd")) or pos["qtd"] >= 0:
            continue
        rate = rates.get(moeda)
        preco = precos.get(moeda)
        if not numero_finito(rate) or not preco_valido(preco):
            # A NaN/inf/boolean rate (True = 100% per 8h) or a NaN
            # price wrote NaN/invented money straight into the cash.
            # An unmeasured rate charges nothing this cycle, exactly
            # like a missing one -- it never invents a number.
            continue
        valor_posicao = abs(pos["qtd"]) * preco
        funding = round(valor_posicao * rate * (horas / 8.0), 4)
        carteira.caixa_usd += funding
        carteira.funding_acumulado_usd = round(
            carteira.funding_acumulado_usd + funding, 4)
        sentido = "received" if funding >= 0 else "paid"
        fonte = (fontes or {}).get(moeda, "binance")
        rotulo_fonte = ("source: binance" if fonte == "binance" else
                        f"source: {fonte} (proxy for the Binance rate, "
                        "gate P0.3 measurement; new shorts still suspended)")
        decisoes.append({
            "quando": "", "moeda": moeda, "acao": "funding",
            "preco": preco, "score": 0.0,
            "motivo": (f"short funding {sentido}: rate {rate:.4%} per 8h, "
                       f"US$ {funding:+.4f} over {horas}h; {rotulo_fonte}"),
            "taxas_usd": 0.0, "valor_usd": funding})
    return decisoes


def custo_total_trade(valor_usd: float, tipo: str = "long",
                      config: Config | None = None) -> float:
    """Total cost of a trade, with Binance fees: fee + slippage.

    Rates come from config (the single source, gate P0.5); the
    defaults are long (spot) 0.1% + 0.05% = 0.15%, short (futures)
    0.05% + 0.05% = 0.10%, no gas.
    """
    return (config or DEFAULT_CONFIG).custo_trade(valor_usd, tipo)


def ganho_esperado_pct(score: dict) -> float:
    """Legacy name: returns PAST 7-day momentum, not expected future gain.

    Kept unchanged for the running paper sample. It is an entry filter;
    predictive value must be measured separately, out of sample.
    """
    return score.get("momentum_7d_pct", 0.0) / 100.0


def problema_carteira(dados: dict,
                      teto: int = TETO_MOTIVO_RECUSA) -> str | None:
    """Why these parsed fields are not a wallet, or None (2026-12-18).

    The seam the per-area hunts missed: the panel refuses a boolean
    cash, but the live cycle read the same file with only a
    required-keys check -- ``true`` traded as a US$ 1 wallet and was
    rewritten as valid, erasing the corruption; a null cash beside
    open positions silently rebirthed US$ 10,000; a boolean quantity
    was one whole coin; text crashed unnamed. One question, asked at
    every boundary a wallet crosses (state load, crash journal), with
    the same finite-number rule the decision paths use. Deliberately
    not stricter: a zero-quantity ghost, strategy meta inside a
    position and a corrupt cooldown VALUE all pass -- the panel names
    the ghost, the tournament guards rest corrupt meta, and a corrupt
    cooldown fails closed per coin until the state is fixed.

    The wording joined the refusal ceiling 2026-12-18 (named queue,
    its own slice because one shared question moves every caller at
    once): the base built a million-character ``caixa_usd`` repr in
    memory before the cohort cut it to 200 -- and ran that million
    whole on the state and journal borders, which had no ceiling at
    all -- while a coin name carried an ESC raw into the reason.
    Now the reason is built inside ``teto`` from the start (the
    cohort passes the budget its own prefix leaves, so the cut still
    names the hostile value's real size), the coin is inert, and
    every reason that already fit and was already inert is
    byte-identical at each caller; what is accepted or refused does
    not move.
    """
    if not numero_finito(dados.get("caixa_usd")):
        return recusa_do_valor("caixa_usd is not a finite number (",
                               dados.get("caixa_usd"), teto)
    posicoes = dados.get("posicoes", {})
    if not isinstance(posicoes, dict):
        return "posicoes is not an object of coins"

    def da_moeda(antes: str, moeda, depois: str) -> str:
        return (antes + nome_inerte_no_teto(
            moeda, teto - len(antes) - len(depois)) + depois)

    for moeda, pos in posicoes.items():
        if not isinstance(pos, dict):
            return da_moeda("position of ", moeda, " is not a record")
        if not numero_finito(pos.get("qtd")):
            return da_moeda("quantity of ", moeda,
                            " is not a finite number")
        if not preco_valido(pos.get("preco_medio")):
            return da_moeda("average price of ", moeda,
                            " is not a positive finite number")
    if not numero_finito(dados.get("funding_acumulado_usd", 0.0)):
        return "funding_acumulado_usd is not a finite number"
    if not isinstance(dados.get("cooldowns", {}), dict):
        return "cooldowns is not an object of coins"
    return None


def _problema_estado(dados: dict) -> str | None:
    ciclos = dados.get("ciclos")
    if isinstance(ciclos, bool) or not isinstance(ciclos, int) or ciclos < 0:
        # True was cycle 1 and text crashed the counter unnamed; the
        # counter is DCA's clock, never a guess.
        return recusa_do_valor(
            "ciclos is not a non-negative integer (", ciclos)
    return problema_carteira(dados)


def carregar_estado(caminho: Path) -> dict:
    # Atomic-state recovery (2026-12-17): a truncated/corrupt state
    # falls back to the newest readable backup, loudly; unreadable
    # everywhere raises instead of inventing an empty wallet. Only a
    # genuinely absent state means a new wallet. Durability only --
    # no decision, size or score changes.
    dados, origem = carregar_com_recuperacao(
        caminho, chaves_obrigatorias=("caixa_usd", "ciclos"),
        validador=_problema_estado)
    if origem == "ausente":
        return {"caixa_usd": None, "posicoes": {}, "ciclos": 0, "trades": 0}
    if origem != "principal":
        print(f"ALERT: {caminho} was unreadable; state recovered from "
              f"backup {origem}. The lost cycle, if any, is visible in "
              "the history gap -- never silently rewritten.")
    return dados


def salvar_estado(caminho: Path, carteira: Carteira, ciclos: int,
                   trades_total: int | None = None,
                   ultimo_ciclo_em: str | None = None) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    # Persist only cooldowns still active at this cycle; expired ones
    # are history, not state.
    # A corrupt start survives verbatim (2026-12-18 seams): the
    # strategy fails that coin closed, but this arithmetic crashed
    # the save mid-journal -- history appended, every retry dead --
    # and dropping the entry instead would re-enter blind next cycle.
    cooldowns_ativos = {
        moeda: inicio for moeda, inicio in carteira.cooldowns.items()
        if isinstance(inicio, bool) or not isinstance(inicio, int)
        or 0 <= ciclos - inicio < carteira.config.cooldown_pos_stop_ciclos
    }
    estado = {
        "caixa_usd": round(carteira.caixa_usd, 2),
        "posicoes": carteira.posicoes,
        "ciclos": ciclos,
        "trades": trades_total if trades_total is not None else len(carteira.trades),
        "funding_acumulado_usd": round(carteira.funding_acumulado_usd, 4),
        "cooldowns": cooldowns_ativos,
        "atualizado_em": datetime.now(timezone.utc).isoformat(),
    }
    if ultimo_ciclo_em is not None:
        # Idempotency marker (ciclo_idempotente.py): when this wallet
        # last ran a cycle, so the same hourly cycle arriving twice
        # is refused instead of charging funding again.
        estado["ultimo_ciclo_em"] = ultimo_ciclo_em
    escrever_json_atomico(caminho, estado)  # temp+fsync+replace, backups


def registrar_evolucao(caminho: Path, quando: str, carteira: Carteira,
                       precos: dict, capital_inicial: float,
                       taxas_acumuladas: float,
                       trades_total: int | None = None) -> dict:
    """Economic snapshot of each cycle: cash, total value, return and fees.

    This file (`state/evolucao.csv`) is what lets you analyze gains and
    losses over time and issue financial reports later.
    """
    valor_total = carteira.valor_total(precos)
    retorno_pct = round((valor_total - capital_inicial) / capital_inicial * 100, 2)
    linha = {
        "quando": quando,
        "caixa_usd": round(carteira.caixa_usd, 2),
        "valor_total_usd": valor_total,
        "retorno_pct": retorno_pct,
        "posicoes": ";".join(sorted(carteira.posicoes)),
        "trades_total": trades_total if trades_total is not None else len(carteira.trades),
        "taxas_acumuladas_usd": round(taxas_acumuladas, 2),
        "funding_acumulado_usd": round(carteira.funding_acumulado_usd, 4),
    }
    # Schema migration: the old evolucao.csv lacks the
    # funding_acumulado_usd column. If it is missing from the header, rewrite
    # the file with the new column (0.0 on old rows) before
    # appending the current row — without erasing the history.
    if caminho.exists():
        # Only the header decides the migration; reading the whole
        # growing file to look at its first line was pure waste
        # (2026-12-18, SPEED.md). Same condition, same migration.
        with caminho.open(encoding="utf-8") as _cab:
            cabecalho = _cab.readline()
        if cabecalho and "funding_acumulado_usd" not in cabecalho:
            import csv as _csv
            with caminho.open(encoding="utf-8", newline="") as _f:
                leitor = _csv.DictReader(_f)
                registros = list(leitor)
                campos_antigos = leitor.fieldnames or []
            campos_novos = campos_antigos + ["funding_acumulado_usd"]
            with caminho.open("w", encoding="utf-8", newline="") as _f:
                escritor = _csv.DictWriter(_f, fieldnames=campos_novos)
                escritor.writeheader()
                for _r in registros:
                    _r["funding_acumulado_usd"] = 0.0
                    escritor.writerow(_r)
    registrar_historico(caminho, linha)
    return linha


def registrar_historico(caminho: Path, linha: dict) -> None:
    """Appends one row, migrating the schema when columns change.

    The header is the union of the existing columns (in their order)
    and any new keys in `linha` (appended at the end); old rows get
    blank cells for new columns, and a row missing an old column
    writes a blank there. Without this, adding a column (e.g.
    `fonte_preco`, gate P0.2) would append wider rows under a
    narrower header and every later DictReader would misalign.
    History is never erased by a migration.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    campos = list(linha.keys())
    registros: list[dict] = []
    migrar = False
    if caminho.exists() and caminho.stat().st_size > 0:
        with caminho.open(encoding="utf-8", newline="") as f:
            leitor = csv.DictReader(f)
            campos_antigos = [c for c in (leitor.fieldnames or []) if c]
            if campos_antigos:
                campos = campos_antigos + [c for c in campos
                                           if c not in campos_antigos]
                if campos != campos_antigos:
                    migrar = True
                    registros = [{c: (r.get(c) or "") for c in campos}
                                 for r in leitor]
    if migrar:
        with caminho.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
            w.writeheader()
            w.writerows(registros)
            w.writerow(linha)
        return
    novo = not caminho.exists() or caminho.stat().st_size == 0
    with caminho.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        if novo:
            w.writeheader()
        w.writerow(linha)


def _carimbar_fonte(decisoes: list[dict],
                    series: list[SeriePrecos]) -> list[dict]:
    """Stamps each decision with its coin's price source (gate P0.2).

    Recorded per coin per cycle as `fonte_preco` in historico.csv;
    a decision about a coin with no series this cycle (e.g. a stop
    on a coin whose price did not arrive) is stamped "sem_serie"
    rather than guessing a source.
    """
    fontes = {s.moeda: s.fonte for s in series}
    for d in decisoes:
        d["fonte_preco"] = fontes.get(d.get("moeda", ""), "sem_serie")
    return decisoes


# Rulers (buy_and_hold / dca): benchmarks, not strategies. They ignore
# the score, never sell and have no stop — that is the point: they show
# what doing nothing clever would have earned, in the same 80/20
# envelope (20% USDC reserve) the theses trade in.
DCA_CICLOS_ENTRE_COMPRAS = 168  # weekly (1 cycle = 1 hour)
DCA_PCT_POR_MOEDA = 0.004       # 0.4% of capital per coin per week
                                # (20 coins x 0.4% = 8%/week; ~10 weeks
                                # to invest the 80%)


def _comprar_regua(carteira: Carteira, moeda: str, preco: float,
                   valor: float, agora: str, motivo: str) -> dict:
    """Buys `valor` USD of a coin for a ruler, averaging into any
    existing position (DCA). Same Binance fee model as the theses."""
    custo = custo_total_trade(valor, config=carteira.config)
    qtd_nova = (valor - custo) / preco
    if round(qtd_nova, 6) <= 0:
        # US$ 400 of a US$ 1.47bn coin rounded to 0.0 coins and the
        # cash was gone (2026-12-18). The 6-decimal quantity is the
        # running sample's accounting and does not change here; a
        # slice below its precision simply does not trade.
        return {"quando": agora, "moeda": moeda, "acao": "parado",
                "preco": preco, "score": 0.0,
                "motivo": "slice below the 6-decimal quantity "
                          "precision at this price; no cash spent "
                          "for 0.0 coins",
                "taxas_usd": 0.0, "valor_usd": 0.0}
    carteira.caixa_usd -= valor
    pos = carteira.posicoes.get(moeda)
    if pos and pos["qtd"] > 0:
        qtd_total = pos["qtd"] + qtd_nova
        preco_medio = (pos["qtd"] * pos["preco_medio"] + (valor - custo)) / qtd_total
        carteira.posicoes[moeda] = {"qtd": round(qtd_total, 6),
                                    "preco_medio": round(preco_medio, 6)}
    else:
        carteira.posicoes[moeda] = {"qtd": round(qtd_nova, 6), "preco_medio": preco}
    return {"quando": agora, "moeda": moeda, "acao": "compra",
            "preco": preco, "score": 0.0, "motivo": motivo,
            "taxas_usd": custo, "valor_usd": round(valor, 2)}


def _precos_execucao_validos(series: list[SeriePrecos]) -> dict:
    """Execution prices that can be a market, coin -> price.

    Measured 2026-12-18: the collectors refuse corrupt prices and
    the wallet's own methods refuse them, but this module's inline
    buys/sells and the rulers asked nothing -- a NaN live price
    bought a NaN position (and sold an open long for NaN, deleting
    it), a negative price bought a NEGATIVE quantity, a short in
    everything but name while shorts are suspended, 0.0 sold a
    position for US$ 0 or crashed the cycle, and infinity bought
    0.0 coins. A corrupt price is now simply absent: the coin is
    skipped loudly, any position kept, stops never fire on it.
    """
    return {s.moeda: s.preco_execucao for s in series
            if preco_valido(s.preco_execucao)}


def _series_sem_duplicadas(series: list[SeriePrecos]):
    """(series to trade, duplicated coins). Two series for one coin
    are ambiguous, not twice the evidence: measured 2026-12-18 the
    first series' score traded at the SECOND series' price and the
    coin bought and sold inside one cycle. The coin rests instead."""
    contagem: dict[str, int] = {}
    for s in series:
        contagem[s.moeda] = contagem.get(s.moeda, 0) + 1
    duplicadas = [m for m, n in contagem.items() if n > 1]
    return ([s for s in series if contagem[s.moeda] == 1], duplicadas)


def _ciclo_regua(series: list[SeriePrecos], carteira: Carteira, config: Config,
                 agora: str, ciclo: int, modo: str) -> list[dict]:
    precos = _precos_execucao_validos(series)
    caixa_minimo = config.capital_inicial * config.reserva_minima_stablecoin_pct
    decisoes: list[dict] = []
    # DCA buys on the sleeve's cycles 1, 169, 337... (weekly).
    dia_de_compra_dca = (ciclo - 1) % DCA_CICLOS_ENTRE_COMPRAS == 0
    for serie in series:
        moeda = serie.moeda
        preco = precos.get(moeda)
        if preco is None:
            if serie.preco_execucao is not None:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": 0.0, "score": 0.0,
                                 "motivo": "invalid execution price "
                                           f"({serie.preco_execucao!r:.40}); skipped "
                                           "this cycle, any position kept "
                                           "(fail closed)",
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
            continue
        if modo == "buy_and_hold":
            if moeda in carteira.posicoes:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": 0.0,
                                 "motivo": "buy-and-hold: holding, never sells",
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            valor = config.capital_inicial * config.max_por_moeda_pct
            if carteira.caixa_usd - valor < caixa_minimo:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": 0.0,
                                 "motivo": "buy-and-hold: reserve floor reached, no cash to buy",
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            decisoes.append(_comprar_regua(
                carteira, moeda, preco, valor, agora,
                "buy-and-hold: initial equal-weight buy, never sells"))
        else:  # dca
            if not dia_de_compra_dca:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": 0.0,
                                 "motivo": "DCA: waiting for the weekly buy",
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            valor = config.capital_inicial * DCA_PCT_POR_MOEDA
            if carteira.caixa_usd - valor < caixa_minimo:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": 0.0,
                                 "motivo": "DCA: reserve floor reached, weekly buy paused",
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            decisoes.append(_comprar_regua(
                carteira, moeda, preco, valor, agora,
                "DCA: weekly fixed buy, ignores the score"))
    return decisoes


def rodar_ciclo(series: list[SeriePrecos], carteira: Carteira, config: Config,
                agora: str | None = None,
                funding_rates: dict | None = None,
                funding_fontes: dict | None = None,
                variante: str = "controle",
                ciclo: int = 0,
                governador: dict | None = None) -> list[dict]:
    """One agent cycle: decides buys/sells and returns the decisions.

    `funding_rates`: {coin: rate per 8h} from Binance (or None to
    skip funding this cycle). Funding is applied to open shorts
    before the buy/sell decisions.

    `variante` picks the thesis in VARIANTES; "controle" is the current thesis.
    Each variant has its own virtual wallet (the caller loads
    and saves the right state); the code is the same, only the rules change.

    `ciclo` is the cycle number (from the persisted state): it drives
    the post-stop cooldown, so a stop in this cycle blocks re-entry
    in the same coin for `config.cooldown_pos_stop_ciclos` cycles.

    `governador` is the risk governor's verdict for this wallet
    (governador.avaliar_governador, gate P0.5): when it pauses buys,
    no new long opens this cycle — sells, stops and take-profit run
    normally. The ruler sleeves return above, before any governor
    check: benchmarks are never paused.
    """
    params = VARIANTES.get(variante, VARIANTES["controle"])
    agora = agora or datetime.now(timezone.utc).isoformat()
    series, _duplicadas = _series_sem_duplicadas(series)
    _decisoes_duplicadas = [
        {"quando": agora, "moeda": m, "acao": "parado", "preco": 0.0,
         "score": 0.0,
         "motivo": "duplicate series for this coin in one cycle; "
                   "ambiguous data rests, any position kept (fail closed)",
         "taxas_usd": 0.0, "valor_usd": 0.0} for m in _duplicadas]
    # Rulers (buy_and_hold / dca) ignore the score and never sell:
    # they are the benchmarks, not strategies.
    if params.get("modo") in ("buy_and_hold", "dca"):
        return _carimbar_fonte(
            _decisoes_duplicadas + _ciclo_regua(
                series, carteira, config, agora, ciclo, params["modo"]),
            series)
    # Tournament theses (2026-12-17): same accounting, fees, reserve,
    # governor and closed-candle discipline, different hypothesis.
    if params.get("motor") == "torneio":
        from .teses_torneio import rodar_ciclo_torneio
        return _carimbar_fonte(
            _decisoes_duplicadas + rodar_ciclo_torneio(
                series, carteira, config, agora, variante,
                ciclo=ciclo, governador=governador),
            series)
    sc_compra = params["score_compra"]
    sc_venda = params["score_venda"]
    inverter = params["inverter"]
    take_profit_pct = params["take_profit_pct"]
    permitir_short = params["permitir_short"]
    sc_max_short = params.get("score_maximo_short", config.score_maximo_short)
    mom_min_short = params.get("momentum_minimo_short_pct", -5.0)
    mom_min_compra = params.get("momentum_minimo_compra_pct")
    max_por_moeda_pct = params.get("max_por_moeda_pct",
                                   config.max_por_moeda_pct)
    regime_min = params.get("regime_momentum_mediano_minimo_pct")
    regime_saida = params.get("regime_saida_momentum_mediano_pct")
    # Market-regime gate (candidate controle_regime_candidato): the
    # median 7-day momentum across every scored monitored coin this
    # cycle. Computed once, before any decision, from the same
    # scores the buy rules use; None when nothing could be scored
    # (the gate then fails closed — no new buys).
    regime_mediano = None
    _scores_regime: dict[str, dict] = {}
    if regime_min is not None or regime_saida is not None:
        # Scored once and reused by the decision loop below (the
        # regime theses used to score every coin twice per cycle;
        # same function, same series, same numbers).
        _scores_regime = {s.moeda: pontuar(s) for s in series}
        momentums = sorted(
            sc["momentum_7d_pct"] for sc in _scores_regime.values()
            if sc["score"] != 0.0 and "momentum_7d_pct" in sc)
        if momentums:
            meio = len(momentums) // 2
            regime_mediano = (momentums[meio] if len(momentums) % 2
                              else (momentums[meio - 1] + momentums[meio]) / 2)
    precos = _precos_execucao_validos(series)
    decisoes: list[dict] = list(_decisoes_duplicadas)
    # Stops first: a stop close is a real trade — record it in the
    # decisions so historico.csv, the trade count and the accumulated
    # fees all see it (before this fix it only moved the cash).
    for _stop in carteira.verificar_stop(precos, ciclo=ciclo):
        decisoes.append({"quando": agora, "moeda": _stop["moeda"], "acao": "venda",
                         "preco": _stop["preco"], "score": 0.0,
                         "motivo": _stop["motivo"],
                         "taxas_usd": _stop["taxa_usd"],
                         "valor_usd": _stop["valor_usd"]})
    if funding_rates:
        for _d in aplicar_funding(carteira, precos, funding_rates,
                                  fontes=funding_fontes):
            _d["quando"] = agora
            decisoes.append(_d)

    for serie in series:
        score = _scores_regime.get(serie.moeda) or pontuar(serie)
        moeda = serie.moeda
        preco = precos.get(moeda)
        if preco is None or score["score"] == 0.0:
            if preco is None and serie.preco_execucao is not None:
                motivo_parado = (
                    "invalid execution price "
                    f"({serie.preco_execucao!r:.40}); skipped this "
                    "cycle, any position kept (fail closed)")
            elif str(score.get("motivo", "")).startswith("corrupt"):
                motivo_parado = score["motivo"]
            else:
                motivo_parado = "too little data to score (<31 days)"
            decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                             "preco": preco or 0.0, "score": score["score"],
                             "motivo": motivo_parado,
                             "taxas_usd": 0.0, "valor_usd": 0.0})
            continue
        _pos_aberta = carteira.posicoes.get(moeda)
        if _pos_aberta is not None and (
                not numero_finito(_pos_aberta.get("qtd"))
                or not preco_valido(_pos_aberta.get("preco_medio"))):
            # State is read from JSON: a zero average price crashed
            # the take-profit division and a NaN quantity sold for
            # NaN (2026-12-18). The position is kept, never traded
            # or deleted on numbers that cannot be a position.
            decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                             "preco": preco, "score": score["score"],
                             "motivo": "corrupt open position in the "
                                       "state (quantity/average price); "
                                       "kept, not traded (fail closed)",
                             "taxas_usd": 0.0, "valor_usd": 0.0})
            continue
        valor_trade = config.capital_inicial * max_por_moeda_pct
        custo = custo_total_trade(valor_trade, config=config)
        ganho_esp = ganho_esperado_pct(score)

        if take_profit_pct > 0 and moeda in carteira.posicoes:
            # Take-profit: locks in the gain instead of waiting for the score
            # to turn or the stop to trigger (long +10%, short -10% on price).
            pos_tp = carteira.posicoes[moeda]
            if pos_tp["qtd"] > 0 and (preco - pos_tp["preco_medio"]) / pos_tp["preco_medio"] >= take_profit_pct:
                # Fee on the position's actual value (gate P0.5) —
                # it used to record the fixed-slice fee (US$ 0.60)
                # whatever the position was worth.
                taxa_saida = custo_total_trade(pos_tp["qtd"] * preco, config=config)
                valor = round(pos_tp["qtd"] * preco - taxa_saida, 2)
                carteira.caixa_usd += max(valor, 0.0)
                del carteira.posicoes[moeda]
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "venda",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"take-profit: gain of {take_profit_pct:.0%} on the long",
                                 "taxas_usd": taxa_saida, "valor_usd": valor})
                continue
            if pos_tp["qtd"] < 0 and (pos_tp["preco_medio"] - preco) / pos_tp["preco_medio"] >= take_profit_pct:
                custo_fechamento = custo_total_trade(abs(pos_tp["qtd"]) * preco, "short", config)
                lucro = carteira.fechar_short(moeda, preco)
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "venda",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"take-profit: gain of {take_profit_pct:.0%} on the short, profit/loss net of fees US$ {lucro}",
                                 "taxas_usd": custo_fechamento, "valor_usd": round(abs(lucro), 2)})
                continue

        if moeda in carteira.posicoes and carteira.posicoes[moeda]["qtd"] < 0:
            # Open short position: closes (buys back) if the score rises again.
            if score["score"] >= sc_venda:
                custo_fechamento = custo_total_trade(
                    abs(carteira.posicoes[moeda]["qtd"]) * preco, "short", config)
                lucro = carteira.fechar_short(moeda, preco)
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "venda",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"short closed: score rose to {score['score']}, profit/loss net of fees US$ {lucro}",
                                 "taxas_usd": custo_fechamento, "valor_usd": round(abs(lucro), 2)})
            else:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": score["score"],
                                 "motivo": "short open, waiting for a drop",
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
            continue

        vende_long = score["score"] < sc_venda if not inverter else score["score"] >= sc_venda
        # Regime exit (candidate controle_saida_regime_candidato):
        # when the broad market's median 7-day momentum falls below
        # the variant's floor, open longs are sold whatever their
        # own score — exposure is cut when the regime turns, not
        # only new entries paused. An unmeasured median (no scored
        # coin) never forces a sale: no evidence, no exit.
        saida_regime = (regime_saida is not None
                        and regime_mediano is not None
                        and regime_mediano < regime_saida
                        and moeda in carteira.posicoes
                        and carteira.posicoes[moeda]["qtd"] > 0)
        if moeda in carteira.posicoes and (vende_long or saida_regime):
            pos = carteira.posicoes[moeda]
            taxa_saida = custo_total_trade(pos["qtd"] * preco, config=config)
            valor = round(pos["qtd"] * preco - taxa_saida, 2)
            carteira.caixa_usd += max(valor, 0.0)
            del carteira.posicoes[moeda]
            motivo_venda = (f"regime exit: median 7-day momentum "
                            f"{regime_mediano:.1f}% below {regime_saida:.1f}% "
                            f"— broad market falling, exposure cut"
                            if saida_regime and not vende_long else
                            f"score fell to {score['score']} (< {sc_venda})" if not inverter
                            else f"score rose to {score['score']} (>= {sc_venda}, reversal)")
            decisoes.append({"quando": agora, "moeda": moeda, "acao": "venda",
                             "preco": preco, "score": score["score"],
                             "motivo": motivo_venda,
                             "taxas_usd": taxa_saida, "valor_usd": valor})
            continue

        # Cooldown after a stop: no new position in this coin (long or
        # short) while it lasts — the stop fired for a reason, and the
        # score barely changes within one hour (daily prices), so an
        # immediate re-entry would just chase the same move at a worse
        # price. Recorded as "parado" so the history shows why it waited.
        if carteira.em_cooldown(moeda, ciclo):
            restantes = carteira.cooldown_restante(moeda, ciclo)
            decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                             "preco": preco, "score": score["score"],
                             "motivo": (f"cooldown after stop: {restantes} cycle(s) left "
                                        f"before trading {moeda} again"),
                             "taxas_usd": 0.0, "valor_usd": 0.0})
            continue

        if (permitir_short and moeda not in carteira.posicoes and moeda in config.short_moedas
                and score["score"] <= sc_max_short
                and score.get("momentum_7d_pct", 0) < mom_min_short):
            # Gate P0.3 (portao.py): funding resolved or no new shorts.
            # While the funding source is not verified, the signal is
            # recorded but no short opens — its P&L would miss the
            # funding term entirely. Open shorts still close normally.
            if not shorts_novos_permitidos(config.funding_verificado,
                                           funding_rates, moeda):
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": score["score"],
                                 "motivo": ("short suspended by the gate (P0.3): "
                                            "funding is not verified, so no new "
                                            "short opens and historical short "
                                            "P&L stays provisional"),
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            # Short: bet on a drop, no leverage, 8% of capital.
            valor_short = config.capital_inicial * config.short_pct
            custo_short = custo_total_trade(valor_short, "short", config)
            if carteira.abrir_short(moeda, preco, score["score"]):
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "short",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"short opened: score {score['score']} <= {sc_max_short}, betting on a drop with no leverage",
                                 "taxas_usd": custo_short, "valor_usd": round(valor_short, 2)})
                continue

        compra = score["score"] >= sc_compra if not inverter else score["score"] <= sc_compra
        if moeda not in carteira.posicoes and compra:
            # Risk governor (gate P0.5): after a >10% fall from the 24h
            # peak, new buys pause for the cycle. The signal is recorded
            # so the history shows what was NOT bought, and why.
            if governador and governador.get("pausar_compras"):
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": score["score"],
                                 "motivo": (f"buy paused by the risk governor: total "
                                            f"value {governador.get('drawdown_24h_pct')}% "
                                            f"from its 24h peak (limit "
                                            f"-{config.governador_drawdown_dia_pct:.0%})"),
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            # Market-regime gate (candidate controle_regime_candidato):
            # new buys only while the broad market is rising (median
            # 7-day momentum across the scored monitored coins at or
            # above the variant's floor). Sells, stops and take-profit
            # above already ran normally; only entries pause, and the
            # signal is recorded so the history shows what was NOT
            # bought, and why. No scored coin => gate closed.
            if regime_min is not None and (regime_mediano is None
                                           or regime_mediano < regime_min):
                mediano_txt = ("unmeasured (no scored coin)"
                               if regime_mediano is None
                               else f"{regime_mediano:.1f}%")
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": score["score"],
                                 "motivo": (f"buy paused by the market-regime gate: "
                                            f"median 7-day momentum {mediano_txt} "
                                            f"below the minimum {regime_min:.1f}% — "
                                            f"the broad market is falling"),
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            # Optional momentum floor for the buy (dip-buy thesis): only
            # buy the dip when the fall is losing strength — momentum
            # above the floor — instead of catching a falling knife.
            if mom_min_compra is not None and score.get("momentum_7d_pct", 0) < mom_min_compra:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": score["score"],
                                 "motivo": (f"buy paused: 7-day momentum "
                                            f"{score.get('momentum_7d_pct', 0):.1f}% below the "
                                            f"minimum {mom_min_compra:.1f}% — the dip is not "
                                            f"losing strength yet"),
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            # Stablecoin reserve: never let the cash (USDC) fall below
            # the minimum reserve of the wallet's total value.
            valor_total_atual = carteira.valor_total(precos)
            caixa_minimo = valor_total_atual * config.reserva_minima_stablecoin_pct
            if carteira.caixa_usd - valor_trade < caixa_minimo:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"buy paused to preserve the stablecoin reserve ({config.stablecoin.upper()}): cash would fall below {config.reserva_minima_stablecoin_pct:.0%} of the total",
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            if not inverter and ganho_esp < config.ganho_minimo_pct:
                # No trade happens, so no fee is recorded (gate
                # P0.5): this row used to carry the would-be fee,
                # inflating taxas_acumuladas with phantom fees
                # (12 such rows in the live histories by 2026-12-15).
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": score["score"],
                                 "motivo": f"high score, but observed 7-day momentum {ganho_esp:.1%} < minimum {config.ganho_minimo_pct:.0%}",
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            if len(carteira.posicoes) >= config.max_moedas:
                continue
            valor = min(valor_trade, carteira.caixa_usd)
            custo = custo_total_trade(valor, config=config)
            if valor <= custo:
                continue
            qtd = (valor - custo) / preco
            if round(qtd, 6) <= 0:
                decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                                 "preco": preco, "score": score["score"],
                                 "motivo": "slice below the 6-decimal "
                                           "quantity precision at this "
                                           "price; no cash spent for "
                                           "0.0 coins",
                                 "taxas_usd": 0.0, "valor_usd": 0.0})
                continue
            carteira.caixa_usd -= valor
            carteira.posicoes[moeda] = {"qtd": round(qtd, 6), "preco_medio": preco}
            motivo_compra = (f"score {score['score']} >= {sc_compra}, observed 7-day momentum {ganho_esp:.1%} passes the entry filter; estimated fee US$ {custo}"
                             if not inverter else f"reversal: score {score['score']} <= {sc_compra} (oversold)")
            decisoes.append({"quando": agora, "moeda": moeda, "acao": "compra",
                             "preco": preco, "score": score["score"],
                             "motivo": motivo_compra,
                             "taxas_usd": custo, "valor_usd": round(valor, 2)})
            continue

        decisoes.append({"quando": agora, "moeda": moeda, "acao": "parado",
                         "preco": preco, "score": score["score"],
                         "motivo": "no strong signal to trade",
                         "taxas_usd": 0.0, "valor_usd": 0.0})

    return _carimbar_fonte(decisoes, series)
