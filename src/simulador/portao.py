"""Pre-registered go/no-go gate — replaces the old day-10 checkpoint.

Approved by the owner on 2026-12-15 and registered here BEFORE any
evaluation it will judge. Changing a threshold is allowed only with a
new dated version of this registration, never retroactively to justify
a decision already taken.

Three sequential gates; failing any one blocks the next phase. There
is no shortcut and no conditional approval that skips a gate:

- P0 — Reliable measurement. Are the numbers we would decide on true
  and reproducible? (one engine, corrected backtest, funding resolved
  or shorts suspended, buy-and-hold + DCA comparisons in code,
  reconciled accounting and a single threshold source)
- P1 — Thesis evidence. Does the thesis win consistently, out of
  sample and in more than one regime? (>= 30 live days AND >= 30
  closed trades, backtest in >= 2 disjoint periods beating
  buy-and-hold and DCA in each, drawdown < 20%, Sharpe > 0.5)
- P2 — Mandatory testnet. Does the real robot execute correctly with
  fake exchange money under the real safety rules? (>= 14 days,
  no unexplained execution failure, kill switch tested)

Day 10 is NOT a decision date any more: it is only a P0 progress
review. The earliest real money could even be discussed is
P0 + 30 live days + 14 testnet days — and only with a new express
decision by the owner. This module never authorises real money by
itself: `dinheiro_real_autorizado` stays False unless every gate
passed AND that express decision is recorded as an input.

Thesis swaps follow the pre-registered rule in
`troca_de_tese_permitida` (>= 30 closed trades, >= 14 comparison
days, candidate ahead by > 2 p.p. with the current thesis negative,
candidate backtest positive in >= 2 periods, theses immutable and
versioned — a swap creates a new version, never an in-place mutation).
No swap is allowed while P0 has not passed: unreliable measurement
cannot judge a thesis.

Paper trading only. Nothing here connects to an exchange, holds a key
or moves real money.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class CriteriosPortao:
    """The pre-registered thresholds. Frozen: a change is a new version."""

    versao: str = "portao-v1"
    registrado_em: str = "2026-12-15"
    # P1 — minimum live sample per thesis evaluated
    min_dias_ao_vivo: int = 30
    min_trades_fechados: int = 30
    min_periodos_backtest: int = 2
    drawdown_max_pct: float = 20.0        # strictly below
    sharpe_minimo: float = 0.5            # strictly above
    tolerancia_walk_forward_pp: float = 10.0
    perda_diaria_max_pct: float = 10.0
    # Thesis swap rule
    min_dias_comparacao_troca: int = 14
    diferenca_minima_troca_pp: float = 2.0  # strictly more than
    # P0.3 — funding verification window before shorts may reopen
    min_dias_funding_verificado: int = 7
    # P2 — mandatory testnet, independent of any paper result
    min_dias_testnet: int = 14


CRITERIOS = CriteriosPortao()

# Gate P0.3, suspension branch — the ONE canonical marking for any
# report that shows a return/total value containing short P&L.
# Reports import this text; they never reword it locally, so the
# warning cannot drift between surfaces. It applies whenever the
# history/decisions behind the number contain a "short" or "funding"
# row (or an open short position): funding was unmeasured for most
# of the history, so that P&L is missing a term the size of the
# result itself. Since 2026-12-16 the OKX proxy rate is measured
# and applied every cycle (see PORTAO.md), but the source is not
# yet verified (>= 7 consecutive covered days), so the mark stays
# and new shorts stay suspended.
MARCA_PNL_SHORT_PROVISORIO = (
    "Short P&L in this result is provisional — funding term only "
    "partly measured (gate P0.3, PORTAO.md): funding before "
    "2026-12-16 was charged as zero live (the Binance futures "
    "endpoint is region-blocked from the cloud runner) and is "
    "re-measured from settled OKX proxy rates where the position "
    "is reconstructable, in auditable correction rows; since then "
    "an OKX proxy rate is measured and applied every cycle, but it "
    "is not yet verified (needs >= 7 consecutive covered live "
    "days; settled-data backfill never advances that clock), and "
    "new shorts are suspended until verification."
)

# P0 items: every one is mandatory. Missing evidence counts as failure
# — a gate whose inputs do not exist cannot pass, it can only be
# asserted, which is exactly the defect this gate replaces.
ITENS_P0 = {
    "motor_unico_reproduzivel": (
        "P0.1 one reproducible engine: the backtest runs the same code "
        "as the live agent and every headline number re-runs from a "
        "clean checkout"),
    "backtest_corrigido": (
        "P0.2 corrected backtest: no re-buy stacking past the per-coin "
        "cap or the reserve floor, caps on current value, daily closes "
        "only, price source recorded per coin per cycle"),
    "funding_resolvido_ou_shorts_suspensos": (
        "P0.3 funding resolved (verified source applied every cycle) "
        "or new shorts suspended with historical short P&L marked "
        "provisional — funding term only partly measured"),
    "comparacoes_buy_and_hold_e_dca": (
        "P0.4 buy-and-hold and DCA implemented in code and reported "
        "for the same period from the same command"),
    "contabilidade_reconciliada_e_limiar_unico": (
        "P0.5 fees recorded = fees deducted, short close P&L net of "
        "fees, one source of truth for thresholds, risk governor in "
        "code (pause buys on >10% daily drawdown)"),
}


@dataclass
class ResultadoPortao:
    fase: str
    aprovado: bool
    bloqueios: list[str] = field(default_factory=list)

    def como_dicionario(self) -> dict:
        return {"fase": self.fase, "aprovado": self.aprovado,
                "bloqueios": list(self.bloqueios)}


def _numero(valor):
    """Finite real number, else None (2026-12-18 adversarial hunt).

    NaN loses every comparison, so ``nan <= 0``, ``nan < 30`` and
    ``nan >= 20`` are all False: all-NaN evidence used to APPROVE P1,
    P2 and a thesis swap with zero blocks. Inf, bool (True == 1) and
    string numbers are corrupt evidence too, never a reading. Valid
    int/float inputs return unchanged, so no threshold moves."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    return valor if math.isfinite(valor) else None


