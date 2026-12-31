"""The simulated robot cohort: a new, separate, dated sample.

2026-12-18, by the owner's dated order of that day: every useful
thesis of the simulator operating simulated through the ROBOT path,
with a future results report (``relatorio_coorte.py``). The
pre-registration is ``ROBOT_COHORT.md``, written before the first
live cycle; this docstring only says what the code does.

Per hourly cycle, AFTER the live P1 sample has decided, traded and
persisted, for each cohort wallet:

    intent-first emission (the real decision code, planning copy)
      -> per intent, in decision order:
           guard projection -> the thesis's own pre-trade limits,
           judged against the REAL book at that instant
           -> faithful simulated execution (real book spread when
              the cycle collected one, modelled impact/latency,
              taker fee only) -> ledger entry or recorded refusal
      -> strategy state only from what filled
      -> cycle reconciliation -> one atomic line on the tape

What this is not, stated so nobody inflates it:

- It is NOT the live switch. ``INTENCAO_PRIMEIRO_ATIVO_NO_VIVO`` and
  ``ATIVO_NO_VIVO`` stay False about the P1 sample; the dated decision
  of 2026-12-18 (intent-first only at the next sample, never
  mid-P1) stands whole, and ruler R02 stays open by that decision.
  This cohort is exactly the door those modules named -- a new
  sample -- running beside P1, not instead of it. The equivalence
  test proves a cycle with and without the cohort leaves identical
  trees outside ``state/coorte_robo/``.
- It is NOT P1 and NOT P2, not testnet, not evidence a thesis works.
  No model has proved anything yet. Fictitious money, simulated
  fills, no key, no account, no network call of its own: it consumes
  the series, funding and top-of-book the cycle already collected.
- The venue is faithful execution, never the R19 mock (infinite
  liquidity, scripted fills, no fee -- right for rehearsing an
  adapter chain, wrong for an economic result).

The roster is one representative per hypothesis, not one per
threshold (ROBOT_COHORT.md): 12 long-only theses plus the
buy-and-hold and DCA rulers INSIDE the cohort, same birth, same
path, same costs -- 14 wallets of US$ 10,000 fictitious each. The
one useful short thesis stays out until verified funding AND a dated
owner decision; cohort v1 refuses a short opening explicitly, even
if the live funding flag ever flips, because opening shorts here
needs this cohort's own dated decision.

Declared fidelity limits, frozen in the manifest at birth: real mid
and spread when the book was collected; depth ``None`` (the thinner
top-of-book side is often a few dollars -- using it as available
depth would fabricate absurd partial fills, so v1 has practically no
partial fill); impact modelled with an assumed 24h volume (the cycle
series carries none); adverse latency drift modelled; no tick/step
grid, no timeout, no queue. A fallback cycle without a book operates
with the declared assumed spread, every fill labelled
``suposto_sem_livro`` and counted in the report. Demo/synthetic data
never runs the cohort, and birth happens only on a primary-source
cycle with a recorded book -- by code, never by hand.
"""
from __future__ import annotations

import copy
import csv
import io
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path

from simulador import agente, coorte_livro
from simulador.config import Config
from simulador.estado_atomico import escrever_json_atomico
from simulador.execucao_simulada import (CondicoesMercado, ExecutorSombra,
                                         FiltrosSimbolo, ParametrosExecucao)
from simulador.governador import avaliar_governador
from simulador.intencao_primeiro import emitir_plano
from simulador.intencoes_sombra import para_testnet
from simulador.kill_switch import KillSwitch
from simulador.limites_pre_trade import checar_paper, limites_do_modelo

# One representative per hypothesis (ROBOT_COHORT.md). Threshold
# duplicates, discarded candidates and rejected ideas stay out;
# running all 20 live models as theses would raise the chance that
# at least one "passes" by luck alone from 46% to 64%.
TESES_COORTE = [
    "controle",
    "reversao",
    "controle_saida_regime_candidato",
    "rompimento_donchian",
    "cruzamento_medias",
    "rsi_reversao",
    "momentum_top5",
    "volatilidade_alvo",
    "paridade_risco",
    "caixa_inteligente",
    "dca_queda",
    "tendencia_trailing",
]
REGUAS_COORTE = ["buy_and_hold", "dca"]   # comparison, never candidates
# NOT run now. Only after verified funding AND a dated owner decision,
# with its own birth and window, never retrofitted into this cohort.
TESE_CONDICIONAL_SHORT = "take_profit"

