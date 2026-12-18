# Architecture

Pure-Python paper-trading simulator, no database and no server.
Files are the record: the hourly cycle persists to `state/`, manual
reports write to `results/`, and everything can be tested offline
with labelled synthetic data. No wallet, key or real money anywhere.

(Rewritten 2026-12-18: the previous version listed 11 of the 53
modules and claimed "no writes outside `results/`", which stopped
being true when the 24/7 agent began persisting `state/`.)

## The models

Twenty live models run the same hourly prices with separate
fictitious US$ 10,000 wallets: `controle` (files directly in
`state/`) plus 19 sleeves in `state/sleeves/<name>/`, each with its
own `estado.json`, `historico.csv` and `evolucao.csv`. The sleeves
are the score theses (`take_profit`, `reversao`,
`entrada_antecipada`, `so_long`, `tese_antiga`, `score_baixo`,
`momentum_forte`, `controle_saida_regime_candidato`), the two rulers
(`buy_and_hold`, `dca`) and nine structurally different tournament
theses (`THESES.md`). They were born on different dates, so their
headline returns are NOT comparable with each other: compare
same-window only, which is what `python3 -m simulador.painel` (all
models, fees, gate clocks) and `python3 -m simulador.julgamento_torneio`
(each tournament thesis against both rulers since its own birth) do.
A separate dated simulated robot cohort (`ROBOT_COHORT.md`,
`state/coorte_robo/`, born live 2026-12-18) runs beside the live
sample, never instead of it.

## Map, by job

- **Rules and money:** `config.py` (capital, fees, limits — fees live
  only here), `scoring.py` (score 0–100), `portfolio.py` (paper
  wallet), `agente.py` (the one cycle engine every model and the
  backtest share), `teses_torneio.py`, `governador.py`.
- **Data in:** `data.py` (Binance public prices, CoinGecko as a
  whole-cycle fallback only, recorded snapshots, labelled synthetic
  series), `funding_liquidado.py`, `dex.py` + `antigolpe.py` (DEX
  lookup and anti-scam filter; manual CLI only, never the cycle).
- **Persistence and safety:** `estado_atomico.py`,
  `ciclo_idempotente.py`, `fitas_idempotentes.py`, `credential_guard.py`,
  `kill_switch.py`, `rede.py`, `alerta_ciclo.py`, `alerta_cadeia.py`,
  `ensaio_alerta.py` (manual alert rehearsal, not dispatched),
  `rotacao_registro.py` (rotation dry-run only).
- **Evidence and gates:** `portao.py`, `evidencia_p1.py`,
  `evidencia_p2.py`, `evidencia_funding.py`, `regime_p1.py`,
  `reguas.py`, `validacao.py`, `metricas.py`, `backtest.py`,
  `julgamento_torneio.py`, `reconciliacao_estado.py`,
  `custos_diagnostico.py`, `qualidade_dados.py`,
  `short_reabertura.py` (offline design; shorts stay suspended).
- **Shadows (record, never block the live sample):**
  `sombra_ciclo.py`, `livro_sombra.py`, `intencoes_sombra.py`,
  `risco_sombra.py`.
- **Robot path, simulated only:** `intencao.py`,
  `intencao_primeiro.py`, `limites_pre_trade.py`,
  `execucao_simulada.py`, `order_machine.py`, `exchange_adapter.py`,
  `mock_exchange.py`, `ensaio_mock.py`, `testnet.py`,
  `monitoramento.py`, `coorte_robo.py`, `coorte_livro.py`.
- **Reading it:** `main.py` (CLI; `--help` lists the subcommands,
  `--version` prints the version), `painel.py`,
  `relatorio_coorte.py`, `relatorio.py`, `relatorio_financeiro.py`,
  `autoavaliacao.py`.

## Flow of one live cycle

1. Real prices for every coin from one source (never mixed, never
   synthetic — `ciclo --demo` is refused before any write).
2. Funding rates and settled-funding ledger; shadow tapes recorded
   fail-open, blocking nothing.
3. `controle` and each sleeve decide and trade fictitiously through
   the same `agente.rodar_ciclo`, persisted journal-first so a crash
   is finished exactly once and a duplicate cycle is refused.
4. The simulated robot cohort runs after the live sample, behind its
   own fail-safe; the self-assessment is rewritten.

## Decisions

- **The record is files in git**, auditable row by row; corrupt or
  non-finite money numbers are refused by name by the readers, never
  printed or silently repaired.
- **One engine:** backtest, live cycle and rulers share
  `agente.rodar_ciclo`, so a backtest measures the thing that runs.
- **Testable offline:** `--demo` is labelled synthetic data; tests
  use mocks and recorded data, never the internet.
- **Pre-registered gates** (`PORTAO.md`) decide what the numbers may
  claim; no model has proved anything yet.
