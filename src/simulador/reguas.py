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

The five parallel fronts of 2026-12-17 and their integration closed
the slices their evidence actually proved, shadow/offline counting
only where the criterion said so; what remains open or blocked says
exactly why, next to the slice.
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
       "itself is a declared gate, not this slice. 2026-12-18: the "
       "offline short-reopening design exists in shadow "
       "(short_reabertura.py, SHORT_REOPENING.md) -- recomputed "
       "funding evidence plus an express dated decision, "
       "fail-closed, real-hours funding and exact-quantity buy-back "
       "for a NEW sample, take_profit birth manifest; nothing "
       "wired, shorts stay suspended, completing the clock opens "
       "nothing. Hidden clients of 0.6.0 closed a grave hole in "
       "that offline design the same day: rehearsal funding must "
       "tile exactly [open, close] from the verified source, or "
       "the result is funding-pending with no P&L (duplicated, "
       "empty, partial, foreign-source and bool-price cases "
       "tested); still shadow, shorts still suspended"),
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
       "sample is not broken; snapshots re-run as diagnosis.", "closed",
       "execucao_simulada.py shadow/off (ATIVO_NO_VIVO=False), "
       "validacao.sensibilidade_custos re-runs snapshots with "
       "pessimistic fills; EXECUCAO_FIEL.md. Limit: spread/depth are "
       "still declared assumptions in the model; wired 2026-12-17 to "
       "record the real top of book every cycle in shadow "
       "(livro_sombra.py, state/livro_sombra.csv, gaps as rows, "
       "fail-open, nothing fed back), so the assumption is now "
       "measurable from the next cycle on (no live row claimed here) "
       "-- calibrating from that tape is a dated decision "
       "for a new sample, and a few cycles calibrate nothing. "
       "Dated 2026-12-18: that new sample now exists beside P1, "
       "never instead of it -- the simulated robot cohort "
       "(ROBOT_COHORT.md, 12 theses + the rulers, real book spread, "
       "depth None and assumed volume declared, ATIVO_NO_VIVO still "
       "False about P1, cycle with/without proven identical outside "
       "state/coorte_robo/). It is not P1 or P2 evidence and closes "
       "no ruler by itself. Observed live 2026-12-18: the cohort "
       "was born at 17:57:23 UTC (state aa18273, manifest with 12 "
       "theses plus buy_and_hold/dca, US$ 10,000 fictitious each, "
       "funding_verificado false, no shorts), US$ 139,955.39 of "
       "140,000 after 78 buy fills against the real book, 0 "
       "refusals, replay checking and reconciliation exact; every "
       "verdict too early. Its report now names the "
       "mid-versus-reference parcel so the execution account "
       "closes to the cent on that real state (44.61 = fees 28.74 "
       "+ spread 5.17 + impact 1.38 + latency 5.50 + mid-reference "
       "3.81 + rounding 0.01)"),
    _f("S15", "Advanced validation",
       "Rolling walk-forward, bootstrap/Monte Carlo, cost sensitivity "
       "1x/2x/5x, multiple-comparison correction in code; diagnosis "
       "only, no retune on the same snapshots.", "closed",
       "validacao.py (rolling segments, purged folds, bootstrap/"
       "permutation, 1x/2x/5x, PBO that refuses thin samples, "
       "lookahead detector); VALIDATION_AND_SHADOW_RISK.md. Auxiliary "
       "diagnostic, never P1 evidence"),
    _f("S16", "Data circuit breakers, fail-closed",
       "Stale price, absurd jump, divergent source, depeg, delisted "
       "coin refuse the datum; thresholds pre-registered.", "closed",
       "qualidade_dados.py; wired every cycle in shadow "
       "(sombra_ciclo.py records what would have been refused, blocks "
       "nothing inside the running sample; active mode fails closed "
       "and needs a dated decision). Limit: no timestamps or second "
       "source on live series yet, staleness reads unknown"),
    _f("S17", "Atomic state, replay and reconciliation",
       "Tmp+replace writes, checksum, history replayed against state "
       "with divergences named (including labelled legacy residue).",
       "closed",
       "estado_atomico.py wired into salvar/carregar_estado "
       "(tmp+fsync+replace, backups, loud recovery; 2026-12-18: a "
       "file that parses but lacks caixa_usd/ciclos is unreadable, "
       "never a silent new wallet, journal recovers after a crash); "
       "reconciliacao_estado.py now replays cash and shorts too "
       "(2026-12-18: 17/20 models to the cent, controle/"
       "take_profit/reversao named for events the history never "
       "recorded; a ghost position is no longer approved). Declared "
       "live defect fix, at most 1 cent per affected trade: stop and "
       "short-close fees are rounded exactly as recorded (P0.5), "
       "and the governor no longer rounds drawdown before judging "
       "(NaN pauses). 2026-12-18: cycle idempotency guard and crash "
       "journal wired in (ciclo_idempotente.py: a cycle under 55 "
       "minutes after the same wallet's last recorded cycle is "
       "refused loudly, touching nothing; each cycle journaled "
       "atomically before any file is touched, so a crash "
       "mid-persistence finishes exactly once; normal cycle proven "
       "equivalent -- two cycles, all 20 wallets, on copies of the "
       "live state, no file difference beyond the cycle marker and "
       "timestamp). 2026-12-18, same day: the three pre-thesis "
       "shadow tapes (funding observations, shadow quality, shadow "
       "book) now read the wallets' own cycle identity "
       "(fitas_idempotentes.py), so a cycle every wallet refuses "
       "observes nothing twice and makes no book request; a normal "
       "full cycle on copies of the live state proved identical "
       "beyond wall-clock stamps, historical tapes counted clean "
       "and untouched; a crash after the tapes and before any "
       "wallet leaves one visible orphan row, the named limit. A "
       "grave hidden defect found the same day is fixed here too: "
       "`ciclo --demo` wrote live state over generated prices, "
       "which would have polluted the running sample -- it is now "
       "refused before any write, a synthetic series in the cycle "
       "is refused as well, tested byte for byte. Limits: funding "
       "still charges a fixed hour per "
       "cycle (real elapsed hours are a next-sample item, never a "
       "mid-sample change); the 55-minute floor assumes "
       "the measured hourly cadence (61.1+ min live) -- a faster "
       "legitimate cadence would need the floor revisited first"),
    _f("S18", "Risk diagnostics and shadow limits",
       "Correlation/beta/volatility/stress over the snapshots; daily "
       "loss limit and kill switch in shadow (records what it would "
       "have done; switching live needs a dated owner decision).",
       "closed",
       "risco_sombra.py (correlation/effective bets, beta, "
       "correlated stress, volatility, capped Kelly diagnostic); "
       "daily-loss and kill-switch shadow recorded every cycle by "
       "sombra_ciclo.py, wallets untouched; switching live needs a "
       "dated owner decision"),
    _f("S19", "New candidate theses, pre-registered",
       "Candidates registered before evaluation, judged against "
       "buy-and-hold/DCA/control net of fees, discarded with numbers "
       "when they fail; no in-place retune.", "closed",
       "teses_torneio.py nine long-only theses, THESES.md; "
       "julgamento_torneio.py re-runs both rulers from each birth on "
       "the committed price tape, net of fees and closing costs, no "
       "verdict before the floor. Their evidence is market time, "
       "not this slice"),
    _f("S20", "Safe cycle push active in the workflow + alerts",
       "Cycle commit survives a concurrent push (fetch/merge/retry, "
       "never force) in the live workflow, and a stalled cycle raises "
       "an actionable alert.", "open",
       "push_estado.sh active since 2026-12-17 and adversarially "
       "fixed 2026-12-18 (SAFE_PUSH.md: the last merge now gets its "
       "push, FETCH_HEAD instead of a refspec assumption, fetch "
       "failures retry with backoff, failed state kept as a run "
       "artifact, 120-minute job timeout; 9 local race tests, "
       "including a concurrent push landing between commit and "
       "push). Push half proved LIVE 2026-12-18: a genuine docs "
       "commit (033042a, no state/, no workflows) was pushed at "
       "15:53:55 UTC into run 50331646124's window, seconds after "
       "its checkout succeeded; the save step succeeded and main "
       "became two-parent merge e7a5e8a (cycle state d55a42e + "
       "033042a), the hour's 15:54:24 UTC row present in "
       "state/evolucao.csv, previous main an ancestor, nothing "
       "forced. The merge exists only on the script's "
       "rejected-push retry path. Those two observations were then "
       "read in full (OPERACAO.md, 2026-12-18): run 50331646124's "
       "log shows the push rejected, origin merged and 'pushed on "
       "retry 1'; the next cycle (run 50343371613) ran on a tree "
       "containing that merge, tests/cycle/save green, state "
       "d113631 -- still in its self-dispatch sleep at reading "
       "time, so its final conclusion is a later reading, not a "
       "claim here. S20 stays open on the alert half: the host "
       "drops most scheduled alerter runs (23:56, 05:57, 13:27 UTC "
       "on 2026-12-17/18); a self-dispatch checker chain with an "
       "issue alert is built (see R12) but its cadence, duplicate "
       "collapse and issue delivery are not yet observed live. "
       "Later 2026-12-18: a manual issue-alert rehearsal was built "
       "separate from the checker chain (ensaio-alerta.yml, "
       "workflow_dispatch only, contents:read + issues:write, "
       "guards refusing an unhealthy live state, a real issue or an "
       "open rehearsal, non-collision dedup tested both ways, closes "
       "in the same run) and NOT dispatched; at the 18:10 UTC "
       "reading the checker was still its single run 50348233141, "
       "in progress, so cadence, collapse and issue delivery remain "
       "unobserved and S20 stays open. "
       "Later 2026-12-18, observed live: three checker checks about "
       "60 minutes apart (17:20, 18:21, 19:21 UTC) and the duplicate "
       "collapse itself -- a scheduled run (50360588558) queued "
       "pending behind the self-dispatch sleep, the finishing run's "
       "log said it was already pending and the sole successor, "
       "dispatching nothing, and that scheduled run then checked "
       "green and took over the chain alone, no duplicate, no false "
       "issue. What remains unobserved is issue delivery to a human "
       "(the rehearsal needs the owner's dated go-ahead); an "
       "adversarial pass the same day also fixed, offline, a forged "
       "same-title issue silencing the switch (bot authorship now "
       "required), a mangled API answer killing the chain, and "
       "unpaginated issue listing. "
       "Rehearsal dispatched 2026-12-18 22:09 UTC on the owner's "
       "dated go-ahead, healthy window proven first (22:04Z cycle "
       "committed, CI green, no open issue): run 50398823181 "
       "succeeded, bannered issue #1 opened and closed in the same "
       "run -- POST plus closure proved, human receipt of the "
       "mention still unconfirmed, so this stays open. "
       "v1.0 is NOT declared while S20 is open"),
    _f("S21", "Denominators, roadmap and version",
       "Closed rulers in code, roadmap current in English and "
       "Portuguese, one consistent version, all test-checked.",
       "closed", "reguas.py/REGUAS.md, ROADMAP.md, ROADMAP.pt-BR.md"),
    _f("S22", "Final acceptance as a user",
       "Hidden rigorous clients run the finished simulator from the "
       "manual only; real flaws fixed and re-verified before v1.0 is "
       "declared.", "closed",
       "clean-clone acceptance 2026-12-17: fresh venv from the manual, "
       "demo, panel, judgement, reconciliation, two synthetic cycles "
       "on a copy of the live state (9 sleeves born, 11 intact, panel "
       "with 20, shadow files), full suite green. Real flaws found "
       "and fixed first: stale five-thesis manual, breakers/shadow "
       "risk built but never called, reconciliation divergence that "
       "halted nothing, missing beta/stress and history-vs-state. "
       "Rehearsal dispatched 2026-12-18 22:09 UTC on the owner's "
       "dated go-ahead, healthy window proven first (22:04Z cycle "
       "committed, CI green, no open issue): run 50398823181 "
       "succeeded, bannered issue #1 opened and closed in the same "
       "run -- POST plus closure proved, human receipt of the "
       "mention still unconfirmed, so this stays open. "
       "v1.0 is NOT declared while S20 is open"),
)