# Cohort verdict floors, pre-registered 2026-12-18 (ROBOT_COHORT.md).
# The theses' own registered floors are the eligibility floor; where
# the measured frequency allows it, the cohort verdict also asks for
# 30 closed positions. Event theses keep events (a weekly rebalance
# trim is not a closed trade); the dip ladder keeps 6 closes because
# 30 would take years and only pretend rigour. Success, discard and
# the strong/defensive reading live in ROBOT_COHORT.md and are
# applied, never improvised, by relatorio_coorte.py.
CRITERIOS_COORTE = {
    "controle": {"dias_minimos": 30, "fechados_minimos": 30,
                 "drawdown_maximo_pct": 20.0},
    "reversao": {"dias_minimos": 90, "fechados_minimos": 30,
                 "drawdown_maximo_pct": 20.0,
                 "inconclusiva_apos_dias": 180},
    "controle_saida_regime_candidato": {
        "dias_minimos": 30, "fechados_minimos": 30,
        "drawdown_maximo_pct": 20.0, "tambem_bater": "controle"},
    "rompimento_donchian": {"dias_minimos": 30, "fechados_minimos": 30,
                            "drawdown_maximo_pct": 20.0},
    "cruzamento_medias": {"dias_minimos": 30, "fechados_minimos": 30,
                          "drawdown_maximo_pct": 20.0},
    "rsi_reversao": {"dias_minimos": 30, "fechados_minimos": 30,
                     "drawdown_maximo_pct": 15.0},
    "momentum_top5": {"dias_minimos": 60, "fechados_minimos": 30,
                      "drawdown_maximo_pct": 20.0},
    "tendencia_trailing": {"dias_minimos": 30, "fechados_minimos": 30,
                           "drawdown_maximo_pct": 20.0},
    "volatilidade_alvo": {"dias_minimos": 60, "eventos_minimos": 6,
                          "drawdown_maximo_pct": 15.0},
    "paridade_risco": {"dias_minimos": 60, "eventos_minimos": 8,
                       "drawdown_maximo_pct": 25.0},
    "caixa_inteligente": {"dias_minimos": 60, "eventos_minimos": 3,
                          "drawdown_maximo_pct": 15.0},
    "dca_queda": {"dias_minimos": 90, "fechados_minimos": 6,
                  "drawdown_maximo_pct": 20.0},
    "dual_momentum_risco": {
        "dias_minimos": 90, "fechados_minimos": 30,
        "drawdown_maximo_pct": 20.0,
        "exigir_retorno_positivo": True},
}

# Independent sidecar experiment: a new birth and isolated wallets.
# The original 12-thesis cohort and its 2 rulers remain frozen.
TESES_DUAL_MOMENTUM = ["dual_momentum_risco"]
CRITERIOS_DUAL_MOMENTUM = {
    "dual_momentum_risco": dict(CRITERIOS_COORTE["dual_momentum_risco"])
}


_FONTE_PRIMARIA = "binance"      # the cycle's own source label (data.py)
_SPREAD_SUPOSTO = CondicoesMercado(preco_medio=1.0).spread_pct
_VOL_PADRAO = CondicoesMercado(preco_medio=1.0).volatilidade_diaria_pct


def _instante(texto: str) -> datetime:
    momento = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    return momento if momento.tzinfo else momento.replace(
        tzinfo=timezone.utc)


def validar_elenco(nomes) -> None:
    """Fail loud on a wrong id: ``VARIANTES.get`` falls back to
    ``controle`` in silence, so an unvalidated typo would run the
    control thesis under another wallet's name for months."""
    for nome in nomes:
        if nome not in agente.VARIANTES:
            raise ValueError(
                f"cohort thesis {nome!r} is not in agente.VARIANTES; "
                "refusing to let the silent controle fallback run it")
        if agente.VARIANTES[nome].get("permitir_short"):
            raise ValueError(
                f"cohort thesis {nome!r} permits shorts; cohort v1 is "
                "long-only by dated rule (ROBOT_COHORT.md)")