def _janelas_sobrepostas(periodos) -> bool:
    """True if any two DECLARED backtest windows overlap or are
    unparseable. P1.2 says disjoint periods: the same registered
    window listed twice is one regime, not two. Periods without a
    ``janela`` keep the old shape (the collector always declares it)."""
    intervalos = []
    for periodo in periodos:
        janela = periodo.get("janela") if isinstance(periodo, dict) else None
        if janela is None:
            continue
        m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})\.\.(\d{4}-\d{2}-\d{2})",
                         janela) if isinstance(janela, str) else None
        if not m:
            return True
        try:
            inicio, fim = date.fromisoformat(m.group(1)), date.fromisoformat(m.group(2))
        except ValueError:
            return True
        if inicio > fim or any(inicio <= f and i <= fim for i, f in intervalos):
            return True
        intervalos.append((inicio, fim))
    return False


def avaliar_p0(evidencias: dict,
               criterios: CriteriosPortao = CRITERIOS) -> ResultadoPortao:
    """P0 — reliable measurement. `evidencias` maps each ITENS_P0 key
    to True only when its pass condition is demonstrably met."""
    if not isinstance(evidencias, dict):
        evidencias = {}
    bloqueios = [descricao for chave, descricao in ITENS_P0.items()
                 if evidencias.get(chave) is not True]
    return ResultadoPortao("P0", not bloqueios, bloqueios)