ROBO_PRONTO_PARA_PORTAO = (
    _f("R01", "Reusable decision engine",
       "The paper engine is the robot's engine: same rules, no fork.",
       "closed", "agente.py (S01)"),
    _f("R02", "Order-intent interface",
       "Strategy emits intents (reason, reference price, validity), "
       "never orders; paper and adapter consume the same contract.",
       "open",
       "one contract and a live shadow tape since 2026-12-17; "
       "2026-12-18 the intent-first engine exists behind an OFF "
       "flag (intencao_primeiro.py, INTENT_FIRST.md; the live path "
       "is untouched byte for byte) with measured equivalence: 20 "
       "models x 5 recorded snapshots, 9,000 cycles, 8,297 trades, "
       "0 decisions/fees/cooldowns/funding different, persisted "
       "state identical in 8,862/9,000 and cents apart in the rest "
       "(worst US$ 0.04, live branches that commit unrounded "
       "dollars); the live tape reproduces exactly. NOT closed: "
       "the live cycle still trades directly. Dated decision "
       "2026-12-18: intent-first goes live only at the NEXT "
       "sample, together with the tournament dust rule (a trim "
       "remainder under US$ 25 is deleted unpaid live, never "
       "observed in 9,000 cycles; the new path refuses such a "
       "plan whole) and faithful execution; the live cycle is "
       "never switched mid-P1-sample. R02 therefore stays open "
       "until that sample by dated decision -- it is not waiting "
       "on anyone, and no code round may close it early. Dated "
       "2026-12-18, later the same day: the simulated robot cohort "
       "(ROBOT_COHORT.md) runs the intent-first path in a new, "
       "separate sample beside P1 by the owner's order; the live "
       "cycle still trades directly, so R02 stays OPEN by the same "
       "dated decision -- the cohort is not the switch and not P2 "
       "evidence"),
    _f("R03", "Pre-trade risk",
       "Per-asset/total/direction exposure, max order size, deviation "
       "vs reference price (fat-finger), daily loss limit; numbers "
       "registered, refusals recorded.", "open",
       "paper side derived 2026-12-18 (limites_pre_trade.py, "
       "PRE_TRADE_LIMITS.md): the guard's global 4% cap was a defect "
       "(it refused 3 of the tape's first 7 legal buys, US$ 800/800/"
       "600); per-thesis caps now come from each thesis's frozen "
       "numbers, aggregate direction exposure is checked for the "
       "first time, refusals are recorded, and the shadow tape "
       "judges per model. Still open: the ROBOT's numbers (whether "
       "an 80%-in-one-coin paper envelope may run at all, slippage "
       "tolerance, daily turnover -- never defined -- binding "
       "daily-loss definition) are a P2 pre-registration and an "
       "owner risk decision, not code defaults"),
    _f("R04", "Idempotent order state machine",
       "Sent/partial/filled/rejected/expired persisted; deterministic "
       "client id; restart resumes without duplicating an order.",
       "closed",
       "order_machine.py (deterministic client id, legal states, "
       "unknown survives restart and resolves by query, mock tests)"),
    _f("R05", "Testnet adapter, locked by the gate",
       "Injectable transport (mock in tests), refuses in code while P1 "
       "is not approved, no key, no account, no mainnet path.", "closed",
       "exchange_adapter.py refuses to exist without P1 passed plus "
       "an express dated decision; in-memory mock only, no network "
       "transport ships in this repository"),
    _f("R06", "Offline testnet safety guard",
       "Endpoint allowlist, symbol filters, unsigned payload, "
       "clock-skew and response reconciliation, tested offline.",
       "closed", "testnet.py; tests/test_testnet.py"),
    _f("R07", "Reconciliation wallet x statement",
       "Internal state reconciled against an exchange statement "
       "(mock), divergence halts new orders.", "closed",
       "order_machine.reconcile_with_exchange; integration fix "
       "2026-12-17: a divergence engages the kill switch, opening "
       "orders halt, reduce-only closes still work (tested)"),
    _f("R08", "Secret handling without a real secret",
       "Loader outside the repo, log redaction, signing tested with a "
       "public vector, withdrawal-enabled key refused (mock).", "closed",
       "credential_guard.py (repo paths refused, 0600, redaction, "
       "HMAC public vector, least privilege fail-closed); no real "
       "secret exists"),
    _f("R09", "Rate limits and unknown-state timeouts",
       "429 backoff honouring Retry-After, hard stop on ban, timeout "
       "means unknown -- query by client id, never resend blind.",
       "closed",
       "rede.py wired into data.py (Retry-After is a floor, ban stops "
       "the source; the old code retried a ban) and "
       "exchange_adapter.py/order_machine.py (timeout = unknown, "
       "query by client id, never blind resend)"),
    _f("R10", "Operational kill switch, rehearsed on paper",
       "One flag/file stops new orders and is tested end to end, with "
       "a written rule for who re-arms it and when.", "closed",
       "kill_switch.py (flag file, corrupt = stopped, recorded "
       "engage/release, no automatic re-arm), rehearsed against the "
       "mock; RUNBOOK_TESTNET.md emergency order"),
    _f("R11", "Atomic state and replay",
       "Same criterion as S17; a crash mid-write loses nothing and "
       "replay reproduces the state.", "closed", "shared with S17, same "
       "evidence and same declared limits"),
    _f("R12", "Health, alerts and dead-man's switch",
       "Cycle health structured; silence itself alerts within a "
       "stated bound.", "open",
       "REOPENED 2026-12-18 on live evidence, not hidden: it was "
       "closed 2026-12-17 on a stated bound (hourly checker, within "
       "one interval of the 2.5h/6h thresholds), but the host "
       "scheduler drops most scheduled alerter runs -- observed "
       "23:56, 05:57 and 13:27 UTC on 2026-12-17/18, gaps of about "
       "6-7.5 hours -- so silence does NOT alert within the stated "
       "bound, and no honest bound can be declared from a scheduler "
       "that drops runs without a guarantee. monitoramento.py, "
       "alerta_ciclo.py and the panel's late-cycle reading still "
       "work when they run. 2026-12-18 the checker this project "
       "controls was built (alerta_cadeia.py + alerta-ciclo.yml: "
       "the cycle's self-dispatch chain, concurrency group, "
       "schedule kept only as bootstrap; silence opens one issue "
       "mentioning the owner, because a red bot-triggered run "
       "notifies nobody, escalates once, closes itself on "
       "recovery; declared bound about 3.5h late / 7h dead plus "
       "host runner-allocation delay, which is not guaranteed). "
       "Code and a bound are not an observed alert: R12 closes "
       "only after the chain is seen live keeping cadence across "
       "several self-dispatched runs, a mid-sleep schedule "
       "collapsing to one chain, and the issue reaching a human. "
       "First live reading 2026-12-18 17:26 UTC: checker run "
       "50348233141 checked green before its sleep (the workflow "
       "token's issue READ works live; the write has never been "
       "exercised), no successor, duplicate or issue yet -- six "
       "minutes of chain, cadence/collapse/delivery all still to "
       "observe; the local issue rehearsal was judged to prove the "
       "wrong channel and redesigned in OPERACAO.md, not run. "
       "That redesigned rehearsal is now built (2026-12-18, "
       "ensaio_alerta.py + ensaio-alerta.yml, manual dispatch only, "
       "least permissions, health/real-issue/open-rehearsal guards, "
       "dedup non-collision tested both ways, closes itself in the "
       "same run) and deliberately NOT dispatched -- building it "
       "observes nothing. At 18:10 UTC the checker was still the "
       "single run 50348233141 in progress, no successor yet; the "
       "cycle chain meanwhile kept 61.08-61.70 minute dispatch "
       "intervals (51 observed), which is cycle evidence, not "
       "checker cadence. "
       "Later 2026-12-18, observed live: three checker checks about "
       "60 minutes apart (17:20, 18:21, 19:21 UTC) and the duplicate "
       "collapse itself -- a scheduled run (50360588558) queued "
       "pending behind the self-dispatch sleep, the finishing run's "
       "log said it was already pending and the sole successor, "
       "dispatching nothing, and that scheduled run then checked "
       "green and took over the chain alone, no duplicate, no false "
       "issue. What remains unobserved is issue delivery to a human "
       "(the rehearsal needs the owner's dated go-ahead); an "
       "adversarial pass the same day also fixed, offline, a forged "
       "same-title issue silencing the switch (bot authorship now "
       "required), a mangled API answer killing the chain, and "
       "unpaginated issue listing. "
       "Rehearsal dispatched 2026-12-18 22:09 UTC on the owner's "
       "dated go-ahead, healthy window proven first (22:04Z cycle "
       "committed, CI green, no open issue): run 50398823181 "
       "succeeded, bannered issue #1 opened and closed in the same "
       "run -- POST plus closure proved, human receipt of the "
       "mention still unconfirmed, so this stays open. "
       "R12 stays open on human delivery alone"),
    _f("R13", "Faithful simulated execution",
       "Same criterion as S14, so paper fills stop flattering the "
       "robot.", "closed", "shared with S14, same evidence and limits"),
    _f("R14", "Data circuit breakers",
       "Same criterion as S16, fail-closed before any order path.",
       "closed", "shared with S16: shadow-wired, active mode fail-closed, "
       "activation is a dated decision"),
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
       "account created.", "closed",
       "OPERATIONS_RUNBOOK.md: one small single-purpose cloud VM by "
       "criteria (static IP, NTP, one writer; home PC, serverless, "
       "replicas and the CI scheduler rejected with reasons), deploys "
       "as named test-green commits never inside a cycle window, "
       "encrypted off-box backup design, dead-man's switch and "
       "incident table; paper restore rehearsed twice 2026-12-17 "
       "(36 then 65 state files SHA-256 identical, funding collector "
       "byte-identical). No account, server or provider chosen; the "
       "encrypted-backup drill belongs to the P2 checklist"),
    _f("R19", "End-to-end mock rehearsal, adversarial",
       "Decision -> intent -> risk -> adapter (mock) -> fills -> "
       "reconciliation -> panel, including timeout, rejection, "
       "partial fill and kill switch.", "closed",
       "closed 2026-12-18 as a MOCK rehearsal, limits in the same "
       "sentence (ensaio_mock.py, INTENT_FIRST.md): one chain from a "
       "real strategy decision (seven real US$ 400 buys) through the "
       "mandatory pre-trade check to the panel, with timeout after "
       "executing (learned by query, no double position), timeout "
       "before executing (UNKNOWN, never assumed failed), rejection, "
       "partial fill and a kill switch engaged mid-cycle (opening "
       "refused before send, reduce-only close still fills); "
       "reconciliation clean, the real panel code reads the result. "
       "Against a behaviour mock with explicit rehearsal numbers, "
       "scripted fills and no fee model -- never testnet or market "
       "evidence, and P1 has not passed"),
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
     "'workflow' scope; GRANTED by the owner 2026-12-17 and both "
     "workflows activated that day. What remains is live "
     "verification of the next cycle and alerter run, not a human "
     "act (OPERACAO.md)."),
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