def livro_do_ciclo(caminho: Path, agora: str) -> dict:
    """This cycle's recorded top of book, read from the tape's tail.

    The cycle already collected it (one keyless request, gaps as
    rows); the cohort makes no network call of its own and never
    scans years of tape for one cycle (SPEED.md). Returns
    ``{moeda: {mid, spread_pct}}`` for usable rows only.
    """
    caminho = Path(caminho)
    if not caminho.exists() or caminho.stat().st_size == 0:
        return {}
    with caminho.open("rb") as f:
        cabecalho = f.readline().decode("utf-8", errors="ignore")
        tamanho = caminho.stat().st_size
        if tamanho > 256 * 1024:
            f.seek(tamanho - 256 * 1024)
            f.readline()                 # drop the half line
        cauda = f.read().decode("utf-8", errors="ignore")
    livro = {}
    for linha in csv.DictReader(io.StringIO(cabecalho + cauda)):
        if linha.get("quando") != agora or linha.get("estado") != "ok":
            continue
        try:
            mid = float(linha["mid"])
            spread = float(linha["spread_pct"])
        except (KeyError, TypeError, ValueError):
            continue
        if math.isfinite(mid) and mid > 0 and math.isfinite(spread) \
                and spread >= 0:
            moeda = linha.get("moeda")
            if not moeda:
                continue
            # A duplicated coin in the same cycle is ambiguous, never
            # "the last row wins": the collector already refuses a
            # duplicated symbol in one answer, but a duplicated TAPE
            # row still replaced the real mid here (measured
            # 2026-12-18: 100 then 50, the cohort traded at 50).
            # The coin falls back to the declared assumed spread,
            # labelled, like any missing book.
            livro[moeda] = None if moeda in livro else {
                "mid": mid, "spread_pct": spread}
    return {m: v for m, v in livro.items() if v is not None}


def volatilidade_diaria(serie) -> tuple[float, str]:
    """Measured from the series' own closed closes, or the declared
    default, labelled. Deterministic; the open day never enters."""
    precos = [p for p in serie.precos[-31:]
              if isinstance(p, (int, float)) and math.isfinite(p) and p > 0]
    retornos = [b / a - 1.0 for a, b in zip(precos, precos[1:], strict=False)]
    if len(retornos) >= 10:
        vol = statistics.pstdev(retornos)
        if math.isfinite(vol) and vol > 0:
            return vol, "medida_dos_fechamentos"
    return _VOL_PADRAO, "padrao_declarado"


def _condicoes(serie, livro: dict) -> tuple[CondicoesMercado, str, str]:
    vol, fonte_vol = volatilidade_diaria(serie)
    linha = livro.get(serie.moeda)
    if linha:
        mid, spread, fonte = linha["mid"], linha["spread_pct"], "livro_real"
    else:
        mid, spread, fonte = (serie.preco_execucao, _SPREAD_SUPOSTO,
                              "suposto_sem_livro")
    # Depth None and the declared assumed 24h volume, on purpose:
    # see the module docstring. Latency and the rest are the frozen
    # CondicoesMercado defaults the manifest records.
    return (CondicoesMercado(preco_medio=mid, spread_pct=spread,
                             volatilidade_diaria_pct=vol),
            fonte, fonte_vol)


def _manifesto(
    agora: str,
    config: Config,
    teses=None,
    reguas=None,
    criterios=None,
    pre_registro=None,
    universo_comparacoes=None,
) -> dict:
    teses = list(TESES_COORTE if teses is None else teses)
    reguas = list(REGUAS_COORTE if reguas is None else reguas)
    criterios = dict(CRITERIOS_COORTE if criterios is None else criterios)
    elenco = teses + reguas
    return {
        "nascimento": agora,
        "rotulo": ("dinheiro ficticio; execucao simulada; nenhum fill "
                   "e real; nenhuma tese provada"),
        "teses": teses, "reguas": reguas,
        "versoes": {n: agente.VARIANTES[n]["versao"] for n in elenco},
        "criterios": criterios,
        "universo_comparacoes": (
            len(teses) if universo_comparacoes is None
            else universo_comparacoes),
        "capital_por_carteira_usd": config.capital_inicial,
        "tese_condicional_short": {
            "id": TESE_CONDICIONAL_SHORT,
            "regra": ("so apos funding verificado E decisao datada do "
                      "autor, com nascimento e janela proprios")},
        "execucao": {
            "parametros": vars(ParametrosExecucao()),
            "filtros": vars(FiltrosSimbolo()),
            "profundidade_usd": None,
            "volume_24h_usd": CondicoesMercado(
                preco_medio=1.0).volume_24h_usd,
            "spread_suposto_pct": _SPREAD_SUPOSTO,
            "taxa_taker_spot_pct": config.taxa_spot_pct,
            "reserva_minima_pct": config.reserva_minima_stablecoin_pct,
            "funding_verificado": config.funding_verificado,
            "regras": [
                "shorts recusados na coorte v1, mesmo se o vivo mudar",
                "profundidade None: praticamente sem fill parcial",
                "impacto com volume 24h suposto declarado",
                "fallback sem livro: spread suposto rotulado por fill",
                "fechamento por quantidade exata; abertura nunca "
                "debita acima do comprometido",
                "timeout simulado desligado: sem venue para consultar, "
                "seria teatro",
                "versao de tese derivada para aquela tese, nomeada",
            ],
        },
        "pre_registro": (
            pre_registro or
            "ROBOT_COHORT.md (2026-12-18, antes do 1o ciclo)"),
    }