def _avaliar_periodo(periodo: dict, indice: int,
                     criterios: CriteriosPortao) -> list[str]:
    rotulo = f"P1.2 backtest period {indice + 1}"
    bloqueios = []
    if not isinstance(periodo, dict):
        return [f"{rotulo}: corrupt period record, no verdict from it"]
    retorno = _numero(periodo.get("retorno_pct"))
    if retorno is None or retorno <= 0:
        bloqueios.append(f"{rotulo}: net return must be positive")
        return bloqueios
    for chave, nome in (("buy_and_hold_pct", "buy-and-hold"),
                        ("dca_pct", "DCA")):
        benchmark = _numero(periodo.get(chave))
        if benchmark is None or retorno <= benchmark:
            bloqueios.append(f"{rotulo}: must beat {nome} in the same period")
    drawdown = _numero(periodo.get("drawdown_max_pct"))
    if drawdown is None or drawdown < 0 or drawdown >= criterios.drawdown_max_pct:
        bloqueios.append(
            f"{rotulo}: max drawdown must be < {criterios.drawdown_max_pct}%")
    sharpe = _numero(periodo.get("sharpe"))
    if sharpe is None or sharpe <= criterios.sharpe_minimo:
        bloqueios.append(f"{rotulo}: Sharpe must be > {criterios.sharpe_minimo}")
    wf = _numero(periodo.get("walk_forward_diferenca_pp"))
    if wf is None or wf < -criterios.tolerancia_walk_forward_pp:
        bloqueios.append(
            f"{rotulo}: walk-forward test more than "
            f"{criterios.tolerancia_walk_forward_pp} p.p. worse than train "
            f"(overfitting suspicion) or not measured")
    return bloqueios


def avaliar_p1(evidencias: dict, p0_aprovado: bool,
               criterios: CriteriosPortao = CRITERIOS) -> ResultadoPortao:
    """P1 — thesis evidence. Only opens after P0.

    `evidencias`: dias_ao_vivo, trades_fechados, periodos_backtest
    (list of per-period dicts, see _avaliar_periodo) and ao_vivo
    (retorno_pct, buy_and_hold_pct, dca_pct, drawdown_max_pct,
    pior_dia_pct, governador_atuou).
    """
    bloqueios: list[str] = []
    if p0_aprovado is not True:
        bloqueios.append("P1 does not open before P0 passes")
        return ResultadoPortao("P1", False, bloqueios)
    if not isinstance(evidencias, dict):
        evidencias = {}
    dias = _numero(evidencias.get("dias_ao_vivo")) or 0
    if dias < criterios.min_dias_ao_vivo:
        bloqueios.append(
            f"P1.1 live sample: {dias} days < {criterios.min_dias_ao_vivo} "
            f"minimum — the thesis stays under observation, no decision")
    trades = _numero(evidencias.get("trades_fechados")) or 0
    if trades < criterios.min_trades_fechados:
        bloqueios.append(
            f"P1.1 live sample: {trades} closed trades < "
            f"{criterios.min_trades_fechados} minimum")
    periodos = evidencias.get("periodos_backtest")
    if not isinstance(periodos, (list, tuple)):
        periodos = []
    if _janelas_sobrepostas(periodos):
        bloqueios.append(
            "P1.2 declared backtest windows overlap or are corrupt: "
            "disjoint periods are required, one regime twice is not two")
    if len(periodos) < criterios.min_periodos_backtest:
        bloqueios.append(
            f"P1.2 backtest in at least {criterios.min_periodos_backtest} "
            f"disjoint periods (more than one regime) is required")
    for indice, periodo in enumerate(periodos):
        bloqueios.extend(_avaliar_periodo(periodo, indice, criterios))
    ao_vivo = evidencias.get("ao_vivo")
    if not isinstance(ao_vivo, dict):
        ao_vivo = {}
    retorno = _numero(ao_vivo.get("retorno_pct"))
    if retorno is None or retorno <= 0:
        bloqueios.append("P1.3 live net return must be positive")
    else:
        for chave, nome in (("buy_and_hold_pct", "buy-and-hold"),
                            ("dca_pct", "DCA")):
            benchmark = _numero(ao_vivo.get(chave))
            if benchmark is None or retorno <= benchmark:
                bloqueios.append(
                    f"P1.3 live return must beat {nome} in the same period")
    drawdown = _numero(ao_vivo.get("drawdown_max_pct"))
    if drawdown is None or drawdown < 0 or drawdown >= criterios.drawdown_max_pct:
        bloqueios.append(
            f"P1.3 live max drawdown must be < {criterios.drawdown_max_pct}%")
    pior_dia = _numero(ao_vivo.get("pior_dia_pct"))
    if pior_dia is None or (
            pior_dia < -criterios.perda_diaria_max_pct
            and ao_vivo.get("governador_atuou") is not True):
        bloqueios.append(
            f"P1.3 no live day may lose more than "
            f"{criterios.perda_diaria_max_pct}% without the risk governor "
            f"having paused new buys")
    return ResultadoPortao("P1", not bloqueios, bloqueios)


