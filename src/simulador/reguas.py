"""Closed denominators for the two readiness rulers (2026-12-17).

Until this module existed, "~80% as a simulator / ~30% toward the real
robot" lived only in a panel and in memory: no file in this repository
listed the slices those percentages counted, so no piece of work could
verifiably move them (the only in-repo percentage was an old roadmap
line whose 30% meant "money-making strategy", not "real robot" -- the
semantics had drifted). This module is the single source of truth:

- ``SIMULADOR_V1``: engineering/product slices of the paper simulator.
  100% here means the *instrument* is finished; it does NOT mean any
  thesis makes money. Thesis evidence is gate P1, below.
- ``ROBO_PRONTO_PARA_PORTAO``: engineering needed so that, the day the
  gates pass, testnet (and later, only by a new express decision, real
  trading) can be switched on without writing the robot first.
- ``PORTOES_DECLARADOS``: clocks and human acts that code cannot
  accelerate or fake (P1 live days/trades, the 7-day funding clock, P2
  testnet days, the owner's account/identity/key, the express
  real-money decision). They are listed, never counted as code slices,
  and never silently dropped.

Percentages are an unweighted count of closed slices -- a deliberately
simple ruler, stated as such: the closed core slices were bigger than
several open ones, so the count understates how much *work* exists and
overstates nothing. A slice is "closed" only when its closing criterion
is verifiable in this repository (tests, a command, a dated record);
"blocked" counts as not closed. To update after integrating a front:
flip the status here, add the evidence, run
``python -m simulador.reguas`` to regenerate REGUAS.md, and let
tests/test_reguas.py prove document and code still agree.

State at the 2026-12-17 rulers/panel commit: parallel fronts
(execution, validation, theses, testnet) were in flight and are listed
as named open slices; the integrator closes them here with evidence.
Nothing here is a promise of profit; paper trading only.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Fatia:
    codigo: str
    nome: str
    criterio: str          # verifiable closing criterion
    estado: str            # "closed" | "open" | "blocked"
    evidencia: str = ""    # where to verify, or why it is blocked


def _f(codigo, nome, criterio, estado, evidencia=""):
    assert estado in ("closed", "open", "blocked"), estado
    return Fatia(codigo, nome, criterio, estado, evidencia)


SIMULADOR_V1 = (
    _f("S01", "Single decision engine (live = backtest)",
       "Backtest replays the same decision code as the live cycle; a "
       "test proves no second rule set exists.", "closed",
       "gate P0, PORTAO.md; backtest.py + agente.py"),
    _f("S02", "Closed candles and whole-cycle price source",
       "Scores use closed daily candles only; one source per cycle, "
       "recorded per coin; no source, no trade.", "closed",
       "data.py; tests/test_candle_fechado.py, test_fonte_precos.py"),
    _f("S03", "Fees from one source, reconciled",
       "Fee deducted equals fee recorded, spot/futures/slippage from "
       "config.py only, tested to the cent.", "closed",
       "config.py; tests/test_reconciliacao_taxas.py"),
    _f("S04", "Funding measured and marked; new shorts suspended",
       "Funding applied/recorded every cycle with named source, short "
       "P&L marked partly measured everywhere, new shorts off in code "
       "until verified.", "closed",
       "funding_liquidado.py, evidencia_funding.py; the 7-day clock "
       "itself is a declared gate, not this slice"),
    _f("S05", "Frozen, versioned theses and swap rule",
       "Theses immutable per version; swap only under the "
       "pre-registered criterion, in code.", "closed",
       "agente.VARIANTES; portao.troca_de_tese_permitida"),
    _f("S06", "Live rulers: buy-and-hold and DCA",
       "Both run live on the same capital and fees, same window "
       "comparisons only.", "closed", "state/sleeves/buy_and_hold, dca"),
    _f("S07", "Risk governor in the live cycle",
       "Drawdown pauses/alerts applied in the cycle and recorded, "
       "rulers exempt, tested.", "closed", "governador.py"),
    _f("S08", "24/7 hourly cycle with committed state",
       "Scheduled cycle runs unattended, state/history/evolution "
       "committed back, failures visible.", "closed",
       ".github/workflows/agendado.yml; state/"),
    _f("S09", "Mechanical gate collectors (P1, P2, funding)",
       "Gate evidence collected from the committed record by command, "
       "no hand-typed numbers.", "closed",
       "evidencia_p1.py, evidencia_p2.py, evidencia_funding.py"),
    _f("S10", "Reproducible snapshots, backtest and metrics",
       "Recorded regimes re-runnable offline; Sharpe/Sortino/"
       "drawdown/win-rate from one metrics module.", "closed",
       "data/recorded/; backtest.py, metricas.py"),
    _f("S11", "Test suite and CI",
       "Full suite green in CI on push/PR and before every live cycle.",
       "closed", "tests/ (330 tests at the 2026-12-17 audit); ci.yml"),
    _f("S12", "Financial report and self-assessment",
       "Reports generated from history, fees and provisional-short "
       "mark included.", "closed",
       "relatorio_financeiro.py, autoavaliacao.py"),
    _f("S13", "Unified read-only panel/report",
       "One command: total value first, every model, fees paid plus "
       "closing fees, drawdown, trades, P1/P2/funding clocks, health; "
       "proven on synthetic state and on the real state without "
       "mutating it.", "closed",
       "painel.py (python -m simulador.painel); tests/test_painel.py"),
    _f("S14", "Faithful simulated execution, behind a flag",
       "Spread, volatility-scaled slippage, rejection, partial fill, "
       "latency/downtime; default stays today's model so the live P1 "
       "sample is not broken; snapshots re-run as diagnosis.", "open",
       "execution front, 2026-12-17"),
    _f("S15", "Advanced validation",
       "Rolling walk-forward, bootstrap/Monte Carlo, cost sensitivity "
       "1x/2x/5x, multiple-comparison correction in code; diagnosis "
       "only, no retune on the same snapshots.", "open",
       "validation front, 2026-12-17"),
    _f("S16", "Data circuit breakers, fail-closed",
       "Stale price, absurd jump, divergent source, depeg, delisted "
       "coin refuse the datum; thresholds pre-registered.", "open",
       "execution/data front, 2026-12-17"),
    _f("S17", "Atomic state, replay and reconciliation",
       "Tmp+replace writes, checksum, history replayed against state "
       "with divergences named (including labelled legacy residue).",
       "open", "parallel front, 2026-12-17"),
    _f("S18", "Risk diagnostics and shadow limits",
       "Correlation/beta/volatility/stress over the snapshots; daily "
       "loss limit and kill switch in shadow (records what it would "
       "have done; switching live needs a dated owner decision).",
       "open", "validation/risk front, 2026-12-17"),
    _f("S19", "New candidate theses, pre-registered",
       "Candidates registered before evaluation, judged against "
       "buy-and-hold/DCA/control net of fees, discarded with numbers "
       "when they fail; no in-place retune.", "open",
       "theses front, 2026-12-17"),
    _f("S20", "Safe cycle push active in the workflow + alerts",
       "Cycle commit survives a concurrent push (fetch/merge/retry, "
       "never force) in the live workflow, and a stalled cycle raises "
       "an actionable alert.", "blocked",
       "scripts/push_estado.sh is written and tested "
       "(tests/test_push_estado.py), but the available token has no "
       "'workflow' scope, so .github/workflows/ cannot be pushed; "
       "see OPERACAO.md. Not closed until it runs live"),
    _f("S21", "Denominators, roadmap and version",
       "Closed rulers in code, roadmap current in English and "
       "Portuguese, one consistent version, all test-checked.",
       "closed", "reguas.py/REGUAS.md, ROADMAP.md, ROADMAP.pt-BR.md"),
    _f("S22", "Final acceptance as a user",
       "Hidden rigorous clients run the finished simulator from the "
       "manual only; real flaws fixed and re-verified before v1.0 is "
       "declared.", "open", "after S14-S20 integrate"),
)

ROBO_PRONTO_PARA_PORTAO = (
    _f("R01", "Reusable decision engine",
       "The paper engine is the robot's engine: same rules, no fork.",
       "closed", "agente.py (S01)"),
    _f("R02", "Order-intent interface",
       "Strategy emits intents (reason, reference price, validity), "
       "never orders; paper and adapter consume the same contract.",
       "open", "execution front, 2026-12-17"),
    _f("R03", "Pre-trade risk",
       "Per-asset/total/direction exposure, max order size, deviation "
       "vs reference price (fat-finger), daily loss limit; numbers "
       "registered, refusals recorded.", "open",
       "execution/risk front, 2026-12-17"),
    _f("R04", "Idempotent order state machine",
       "Sent/partial/filled/rejected/expired persisted; deterministic "
       "client id; restart resumes without duplicating an order.",
       "open", "testnet front, 2026-12-17"),
    _f("R05", "Testnet adapter, locked by the gate",
       "Injectable transport (mock in tests), refuses in code while P1 "
       "is not approved, no key, no account, no mainnet path.", "open",
       "testnet front, 2026-12-17"),
    _f("R06", "Offline testnet safety guard",
       "Endpoint allowlist, symbol filters, unsigned payload, "
       "clock-skew and response reconciliation, tested offline.",
       "closed", "testnet.py; tests/test_testnet.py"),
    _f("R07", "Reconciliation wallet x statement",
       "Internal state reconciled against an exchange statement "
       "(mock), divergence halts new orders.", "open",
       "testnet front, 2026-12-17"),
    _f("R08", "Secret handling without a real secret",
       "Loader outside the repo, log redaction, signing tested with a "
       "public vector, withdrawal-enabled key refused (mock).", "open",
       "testnet front, 2026-12-17"),
    _f("R09", "Rate limits and unknown-state timeouts",
       "429 backoff honouring Retry-After, hard stop on ban, timeout "
       "means unknown -- query by client id, never resend blind.",
       "open", "execution/testnet front, 2026-12-17"),
    _f("R10", "Operational kill switch, rehearsed on paper",
       "One flag/file stops new orders and is tested end to end, with "
       "a written rule for who re-arms it and when.", "open",
       "risk front, 2026-12-17"),
    _f("R11", "Atomic state and replay",
       "Same criterion as S17; a crash mid-write loses nothing and "
       "replay reproduces the state.", "open", "shared with S17"),
    _f("R12", "Health, alerts and dead-man's switch",
       "Cycle health structured; silence itself alerts within a "
       "stated bound.", "open", "shared with S20 alerts"),
    _f("R13", "Faithful simulated execution",
       "Same criterion as S14, so paper fills stop flattering the "
       "robot.", "open", "shared with S14"),
    _f("R14", "Data circuit breakers",
       "Same criterion as S16, fail-closed before any order path.",
       "open", "shared with S16"),
    _f("R15", "Unified panel/monitoring",
       "Same criterion as S13; one read-only view of value, fees, "
       "clocks and health.", "closed", "painel.py"),
    _f("R16", "P2 evidence format and collector",
       "Testnet days/failures/kill-switch evidence collected "
       "mechanically; empty record reads as not started.", "closed",
       "evidencia_p2.py"),
    _f("R17", "Security plan",
       "Trade-only key, withdrawals off, IP whitelist, sub-account, "
       "hard limits, incident response, written before any key "
       "exists.", "closed", "PLANO_SEGURANCA.md"),
    _f("R18", "Hosting and operations runbook",
       "Where the robot would run 24/7, deploys gated by tests, "
       "backup/restore and incident steps rehearsed on paper; no "
       "account created.", "open", "after R05/R10"),
    _f("R19", "End-to-end mock rehearsal, adversarial",
       "Decision -> intent -> risk -> adapter (mock) -> fills -> "
       "reconciliation -> panel, including timeout, rejection, "
       "partial fill and kill switch.", "open",
       "after R02-R10 integrate"),
    _f("R20", "Denominators, roadmap and version",
       "Same criterion as S21: closed rulers in code, current roadmaps, one consistent version, test-checked.", "closed", "reguas.py/REGUAS.md"),
)

# Clocks and human acts: declared, never counted, never faked.
PORTOES_DECLARADOS = (
    ("P1 -- thesis evidence",
     ">=30 live days AND >=30 closed trades since the P0 closure, "
     "beating buy-and-hold and DCA net of fees, positive in more than "
     "one regime (PORTAO.md). Market time; at the 2026-12-17 reading "
     "the control had 1 live day and 1 closed trade, and P1.2 cannot "
     "be rescued for the current thesis by choosing windows."),
    ("Funding verification clock",
     ">=7 consecutive covered live days, then a dated owner decision; "
     "completing the clock never reopens shorts by itself. Backfill "
     "never advances it."),
    ("P2 -- mandatory testnet",
     ">=14 testnet days after P1 passes, same decision code, tested "
     "kill switch, no unexplained failure. Testnet validates "
     "engineering, never return."),
    ("Owner's real-world acts",
     "Exchange account, identity verification and a trade-only key "
     "are the owner's acts, only after the gates; no key ever passes "
     "through chat or this repository."),
    ("Express real-money decision",
     "Passing every gate authorises nothing by itself. Real money "
     "needs a new, express, dated decision by the owner, starting "
     "with an amount accepted as losable in full."),
    ("Workflow token scope",
     "Activating the safe cycle push (S20) needs a token with the "
     "'workflow' scope; the current one has gist/read:org/repo. Until "
     "the owner re-authorises, the tested script waits in scripts/ "
     "and the live cycle keeps its simple push (OPERACAO.md)."),
)


def resumo(fatias) -> dict:
    fechadas = [f for f in fatias if f.estado == "closed"]
    return {"fechadas": len(fechadas), "total": len(fatias),
            "pct": round(100.0 * len(fechadas) / len(fatias), 1)}


def _tabela(fatias) -> str:
    linhas = ["| Slice | Name | State | Closing criterion | Evidence |",
              "|---|---|---|---|---|"]
    for f in fatias:
        linhas.append(f"| {f.codigo} | {f.nome} | {f.estado} | "
                      f"{f.criterio} | {f.evidencia} |")
    return "\n".join(linhas)


def gerar_markdown() -> str:
    s, r = resumo(SIMULADOR_V1), resumo(ROBO_PRONTO_PARA_PORTAO)
    portoes = "\n".join(f"- **{n}.** {d}" for n, d in PORTOES_DECLARADOS)
    return f"""# Rulers — closed denominators (generated, do not hand-edit)

