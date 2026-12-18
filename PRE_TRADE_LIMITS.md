# Pre-trade limits — inventory, paper derivation, and what P2 still owes

2026-12-18, R03 slice. Paper/engineering only: nothing here trades,
holds a key, or changes the running P1 sample. Code:
`src/simulador/limites_pre_trade.py` (pure),
`tests/test_limites_pre_trade.py`; one minimal declared change in
`src/simulador/testnet.py` (the guard context may carry a
model-registered per-coin cap and reserve floor in US$; `None`
keeps the historical defaults byte-for-byte in behaviour).

## 1. The divergence, with the tape's real numbers

The R02 shadow tape at this slice's base held **7 buys in 3 files;
the guard refused 3 of them**, all `per_coin_cap_exceeded`, all
strategy-legal (2026-12-18T00:34Z): US$ 800 LTC and US$ 800 TRX by
`controle_saida_regime_candidato` (registered 8% slice), US$ 600
LTC by `cruzamento_medias` (registered 6% slice). The 4 accepted
buys were US$ 400 default-slice orders. No 12% order had appeared
on the tape yet — `momentum_top5` registers 12% and would have been
refused the same way, as would an 80% `volatilidade_alvo` rebalance,
a 10% `paridade_risco` target, and dip-ladder tranches 2–4.