def avaliar_p2(evidencias: dict, p1_aprovado: bool,
               criterios: CriteriosPortao = CRITERIOS) -> ResultadoPortao:
    """P2 — mandatory testnet. Only opens after P1, and never depends
    on a paper-trading result: it tests real execution (orders,
    partial fills, rejections, downtime, keys, limits) with fake
    exchange money."""
    bloqueios: list[str] = []
    if p1_aprovado is not True:
        bloqueios.append("P2 does not open before P1 passes")
        return ResultadoPortao("P2", False, bloqueios)
    if not isinstance(evidencias, dict):
        evidencias = {}
    dias = _numero(evidencias.get("dias_testnet")) or 0
    if dias < criterios.min_dias_testnet:
        bloqueios.append(
            f"P2 testnet: {dias} days < {criterios.min_dias_testnet} minimum")
    falhas = _numero(evidencias.get("falhas_execucao_nao_explicadas"))
    # Missing/NaN/negative failures used to read as zero failures.
    if falhas is None or falhas != 0:
        bloqueios.append(
            "P2 testnet: unexplained execution failures must be zero "
            "(cause identified and fixed, then the count restarts)")
    if evidencias.get("replica_simulador") is not True:
        bloqueios.append(
            "P2 testnet: behaviour must replicate the simulator (same "
            "decisions and sizes, within real fill/slippage tolerance)")
    if evidencias.get("perda_diaria_excedida") is not False:
        bloqueios.append(
            "P2 testnet: no day may exceed the daily loss limit "
            "(a kill-switch trip on loss sends the thesis back to review)")
    if evidencias.get("kill_switch_testado") is not True:
        bloqueios.append("P2 testnet: kill switch must be tested and working")
    return ResultadoPortao("P2", not bloqueios, bloqueios)


def avaliar_portao(evidencias_p0: dict, evidencias_p1: dict,
                   evidencias_p2: dict,
                   decisao_expressa_dono: bool = False,
                   criterios: CriteriosPortao = CRITERIOS) -> dict:
    """Runs P0 -> P1 -> P2 in sequence.

    Real money is authorised only if all three gates pass AND the
    owner records a new express decision. Passing the gates alone
    authorises nothing.
    """
    p0 = avaliar_p0(evidencias_p0, criterios)
    p1 = avaliar_p1(evidencias_p1, p0.aprovado, criterios)
    p2 = avaliar_p2(evidencias_p2, p1.aprovado, criterios)
    return {
        "criterios_versao": criterios.versao,
        "criterios_registrado_em": criterios.registrado_em,
        "fases": [p0.como_dicionario(), p1.como_dicionario(),
                  p2.como_dicionario()],
        "dinheiro_real_autorizado": bool(
            p0.aprovado and p1.aprovado and p2.aprovado
            and decisao_expressa_dono is True),
    }


def proxima_versao(nome: str) -> str:
    """Next immutable thesis version: 'controle' -> 'controle-v2',
    'controle-v2' -> 'controle-v3'. A swap creates the new version;
    the old name, wallet and open positions stay untouched."""
    casamento = re.fullmatch(r"(.+)-v(\d+)", nome)
    if casamento:
        return f"{casamento.group(1)}-v{int(casamento.group(2)) + 1}"
    return f"{nome}-v2"