def _perda_hoje(linhas: list, agora: str, valor_inicio: float) -> float:
    """First committed value of this UTC day minus now, floored at 0.

    The first point is the end of the day's first cycle -- an
    approximation, declared; with no point today the loss is 0,
    declared by the same rule, never invented from another day.
    """
    dia = _instante(agora).date()
    for linha in linhas:
        if _instante(linha["chave"]).date() == dia:
            return max(float(linha["valor_total_usd"]) - valor_inicio, 0.0)
    return 0.0


def _exposicao(carteira, precos: dict) -> float:
    return sum(pos["qtd"] * precos.get(moeda, pos["preco_medio"])
               for moeda, pos in carteira.posicoes.items()
               if pos["qtd"] > 0)


def _rodar_tese(nome, series, config, agora, funding_rates,
                funding_fontes, pasta: Path, livro: dict, kill,
                versao_registrada: str) -> dict:
    versao = agente.VARIANTES[nome]["versao"]
    if versao != versao_registrada:
        return {"tese": nome, "estado": "parada",
                "motivo": (f"versao derivada: manifesto "
                           f"{versao_registrada}, codigo {versao}; tese "
                           "nova e coorte nova, nunca edicao sob a "
                           "mesma carteira")}
    linhas, notas = coorte_livro.ler_cauda_ciclos(
        pasta / "ciclos.jsonl", tese=nome)
    if any(l["chave"] == agora for l in linhas):
        return {"tese": nome, "estado": "ja_gravado",
                "motivo": "chave do ciclo ja na fita; nada reexecutado"}
    ultima = linhas[-1] if linhas else None
    if ultima is not None:
        # The live guard's own identity rule (ciclo_idempotente.py,
        # landed the same day): agora is fresh per invocation and the
        # chain drifts ~61 minutes, so a cycle starting under the
        # minimum interval after this wallet's last one is the same
        # hourly cycle arriving twice. Without this, a duplicate the
        # live wallets refuse would still advance the cohort's DCA
        # clock and cooldowns.
        from simulador.ciclo_idempotente import (INTERVALO_MINIMO_MINUTOS,
                                                 mensagem_ciclo_futuro)
        decorridos = (_instante(agora) - _instante(ultima["chave"])
                      ).total_seconds() / 60
        if decorridos < INTERVALO_MINIMO_MINUTOS:
            # A last line in the future is not a duplicate (named
            # queue 2026-12-18): the base said "ciclo duplicado:
            # -1440.0 min" and returned ja_gravado, which
            # rodar_coorte drops -- a wallet stopped until time
            # catches up was invisible, under words that were not
            # true. Same predicate, same refusal, nothing written;
            # parada reaches problemas, and the words are the live
            # guard's own, with this tape as the witness. Whether a
            # wallet may ever be freed early is a dated decision.
            futuro = mensagem_ciclo_futuro(
                agora, _instante(ultima["chave"]),
                "the last cycle is the last line of this thesis's "
                "cohort tape (ciclos.jsonl), so check that tape",
                ressalva=" (an exact cycle key already on the tape "
                         "stays a named no-op)")
            if futuro is not None:
                return {"tese": nome, "estado": "parada",
                        "motivo": futuro}
            return {"tese": nome, "estado": "ja_gravado",
                    "motivo": (f"ciclo duplicado: {decorridos:.1f} min "
                               f"desde o ultimo, abaixo do minimo de "
                               f"{INTERVALO_MINIMO_MINUTOS} do guarda "
                               "vivo; nada reexecutado")}
    # Per-wallet counter, like the live sleeves: normally identical
    # across the cohort, and a thesis that crashed one cycle resumes
    # its own weekly cadence instead of silently skipping its birth
    # rebalance. Gaps stay visible as missing cycle keys.
    ciclo = (ultima["ciclo"] + 1) if ultima else 1
    carteira = coorte_livro.carteira_da_linha(ultima, config)
    caixa_antes = carteira.caixa_usd
    posicoes_antes = copy.deepcopy(carteira.posicoes)
    cooldowns_antes = dict(carteira.cooldowns)
    precos = {s.moeda: s.preco_execucao for s in series
              if s.preco_execucao is not None}
    por_moeda = {s.moeda: s for s in series}
    valor_inicio = carteira.valor_total(precos)
    # Rulers are exempt by design (pausing a benchmark corrupts the
    # comparison); the live code ignores the verdict for them, and
    # the tape should not claim a pause that never applied.
    governador = ({"pausar_compras": False, "alertas": []}
                  if agente.VARIANTES[nome].get("modo") else
                  avaliar_governador(
                      [(_instante(l["chave"]), float(l["valor_total_usd"]))
                       for l in linhas],
                      valor_inicio, _instante(agora), config))
    plano = emitir_plano(series, carteira, config, agora=agora,
                         variante=nome, ciclo=ciclo,
                         funding_rates=funding_rates,
                         funding_fontes=funding_fontes,
                         governador=governador)
    limites = limites_do_modelo(
        nome, config=config,
        valor_atual_usd=valor_inicio if valor_inicio > 0 else None)
    perda = _perda_hoje(linhas, agora, valor_inicio)
    executor = ExecutorSombra(config=config)
    eventos, preenchidas, recusadas = [], set(), set()
    for divergencia in plano.divergencias:
        eventos.append(coorte_livro.recusa(
            "plano", None, [f"plano_nao_reconcilia: {divergencia['nota']}"],
            moeda=divergencia["moeda"]))
        recusadas.add(divergencia["moeda"])
    for tipo, item, evidencia in plano.eventos:
        if tipo == "funding":
            eventos.append(coorte_livro.recusa(
                "coorte", None,
                ["funding sem short aberto nao existe na coorte v1; "
                 "nada foi cobrado nem creditado"],
                moeda=item.get("moeda", "")))
            continue
        intencao = item
        moeda = intencao.moeda
        if evidencia.get("equivalencia") != "ok":
            # One non-reconciling intent (the tournament dust trim)
            # refuses ITSELF, never the stop beside it. The dust is
            # neither paid nor invented: the position stays open and
            # the thesis decides again next cycle.
            eventos.append(coorte_livro.recusa(
                "plano", intencao,
                [f"plano_nao_reconcilia: "
                 f"{evidencia.get('nota') or 'dolares nao reconciliam'}"]))
            recusadas.add(moeda)
            continue
        if intencao.tipo == "short" or (not intencao.reduzir_apenas
                                        and intencao.lado == "vender"):
            eventos.append(coorte_livro.recusa(
                "coorte", intencao,
                ["shorts_suspensos_coorte_v1: the cohort opens no "
                 "short without its own dated decision, whatever the "
                 "live funding flag says"]))
            recusadas.add(moeda)
            continue
        serie = por_moeda.get(moeda)
        if serie is None or serie.preco_execucao is None:
            eventos.append(coorte_livro.recusa(
                "coorte", intencao,
                ["sem_serie_no_ciclo: no price this cycle, none invented"]))
            recusadas.add(moeda)
            continue
        mercado, fonte_spread, fonte_vol = _condicoes(serie, livro)
        try:
            projetada = para_testnet(intencao, agora=agora)
        except ValueError as erro:
            eventos.append(coorte_livro.recusa("projecao", intencao,
                                               [str(erro)]))
            recusadas.add(moeda)
            continue
        pos = carteira.posicoes.get(moeda)
        veredito = checar_paper(
            limites, projetada, caixa_usd=carteira.caixa_usd,
            preco_decisao_usd=intencao.preco_referencia,
            preco_mid_usd=mercado.preco_medio,
            exposicao_long_usd=_exposicao(carteira, precos),
            exposicao_short_usd=0.0,
            # Same basis as the intent's notional (reference price,
            # cents): valued any other way, a full close rounded up
            # by half a cent would be refused for exceeding itself.
            posicao_existente_usd=(round(abs(pos["qtd"])
                                         * intencao.preco_referencia, 2)
                                   if pos else 0.0),
            perda_hoje_usd=perda, kill_switch=kill)
        if not veredito.ok:
            eventos.append(coorte_livro.recusa(
                "limites", intencao, list(veredito.reasons)))
            recusadas.add(moeda)
            continue
        evento = coorte_livro.submeter_e_lancar(
            carteira, config, intencao, mercado, executor,
            fonte_spread=fonte_spread, fonte_volatilidade=fonte_vol)
        if veredito.warnings:
            evento["avisos_limites"] = list(veredito.warnings)
        eventos.append(evento)
        (preenchidas if evento["tipo"] == "fill" else recusadas).add(moeda)
    coorte_livro.aplicar_estado_estrategia(
        carteira, plano, preenchidas=preenchidas, recusadas=recusadas,
        cooldowns_antes=cooldowns_antes)
    coorte_livro.reconciliar_ciclo(
        caixa_antes=caixa_antes, posicoes_antes=posicoes_antes,
        carteira=carteira, eventos=eventos)
    fills = [e for e in eventos if e["tipo"] == "fill"]
    fontes = {s.fonte for s in series}
    linha = {
        "chave": agora, "ciclo": ciclo, "tese": nome, "versao": versao,
        "fonte_precos": fontes.pop() if len(fontes) == 1 else sorted(fontes),
        "livro": ("ok" if len(livro) >= len(series) else
                  "lacunas" if livro else "ausente"),
        "valor_inicio_usd": valor_inicio,
        "governador": {"pausa_compras": governador["pausar_compras"],
                       "alertas": governador["alertas"]},
        "eventos": eventos,
        "carteira_depois": {"caixa_usd": carteira.caixa_usd,
                            "posicoes": carteira.posicoes,
                            "cooldowns": carteira.cooldowns},
        "valor_total_usd": carteira.valor_total(precos),
        "caixa_usd": carteira.caixa_usd,
        "exposicao_long_usd": round(_exposicao(carteira, precos), 2),
        "taxas_acumuladas_usd": round(
            (ultima["taxas_acumuladas_usd"] if ultima else 0.0)
            + sum(e["taxa_usd"] for e in fills), 2),
        "trades_total": (ultima["trades_total"] if ultima else 0) + len(fills),
        "moedas_sem_preco": sorted(m for m in carteira.posicoes
                                   if m not in precos),
        # Compact valuation tape for the held coins only -- what the
        # report's closing-fee estimate needs, without writing the
        # whole market into every wallet every hour.
        "valoracao": {
            m: [precos.get(m), (livro.get(m) or {}).get("spread_pct"),
                "livro_real" if m in livro else "suposto_sem_livro"]
            for m in sorted(carteira.posicoes)},
        "simulado": True,
    }
    if notas:
        linha["notas"] = notas
    coorte_livro.cometer_ciclo(pasta, linha)
    return {"tese": nome, "estado": "gravado", "ciclo": ciclo,
            "fills": len(fills),
            "recusas": len(eventos) - len(fills),
            "valor_total_usd": linha["valor_total_usd"]}