Root cause: the guard is not a P2 risk judgement that happened to
be tighter than the strategy. Its own docstring says it "enforces
the same hard limits the simulator already lives under
(config.py)", but `config.max_por_moeda_pct` is only the **default**
slice; theses have registered their own sizing since the 8%
candidates and the tournament. It also applied the reserve floor
to initial capital while every non-ruler live model checks 20% of
**current** value — so a fallen wallet's legal buy was refused and
a grown wallet's floor was looser than the strategy's. PORTAO.md
requires P2 to replicate the simulator ("same decisions and
sizes"), so the fix is model-registered caps, not a raised global:
`controle` at US$ 800 is still refused (tested).

**Wiring still owed by the shadow-tape owner:** the tape's guard
call (`intencoes_sombra.veredito_guarda`) does not yet pass the
model, so the live tape will keep recording the old refusal until
it passes `limites_do_modelo(modelo, valor_atual_usd=...)` /
`contexto_guarda(...)`. That file belongs to another front in this
round; the API here is the whole change it needs.

## 2. Inventory of already-registered risk numbers

Line numbers at this slice's base; the code reads the values, never
copies them.

| Number | Value | Source |
|---|---|---|
| Initial capital (per wallet) | US$ 10,000 | `config.py:11` |
| Default per-coin long slice | 4% of initial | `config.py:13` (16%×5 → 8%×10 → 4%×20, 2026-12-11) |
| Stablecoin reserve floor | 20% | `config.py:47`; current value in `agente.py:795`, `teses_torneio.py:337`; initial capital for rulers, `agente.py:486` |
| Max coins | 20 | `config.py:37` |
| Long stop / short stop | −15% / +10% | `config.py:23`, `config.py:54` |
| Short slice, coins, leverage | 8% of initial, BTC/ETH/BNB/SOL, 1x only | `config.py:51-52`; guard refuses leverage ≠ 1 |
| Shorts suspended | funding unverified | `config.py:68` (gate P0.3) |
| Post-stop cooldown | 3 cycles | `config.py:73` |
| Governor | pause buys >10%/24h peak; alert >15%/72h; alert <85% of capital for 5 days | `config.py:79-82`, `governador.py` |
| Daily loss (gate) | 10% | `portao.py:60` (portao-v1, 2026-12-15); guard applies it to initial capital |
| Drawdown / Sharpe floors (P1) | <20% / >0.5 | `portao.py:57-58` — judgement, not pre-trade |
| Shadow risk (NOT adopted) | 6%/24h loss, 18% drawdown kill, re-arm ≥7 days + human decision | `risco_sombra.py:55-58` |
| Fat-finger band / spread cap | 10% / 10% | `execucao_simulada.py:86,88` — declared assumptions |
| Data breakers | 35% jump quarantine, 3% source divergence, 2% depeg | `qualidade_dados.py:53,60` ff. |
| Tournament guards | no buy >7% below last close; US$ 25 dust floor | `teses_torneio.py:71,73` |
| Thesis slices (initial) | regime candidates 8% (`agente.py:184,204,231`); Donchian 8%, médias 6%, RSI 5%, top-5 12%, caixa 3.75%, trailing 6% | `teses_torneio.py:94,106,122,134,180,210` |
| Thesis caps (current) | volatilidade 80% one coin; paridade 10%/coin, 75% invested target | `teses_torneio.py:149,161-162` |
| Dip ladder | 4 tranches × 4% initial, −10% steps, −20% stop | `teses_torneio.py:194-196` |
| Thesis stops | 8–20% per thesis; trailing 12% | `teses_torneio.py` params |
| Rulers | buy-and-hold 4% once; DCA 0.4% of initial/coin/week | `agente.py:458,502,519` |
| Security plan per trade | **16% long / 8% short — stale** | `PLANO_SEGURANCA.md:47`; 5-coin era, never corrected; also an owner daily turnover cap that was never set (`:48`) |

Two findings the inventory forces:

- **No aggregate direction limit was ever registered.** The order
  machine saw one total-exposure scalar; four 8% shorts plus longs
  were bounded only coin by coin. Worse, live cash includes short
  proceeds (`portfolio.abrir_short`), so the reserve check alone
  lets a short-permitting thesis reach 80% of current value **plus**
  up to 32% of initial capital in longs (US$ 11,200 on a US$ 10,000
  base; gross US$ 14,400). That is the strategy's real envelope —
  derived here honestly, flagged as weak, not silently tightened.
- **The DCA ruler has no per-coin cap** (it accumulates 0.4%/week);
  the only derivable bound is the invested envelope. Declared weak.

## 3. Derived paper limits (US$ 10,000 base; code scales)

| Model(s) | Per-coin | Max order | Long | Short | Total |
|---|---|---|---|---|---|
| controle, reversao, so_long, score_baixo, momentum_forte, v3 candidato, buy_and_hold | 400 | 400 | 8,000 | 0 | 8,000 |
| take_profit, entrada_antecipada, tese_antiga | 400 | 800 (short) | 11,200 | 3,200 | 14,400 |
| dca (ruler) | envelope | 40 | 8,000 | 0 | 8,000 |
| 8% candidates, rompimento_donchian | 800 | 800 | 8,000 | 0 | 8,000 |
| cruzamento_medias, tendencia_trailing | 600 | 600 | 8,000 | 0 | 8,000 |
| rsi_reversao | 500 | 500 | 8,000 | 0 | 8,000 |
| momentum_top5 | 1,200 | 1,200 | 8,000 | 0 | 8,000 |
| volatilidade_alvo | 8,000 (80% current) | 8,000 | 8,000 | 0 | 8,000 |
| paridade_risco | 1,000 (10% current) | 1,000 | 8,000 | 0 | 8,000 |
| caixa_inteligente | 375 | 375 | 8,000 | 0 | 8,000 |
| dca_queda | 1,600 (4×400) | 400 | 8,000 | 0 | 8,000 |

Every model: reserve 20% (current; rulers initial), daily loss
US$ 1,000 (portao-v1 10% of initial), fat-finger 10% (borrowed
assumption), leverage 1x, shorts suspended. `checar_paper` composes
guard + order machine + aggregate direction; reduce-only closes are
never trapped; unknown exposure fails closed; an unrecognised
sizing shape gets no limits at all. Refusals: the order manager
already persists `REFUSED_BEFORE_SEND`, the tape records guard
codes, and `registro_do_veredito` gives the pure check the same
serialisable record (model, intent, reasons, limits, sources).

Honest limit: caps check current US$ exposure, so a position that
appreciated past its entry cap can make a later top-up refuse where
the live strategy would trade. The entry envelope is registered; an
appreciation rule is not (below).

## 4. What P2 still owes — no fake defaults

In code as `NUMEROS_DE_P2`: (1) whether the real robot may run the
thesis envelope at all (80% in one coin; longs inflated by short
proceeds) or a tighter owner cap per asset/total/direction;
(2) adverse-slippage tolerance for fills (required by the order
manager, registered nowhere); (3) the daily turnover cap
PLANO_SEGURANCA assigns to the owner and nobody set; (4) the binding
daily-loss definition — portao-v1 10%, guard on initial capital,
governor >10% from the 24h peak, shadow 6%/24h not adopted;
(5) confirmation of the 10% fat-finger band; (6) the appreciation
rule; (7) a dated correction of PLANO_SEGURANCA's stale 16%.

## 5. Judgement on R03

**R03 stays open.** Its criterion — per-asset/total/direction
exposure, max order size, fat-finger deviation, daily loss limit;
numbers registered, refusals recorded — is now met for the
**paper/engineering** envelope of every registered model, with the
4% divergence fixed at the root and direction exposure checked for
the first time. But R03 sits in the robot ruler, and the robot's
numbers are exactly the unregistered ones in section 4: deriving
"80% in one coin is allowed" from a paper thesis is replication,
not a risk decision, and closing R03 on it would smuggle that
decision past the owner. It closes when the P2 pre-registration
(RUNBOOK_TESTNET.md checklist item 1) records the robot's caps,
slippage tolerance, turnover and daily-loss definition in a dated
commit — at which point this module supplies the paper side and the
tape, once wired, supplies refusal evidence.