def troca_de_tese_permitida(*, p0_aprovado: bool,
                            trades_fechados_tese_atual: int,
                            dias_comparacao: int,
                            retorno_atual_pct: float,
                            retorno_candidata_pct: float,
                            candidata_periodos_backtest_positivos: int,
                            versao_atual: str,
                            versao_candidata: str,
                            criterios: CriteriosPortao = CRITERIOS
                            ) -> ResultadoPortao:
    """Pre-registered thesis-swap rule (replaces the old vague rule
    that ordered swaps on days of noise). ALL conditions must hold;
    the returned bloqueios list every one that fails, so the swap
    record can cite them."""
    bloqueios: list[str] = []
    # Corrupt numbers block by name and fall to failing values, so no
    # comparison below can be won by NaN and nothing crashes. Valid
    # inputs pass through unchanged (guard-tested).
    _nums = [_numero(v) for v in (
        trades_fechados_tese_atual, dias_comparacao, retorno_atual_pct,
        retorno_candidata_pct, candidata_periodos_backtest_positivos)]
    if any(v is None for v in _nums):
        bloqueios.append("corrupt or missing numeric evidence "
                         "(NaN/Inf/bool/string is not a measurement)")
    (trades_fechados_tese_atual, dias_comparacao, retorno_atual_pct,
     retorno_candidata_pct, candidata_periodos_backtest_positivos) = (
        _nums[0] or 0, _nums[1] or 0,
        0 if _nums[2] is None else _nums[2],
        0 if _nums[3] is None else _nums[3], _nums[4] or 0)
    if not isinstance(versao_atual, str):
        versao_atual = ""
    if not isinstance(versao_candidata, str):
        versao_candidata = ""
    if p0_aprovado is not True:
        bloqueios.append(
            "no thesis swap during P0: unreliable measurement cannot "
            "judge a thesis")
    if trades_fechados_tese_atual < criterios.min_trades_fechados:
        bloqueios.append(
            f"minimum sample: {trades_fechados_tese_atual} closed trades "
            f"< {criterios.min_trades_fechados}")
    if dias_comparacao < criterios.min_dias_comparacao_troca:
        bloqueios.append(
            f"minimum sample: {dias_comparacao} comparison days < "
            f"{criterios.min_dias_comparacao_troca} (never a swap decided "
            f"in a window of hours)")
    if retorno_atual_pct >= 0:
        bloqueios.append(
            "the current thesis is not losing net in the comparison "
            "period, so there is nothing to discard")
    diferenca = retorno_candidata_pct - retorno_atual_pct
    if diferenca <= criterios.diferenca_minima_troca_pp:
        bloqueios.append(
            f"candidate ahead by {diferenca:.2f} p.p., not more than "
            f"{criterios.diferenca_minima_troca_pp} p.p. of net return")
    if candidata_periodos_backtest_positivos < criterios.min_periodos_backtest:
        bloqueios.append(
            f"candidate needs a corrected (P0) backtest positive in at "
            f"least {criterios.min_periodos_backtest} periods — never a "
            f"candidate that lost its backtest")
    if versao_candidata == versao_atual or not re.fullmatch(
            r".+-v\d+", versao_candidata):
        bloqueios.append(
            "theses are immutable and versioned: a swap creates a new "
            "version (e.g. controle-v2), never an in-place mutation "
            "keeping the old name")
    elif versao_candidata.rsplit("-v", 1)[0] == versao_atual.rsplit("-v", 1)[0] \
            and versao_candidata != proxima_versao(versao_atual):
        bloqueios.append(
            f"same thesis family: the new version must be "
            f"{proxima_versao(versao_atual)}, not {versao_candidata}")
    return ResultadoPortao("troca_de_tese", not bloqueios, bloqueios)


def shorts_novos_permitidos(funding_verificado: bool,
                            funding_rates: dict | None,
                            moeda: str) -> bool:
    """Gate P0.3 in code: a new short may open only when the funding
    source is verified (applied every cycle for at least
    CRITERIOS.min_dias_funding_verificado consecutive days, recorded)
    AND this cycle actually carries a rate for the coin. Otherwise
    shorts stay suspended — opening one with funding 'not measured'
    would book a P&L missing a term the size of the result itself.
    Already-open shorts are still managed and closed normally."""
    # "false" is truthy and a NaN/string rate is not None: both used
    # to permit a short. Valid live inputs (bool + finite float rate,
    # agente.py) are unchanged.
    return bool(funding_verificado is True
                and isinstance(funding_rates, dict)
                and _numero(funding_rates.get(moeda)) is not None)