> Generated by `python -m simulador.reguas` from
> `src/simulador/reguas.py`, the single source of truth. To change a
> percentage, close a slice there with evidence and regenerate;
> `tests/test_reguas.py` fails if this file and the code disagree.
> Paper trading only; nothing here is a promise of profit.

## Why these numbers differ from the old ~80% / ~30%

The old percentages had **no denominator in this repository** (audit,
2026-12-17): they were panel judgement about a working core, and the
30% had drifted in meaning (the only in-repo line said "money-making
strategy", not "real robot"). On 2026-12-17, before that day's parallel
fronts, the closed count was **simulator 12/22 = 54.5%** and **robot
engineering 4/20 = 20.0%**. The drop is not lost work: the v1.0 bar was
raised in writing to professional fidelity and validation (faithful
execution, rolling validation, data breakers, atomic state, acceptance
as a user), slices are unweighted, and the big closed core counts the
same as a small open slice. What the new ruler buys is that every future
point is a named, verifiable slice — and that market clocks (P1, P2,
funding) and the owner's decisions are declared gates below, never
disguised as code.

100% of the simulator means the instrument is finished, **not** that any
thesis makes money. 100% of the robot ruler means the engineering is
ready for the gate, **not** that real money is authorised.

## Simulator v1.0 — {s['fechadas']}/{s['total']} = {s['pct']}%

{_tabela(SIMULADOR_V1)}

## Real robot, ready for the gate (engineering) — {r['fechadas']}/{r['total']} = {r['pct']}%

{_tabela(ROBO_PRONTO_PARA_PORTAO)}

## Declared gates — clocks and human acts, never counted

{portoes}
"""


if __name__ == "__main__":
    from pathlib import Path
    destino = Path(__file__).resolve().parents[2] / "REGUAS.md"
    destino.write_text(gerar_markdown(), encoding="utf-8")
    s, r = resumo(SIMULADOR_V1), resumo(ROBO_PRONTO_PARA_PORTAO)
    print(f"REGUAS.md regenerated: simulator {s['fechadas']}/{s['total']} "
          f"= {s['pct']}%, robot {r['fechadas']}/{r['total']} = {r['pct']}%")