def rodar_coorte(
    series,
    config: Config,
    agora: str,
    funding_rates=None,
    funding_fontes=None,
    state_dir: Path = Path("state"),
    coorte_nome: str = "coorte_robo",
    teses=None,
    reguas=None,
    criterios=None,
    pre_registro=None,
    universo_comparacoes=None,
) -> dict:
    """One isolated cohort cycle. Each named cohort has its own immutable
    manifest, wallets and clock. The default path remains ROBOT_COHORT v1.
    """
    state_dir = Path(state_dir)
    if (not isinstance(coorte_nome, str) or not coorte_nome.startswith("coorte_")
            or Path(coorte_nome).name != coorte_nome
            or "/" in coorte_nome or "\\" in coorte_nome):
        return {"estado": "recusado",
                "motivo": "invalid cohort directory name; expected one coorte_* name"}
    pasta = state_dir / coorte_nome
    if coorte_nome == "coorte_dual_momentum":
        preset = {
            "teses": TESES_DUAL_MOMENTUM,
            "reguas": REGUAS_COORTE,
            "criterios": CRITERIOS_DUAL_MOMENTUM,
            "pre_registro": (
                "DUAL_MOMENTUM_EXPERIMENT.md "
                "(2026-12-31, frozen before first cycle)"),
            "universo_comparacoes": 13,
        }
        supplied = {
            "teses": teses, "reguas": reguas, "criterios": criterios,
            "pre_registro": pre_registro,
            "universo_comparacoes": universo_comparacoes,
        }
        for campo, solicitado in supplied.items():
            if solicitado is not None and solicitado != preset[campo]:
                return {
                    "estado": "recusado",
                    "motivo": (
                        f"requested {campo} differs from the frozen "
                        "cohort manifest / dual-momentum pre-registration"),
                }
        teses, reguas = preset["teses"], preset["reguas"]
        criterios = preset["criterios"]
        pre_registro = preset["pre_registro"]
        universo_comparacoes = preset["universo_comparacoes"]
    if not series:
        return {"estado": "sem_series", "motivo": "nenhum preco no ciclo"}
    if any(s.fonte == "sintetico" for s in series):
        return {"estado": "recusado",
                "motivo": ("dados sinteticos/demo nunca rodam a coorte; "
                           "uma demonstracao nao faz a amostra nascer")}
    livro = livro_do_ciclo(state_dir / "livro_sombra.csv", agora)
    manifesto_path = pasta / "manifesto.json"
    if manifesto_path.exists():
        manifesto = json.loads(manifesto_path.read_text(encoding="utf-8"))
        pedidos = (
            ("teses", teses, manifesto.get("teses")),
            ("reguas", reguas, manifesto.get("reguas")),
            ("criterios", criterios, manifesto.get("criterios")),
            ("pre_registro", pre_registro, manifesto.get("pre_registro")),
            ("universo_comparacoes", universo_comparacoes,
             manifesto.get("universo_comparacoes")),
        )
        for campo, solicitado, congelado in pedidos:
            if solicitado is not None and solicitado != congelado:
                return {
                    "estado": "recusado",
                    "motivo": (
                        f"requested {campo} differs from frozen cohort manifest; "
                        "a changed strategy/criterion needs a new cohort and clock"),
                }
    else:
        if {s.fonte for s in series} != {_FONTE_PRIMARIA} or not livro:
            return {"estado": "ainda_nao_nascida",
                    "motivo": ("o nascimento exige um ciclo da fonte "
                               "primaria com livro gravado; este ciclo "
                               "nao e um deles e nada foi inventado")}
        _teses = list(TESES_COORTE if teses is None else teses)
        _reguas = list(REGUAS_COORTE if reguas is None else reguas)
        validar_elenco(_teses + _reguas)
        manifesto = _manifesto(
            agora, config, teses=_teses, reguas=_reguas,
            criterios=criterios, pre_registro=pre_registro,
            universo_comparacoes=universo_comparacoes)
        pasta.mkdir(parents=True, exist_ok=True)
        escrever_json_atomico(manifesto_path, manifesto, backups=0)
    kill = KillSwitch(path=pasta / "KILL")
    resultados = []
    for nome in manifesto["teses"] + manifesto["reguas"]:
        try:
            if nome not in agente.VARIANTES:
                raise ValueError(
                    f"{nome!r} left agente.VARIANTES; the silent "
                    "controle fallback must never run this wallet")
            resultados.append(_rodar_tese(
                nome, series, config, agora, funding_rates,
                funding_fontes, pasta / nome, livro, kill,
                manifesto["versoes"][nome]))
        except Exception as erro:  # noqa: BLE001 -- one thesis, not the cohort
            resultados.append({
                "tese": nome, "estado": "falhou",
                "motivo": f"{type(erro).__name__}: {erro}"})
    return {
        "estado": "rodado", "coorte": coorte_nome,
        "nascimento": manifesto["nascimento"],
        "gravadas": sum(r["estado"] == "gravado" for r in resultados),
        "fills": sum(r.get("fills", 0) for r in resultados),
        "recusas": sum(r.get("recusas", 0) for r in resultados),
        "problemas": [r for r in resultados
                      if r["estado"] in ("falhou", "parada")],
        "simulado": True,
    }
