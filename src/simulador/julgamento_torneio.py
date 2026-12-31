"""Tournament judgement collector: same-window rulers from each birth.

THESES.md registered the gap this module closes (2026-12-17): the live
buy-and-hold and DCA wallets were born before the nine tournament
sleeves, so their headline returns are NOT the comparison a thesis
promised to beat. Comparing a 30-day-old thesis with a ruler that
bought earlier, at other prices and with drifted weights, would judge
the calendar, not the hypothesis.

How the same-window rulers are computed, without inventing data:

- The committed record already contains a price tape. The ruler
  sleeves write one history row per coin per cycle (buy or "parado"),
  each with that cycle's execution price and its recorded source.
  `fita_de_precos` merges the buy-and-hold and DCA histories and
  raises if the two ever disagree about a price at the same instant:
  corrupt evidence must fail loudly, never average itself away.
- For each tournament sleeve, both rulers are RE-RUN through the same
  decision code as the live cycle (`agente.rodar_ciclo`, variants
  ``buy_and_hold`` / ``dca``) on the tape cycles from that sleeve's
  birth row to its latest recorded cycle, starting from the same
  fictional capital, with the same fees and reserve. Cycle numbering
  restarts at 1 at the birth, exactly as a ruler born that cycle
  would have numbered its cycles (so DCA buys on cycles 1, 169, ...
  of the window). There is no second implementation of the rulers.
- Within one judgement, theses whose window is exactly the same
  share one replay per ruler mode instead of re-running the engine
  per thesis (SPEED.md priced the product term: about 6.6 s of CPU
  by construction for nine theses over an hourly year, and the nine
  live sleeves were in fact born in the same cycle). The sharing key
  is everything that determines the replay -- the tape object
  itself, the mode, the exact window, every config field and the
  ruler's engine parameters, snapshotted at call time because all
  of them are mutable -- and each thesis receives its own copy, so
  no mutation can leak from one thesis into another. Nothing is
  persisted and nothing survives the judgement: a new judgement
  re-reads the tape and replays from the record again. The replay
  itself, the criteria, the floors and every judged number are
  untouched; a thesis judged alone, without the shared cache, takes
  exactly the path it always did.
- Thesis and rulers are all read NET: every fee already paid is inside
  the wallet value, and the hypothetical closing fee on open
  positions (last recorded price at or before the window end) is
  subtracted from all three. A position with no recorded price makes
  the net value ``None`` -- never zero, never a guessed price.

Judgement discipline (the pre-registered criteria in
``teses_torneio.VARIANTES_TORNEIO``, read from code, not prose):

- No verdict before the floor. Until a sleeve reaches its minimum
  live days AND its sample floor, the numbers are diagnostics and the
  verdict is ``sem_veredito`` -- there is no winner, no loser and no
  ranking that means anything.
- After the floor the only positive verdict is
  ``elegivel_para_consideracao``: beating BOTH same-window rulers net
  of fees and closing costs, with maximum drawdown at or below the
  registered cap. Eligibility is not a swap, not gate P1 and never
  real money (PORTAO.md still governs everything beyond paper).
  Failing any leg after the floor is ``nao_elegivel_apos_o_piso``:
  discarded by its own criterion, not retuned under the same version.
- Sample counting is honest about what a row is. A closed position is
  reconstructed from quantities (a rebalance trim that leaves a real
  position behind is not a closed trade; dust below the engine's
  minimum trade size closes it, as the engine itself does). Event
  floors count cycles that actually traded for the weekly theses, and
  direction runs for the regime switch (a basket bought over several
  cycles is one flip, not several).
- Twenty models compared at once will produce a lucky one by chance.
  The output carries how many theses were judged, so a margin is read
  with the multiple-comparison warning attached, not alone.
- If the birth instant is not on the price tape, the window cannot be
  exact: diagnostics are still shown, eligibility is refused
  (``indisponivel``). A sleeve that has not been born yet is reported
  as such, never as zero.

Read-only, no network:

    PYTHONPATH=src python -m simulador.julgamento_torneio [--state state] [--json]

Paper trading only. Nothing here is a forecast or a promise of profit.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import math
import sys
from dataclasses import fields, is_dataclass
from datetime import datetime
from pathlib import Path

from simulador import __version__
from simulador.config import DEFAULT_CONFIG, Config
from simulador.data import SeriePrecos
from simulador.portfolio import Carteira
from simulador.teses_torneio import TRADE_MINIMO_USD, VARIANTES_TORNEIO

_MARCA_NASCIMENTO = "sleeve born:"
_ACOES_SEM_PRECO_ATUAL = ("funding", "funding_correcao", "alerta")


def _ler_csv(caminho: Path) -> list[dict]:
    if not caminho.exists():
        return []
    with caminho.open(newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r.get("quando")]


def _quando(texto: str) -> datetime:
    quando = datetime.fromisoformat(texto)
    if quando.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {texto!r}")
    return quando


def _finito(valor, campo="value"):
    """Finite float from a record, else ValueError. float("nan") and
    float("inf") parse happily; an infinite final wallet used to beat
    both rulers with drawdown 0 (2026-12-18 hunt)."""
    if isinstance(valor, bool):
        raise ValueError(f"corrupt {campo}: {valor!r}")
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        raise ValueError(f"corrupt {campo}: {valor!r}") from None
    if not math.isfinite(numero):
        raise ValueError(f"non-finite {campo}: {valor!r}")
    return numero


def fita_de_precos(state_dir: Path = Path("state")) -> list[tuple[datetime, dict]]:
    """The committed price tape: [(instant, {coin: price})], in order.

    Merged from the two ruler histories, which record every coin every
    cycle. Funding/alert rows are excluded (their prices are
    historical settlements, not that cycle's price). A disagreement
    between the two histories raises: one of them is corrupt and no
    judgement may be built on a coin flip.
    """
    por_instante: dict[datetime, dict] = {}
    for regua in ("buy_and_hold", "dca"):
        for r in _ler_csv(state_dir / "sleeves" / regua / "historico.csv"):
            if r.get("acao") in _ACOES_SEM_PRECO_ATUAL or not r.get("moeda"):
                continue
            preco = _finito(r.get("preco") or 0.0, "price tape preco")
            if preco <= 0:
                continue
            instante = _quando(r["quando"])
            precos = por_instante.setdefault(instante, {})
            anterior = precos.get(r["moeda"])
            if anterior is not None and abs(anterior - preco) > 1e-9:
                raise ValueError(
                    f"price tape conflict at {r['quando']} for "
                    f"{r['moeda']}: {anterior} x {preco} in the ruler "
                    "histories; refusing to judge on corrupt evidence")
            precos[r["moeda"]] = preco
    return sorted(por_instante.items())


def _ultimos_precos(fita, fim: datetime) -> dict:
    """Last recorded price per coin at or before `fim`."""
    precos = {}
    for instante, do_ciclo in fita:
        if instante > fim:
            break
        precos.update(do_ciclo)
    return precos


def _valor_liquido(caixa: float, posicoes: dict, precos: dict,
                   config: Config, valor_marcado: float | None = None):
    """(net value, closing fee, coins without a price).

    Net = marked value minus the hypothetical closing fee on every
    open long position. `valor_marcado` is the wallet's own recorded
    value when one exists (the thesis); rulers are marked here from
    cash + positions at the same prices.
    """
    fechamento, sem_preco, posicoes_usd = 0.0, [], 0.0
    for moeda, pos in posicoes.items():
        qtd = _finito(pos.get("qtd", 0.0), "position qtd")
        if not qtd:
            continue
        if moeda not in precos:
            sem_preco.append(moeda)
            continue
        bruto = abs(qtd) * precos[moeda]
        posicoes_usd += qtd * precos[moeda]
        fechamento += config.custo_trade(bruto)
    if sem_preco:
        return None, None, sorted(sem_preco)
    marcado = (valor_marcado if valor_marcado is not None
               else caixa + posicoes_usd)
    return round(marcado - fechamento, 2), round(fechamento, 2), []


def recomputar_regua(modo: str, fita, inicio: datetime, fim: datetime,
                     config: Config = DEFAULT_CONFIG) -> dict:
    """Re-run one ruler through the live engine over [inicio, fim].

    Same code, same fees, same reserve as the live ruler sleeve; only
    the birth instant differs. Coins are fed in sorted order so the
    replay is deterministic (the live fetch order is not recorded;
    with 20 coins at the 4% cap the reserve floor binds identically
    in any order, and a coin missing from a cycle is simply bought
    when it reappears, as the engine does live).
    """
    from simulador.agente import rodar_ciclo  # one engine, no fork

    janela = [(t, p) for t, p in fita if inicio <= t <= fim]
    carteira = Carteira(config)
    taxas = 0.0
    for numero, (instante, precos) in enumerate(janela, start=1):
        series = [SeriePrecos(moeda=m, precos=[precos[m]],
                              fonte="fita_registrada",
                              preco_atual=precos[m])
                  for m in sorted(precos)]
        decisoes = rodar_ciclo(series, carteira, config,
                               agora=instante.isoformat(),
                               variante=modo, ciclo=numero)
        taxas += sum(float(d.get("taxas_usd") or 0.0) for d in decisoes)
    precos_finais = _ultimos_precos(fita, fim)
    liquido, fechamento, sem_preco = _valor_liquido(
        carteira.caixa_usd, carteira.posicoes, precos_finais, config)
    return {
        "modo": modo,
        "ciclos_na_janela": len(janela),
        "primeiro_ciclo": janela[0][0].isoformat() if janela else None,
        "ultimo_ciclo": janela[-1][0].isoformat() if janela else None,
        "valor_liquido_usd": liquido,
        "retorno_liquido_pct": (round(100.0 * (liquido / config.capital_inicial - 1), 2)
                                if liquido is not None else None),
        "taxas_pagas_usd": round(taxas, 2),
        "taxa_fechamento_usd": fechamento,
        "posicoes": len(carteira.posicoes),
        "sem_preco": sem_preco,
    }


def _congelar(valor):
    """A hashable snapshot of a mutable value, else TypeError."""
    if isinstance(valor, dict):
        return tuple(sorted((k, _congelar(v)) for k, v in valor.items()))
    if isinstance(valor, (list, tuple)):
        return tuple(_congelar(v) for v in valor)
    if isinstance(valor, (set, frozenset)):
        return frozenset(_congelar(v) for v in valor)
    hash(valor)  # anything else must already be hashable
    return valor


def _chave_regua(modo: str, fita, inicio: datetime, fim: datetime,
                 config: Config):
    """Everything that determines one ruler replay, or None.

    The tape enters by identity (the caller keeps a strong reference
    beside the result, so the id can never be recycled under a live
    cache, and the tape is read-only for the length of a judgement:
    nothing in this module mutates it). Hashing the tape's contents
    would cost what the sharing saves. The rest is snapshotted by
    value at call time because all of it is mutable: `Config` is not
    a frozen dataclass (capital, fees, reserve, caps all live
    there), and the engine reads its ruler parameters from the
    module-level `agente.VARIANTES` plus the two DCA constants. If
    any of it cannot be frozen, there is no key and no sharing --
    the replay simply runs, as it always did.
    """
    try:
        from simulador import agente

        if not is_dataclass(config):
            return None
        params = agente.VARIANTES.get(modo, agente.VARIANTES["controle"])
        chave = (
            id(fita), modo, inicio, fim,
            tuple((campo.name, _congelar(getattr(config, campo.name)))
                  for campo in fields(config)),
            # The class and the instance dict too (0.7.12 hidden
            # clients): a Config subclass overriding custo_trade, or
            # one instance with custo_trade assigned, has identical
            # fields and different fees -- it was served the plain
            # config's cached ruler, fees and all.  An unfreezable
            # extra simply means no key and no sharing.
            type(config), _congelar(vars(config)),
            _congelar(params),
            agente.DCA_CICLOS_ENTRE_COMPRAS, agente.DCA_PCT_POR_MOEDA,
        )
        hash(chave)
        return chave
    except (TypeError, ValueError, KeyError, AttributeError):
        return None


def _regua_da_janela(modo: str, fita, inicio: datetime, fim: datetime,
                     config: Config, compartilhadas: dict | None) -> dict:
    """One ruler over one window, replayed once per distinct window.

    `compartilhadas` is the cache of a single judgement (created by
    `coletar_julgamento`, dropped with it) or None, which replays
    unconditionally -- the original path, kept for a thesis judged
    alone. Every caller receives a deep copy, the first one
    included, so the cached dict (its `sem_preco` list and all) is
    never the object a thesis holds and no mutation can leak from
    one thesis into the next. A replay that raises is not cached:
    the next thesis on the same window meets the same refusal from
    the engine itself, not a remembered one.
    """
    if compartilhadas is None:
        return recomputar_regua(modo, fita, inicio, fim, config)
    chave = _chave_regua(modo, fita, inicio, fim, config)
    if chave is None:
        return recomputar_regua(modo, fita, inicio, fim, config)
    guardada = compartilhadas.get(chave)
    if guardada is not None and guardada[0] is fita:
        return copy.deepcopy(guardada[1])
    regua = recomputar_regua(modo, fita, inicio, fim, config)
    # The tape rides beside the result: a live cache keeps it alive,
    # so id(fita) in the key can never name a different tape.
    compartilhadas[chave] = (fita, regua)
    return copy.deepcopy(regua)


def contar_fechados_e_eventos(historico: list[dict], tese: str) -> dict:
    """Closed positions and events, reconstructed -- not raw rows.

    Quantities are replayed from the recorded rows (buy: gross minus
    fee; sell: net plus fee). A sell that leaves at most the engine's
    minimum trade size behind closed the position (the engine deletes
    that dust itself); a bigger remainder is a rebalance trim.
    Events: cycles that traded, except the regime switch, whose
    events are direction runs (consecutive buy cycles are one
    risk-on flip, consecutive sell cycles one risk-off flip).
    """
    quantidades: dict[str, float] = {}
    fechados = 0
    ciclos_com_trade: dict[str, set] = {}
    # Replay in timestamp order (file order could sell before the buy
    # it closes), exact retries once, corrupt rows never counted: a
    # sell with no position used to count as a closed trade every
    # time, and zero/NaN-value buys as traded cycles, so garbage
    # alone could reach a sample floor (2026-12-18 hunt).
    ordenado, vistas = [], set()
    for r in historico:
        if r.get("acao") not in ("compra", "venda") or not r.get("moeda"):
            continue
        chave = tuple(r.get(k) for k in
                      ("quando", "moeda", "acao", "preco", "valor_usd",
                       "taxas_usd"))
        if chave in vistas:
            continue
        vistas.add(chave)
        try:
            ordenado.append((_quando(r["quando"]), len(ordenado), r))
        except (KeyError, TypeError, ValueError):
            continue
    for _t, _i, r in sorted(ordenado, key=lambda x: (x[0], x[1])):
        acao, moeda = r.get("acao"), r.get("moeda")
        try:
            preco = _finito(r.get("preco") or 0.0, "preco")
            valor = _finito(r.get("valor_usd") or 0.0, "valor_usd")
            taxas = _finito(r.get("taxas_usd") or 0.0, "taxas_usd")
        except ValueError:
            continue
        if preco <= 0 or valor <= 0 or taxas < 0:
            continue
        if acao == "compra":
            if valor - taxas <= 0:
                continue
            quantidades[moeda] = quantidades.get(moeda, 0.0) + (valor - taxas) / preco
        else:
            if quantidades.get(moeda, 0.0) <= 0:
                continue  # nothing open: not a close, not an event
            restante = quantidades[moeda] - (valor + taxas) / preco
            if restante * preco <= TRADE_MINIMO_USD + 0.01:
                fechados += 1
                quantidades[moeda] = 0.0
            else:
                quantidades[moeda] = restante
        ciclos_com_trade.setdefault(_t, set()).add(acao)
    if tese == "caixa_inteligente":
        direcoes = []
        for quando in sorted(ciclos_com_trade):
            acoes = ciclos_com_trade[quando]
            direcoes.append("misto" if len(acoes) > 1 else next(iter(acoes)))
        eventos = sum(1 for i, d in enumerate(direcoes)
                      if i == 0 or d != direcoes[i - 1])
    else:
        eventos = len(ciclos_com_trade)
    return {"fechados": fechados, "eventos": eventos,
            "ciclos_com_trade": len(ciclos_com_trade)}


def _drawdown_max_pct(valores: list[float]) -> float:
    pico, pior = None, 0.0
    for v in valores:
        pico = v if pico is None else max(pico, v)
        if pico:
            pior = max(pior, 100.0 * (pico - v) / pico)
    return round(pior, 2)


def julgar_tese(nome: str, pasta: Path, fita,
                config: Config = DEFAULT_CONFIG,
                reguas_compartilhadas: dict | None = None) -> dict:
    """One thesis against both rulers of its exact window.

    `reguas_compartilhadas` is one judgement's ruler cache (see
    `_regua_da_janela`); without it both rulers replay here, exactly
    as before the cache existed.
    """
    criterio = VARIANTES_TORNEIO[nome]["criterio"]
    base = {"tese": nome, "versao": VARIANTES_TORNEIO[nome]["versao"],
            "criterio": dict(criterio)}
    historico = _ler_csv(pasta / "historico.csv")
    nascimentos = {r["quando"] for r in historico
                   if _MARCA_NASCIMENTO in (r.get("motivo") or "")}
    nascimento = next(iter(nascimentos), None)
    if len(nascimentos) > 1:
        return {**base, "veredito": "indisponivel",
                "nota": "mais de um instante de nascimento registrado; "
                        "julgamento recusado até ser entendido"}
    if nascimento is None:
        return {**base, "veredito": "nao_nascida",
                "nota": "sem linha de nascimento no histórico; a manga "
                        "nasce por código no primeiro ciclo, nunca à mão"}
    evolucao = _ler_csv(pasta / "evolucao.csv")
    if not evolucao or not (pasta / "estado.json").exists():
        return {**base, "veredito": "indisponivel", "nascimento": nascimento,
                "nota": "nascimento registrado sem evolução/estado; "
                        "evidência incompleta não vira número"}
    try:
        estado = json.loads((pasta / "estado.json").read_text(encoding="utf-8"))
        if not isinstance(estado, dict) \
                or not isinstance(estado.get("posicoes", {}), dict) \
                or not all(isinstance(v, dict)
                           for v in estado.get("posicoes", {}).values()):
            raise ValueError("estado.json posicoes is not an object of objects")
        posicoes = estado.get("posicoes", {})
        for _pos in posicoes.values():
            if isinstance(_pos.get("qtd"), str):
                raise ValueError("position qtd is a string, not a number")
            _finito(_pos.get("qtd", 0.0), "position qtd")
        caixa = _finito(estado.get("caixa_usd") or 0.0, "caixa_usd")
        inicio = _quando(nascimento)
        # Evolution in timestamp order, exact retries once, conflicts
        # refused: row order used to set the final value and could
        # hide a drawdown by shuffling the low before the high.
        _por_instante = {}
        for r in evolucao:
            _t = _quando(r["quando"])
            _v = _finito(r.get("valor_total_usd"), "valor_total_usd")
            if _por_instante.setdefault(_t, (r, _v))[1] != _v:
                raise ValueError(f"conflicting evolution values at {_t}")
        evolucao = [_por_instante[t][0] for t in sorted(_por_instante)]
        tempos = sorted(_por_instante)
        valores = [_por_instante[t][1] for t in tempos]
        if tempos[0] < inicio:
            raise ValueError("evolution recorded before the sleeve was born")
        # Only evidence from the birth on; corrupt fee rows refuse the
        # judgement instead of printing NaN money.
        historico = [r for r in historico if _quando(r["quando"]) >= inicio]
        taxas_pagas = round(sum(
            _finito(r.get("taxas_usd") or 0.0, "taxas_usd")
            for r in historico), 2)
    except (ValueError, TypeError, KeyError) as erro:
        return {**base, "veredito": "indisponivel", "nascimento": nascimento,
                "nota": f"registro corrompido recusado, sem veredito: {erro}"}
    if any(_finito(p.get("qtd", 0.0)) < 0 for p in posicoes.values()):
        return {**base, "veredito": "indisponivel", "nascimento": nascimento,
                "nota": "posição short numa tese long-only: registro "
                        "inesperado, julgamento recusado até ser entendido"}
    fim = tempos[-1]
    dias = int((fim - inicio).total_seconds() // 86400)
    lacunas = [(b - a).total_seconds() / 3600 for a, b in zip(tempos, tempos[1:], strict=False)]
    amostra = contar_fechados_e_eventos(historico, nome)
    piso_amostra = (amostra["fechados"] >= criterio["fechados_minimos"]
                    if "fechados_minimos" in criterio
                    else amostra["eventos"] >= criterio["eventos_minimos"])
    piso = dias >= criterio["dias_minimos"] and piso_amostra
    # Drawdown includes the birth capital: fees on day one are a real
    # fall from the money the sleeve started with.
    drawdown = _drawdown_max_pct([config.capital_inicial] + valores)
    marcado = valores[-1]
    liquido, fechamento, sem_preco = _valor_liquido(
        caixa, posicoes, _ultimos_precos(fita, fim), config,
        valor_marcado=marcado)
    # Both ends on the tape: a thesis whose last cycle runs past the
    # tape used to be judged against rulers truncated earlier.
    _instantes = {t for t, _ in fita}
    janela_exata = inicio in _instantes and fim in _instantes
    reguas = {modo: _regua_da_janela(modo, fita, inicio, fim, config,
                                     reguas_compartilhadas)
              for modo in ("buy_and_hold", "dca")}

    bloqueios = []
    if not janela_exata:
        bloqueios.append("o nascimento ou o último ciclo não está na "
                         "fita de preços registrada; a janela das réguas "
                         "não seria exata")
    if liquido is None:
        bloqueios.append("posição sem preço registrado para fechar: "
                         + ", ".join(sem_preco))
    for modo, regua in reguas.items():
        if regua["valor_liquido_usd"] is None:
            bloqueios.append(f"régua {modo} sem valor líquido "
                             f"(sem preço: {', '.join(regua['sem_preco'])})")
        if not regua["ciclos_na_janela"]:
            bloqueios.append(f"régua {modo} sem ciclos na janela")

    pernas = None
    if not bloqueios:
        pernas = {
            "bate_buy_and_hold": liquido > reguas["buy_and_hold"]["valor_liquido_usd"],
            "bate_dca": liquido > reguas["dca"]["valor_liquido_usd"],
            "drawdown_dentro_do_teto": drawdown <= criterio["drawdown_maximo_pct"],
        }
    if bloqueios:
        veredito = "indisponivel"
    elif not piso:
        veredito = "sem_veredito"
    elif all(pernas.values()):
        veredito = "elegivel_para_consideracao"
    else:
        veredito = "nao_elegivel_apos_o_piso"
    return {
        **base,
        "nascimento": nascimento, "ultimo_ciclo": evolucao[-1]["quando"],
        "dias_ao_vivo": dias, "ciclos": len(evolucao),
        "maior_lacuna_horas": round(max(lacunas), 2) if lacunas else None,
        **amostra, "piso_atingido": piso,
        "valor_marcado_usd": round(marcado, 2),
        "valor_liquido_usd": liquido,
        "retorno_liquido_pct": (round(100.0 * (liquido / config.capital_inicial - 1), 2)
                                if liquido is not None else None),
        "taxas_pagas_usd": taxas_pagas,
        "taxa_fechamento_usd": fechamento,
        "drawdown_max_pct": drawdown,
        "reguas_mesma_janela": reguas,
        "janela_exata": janela_exata,
        "pernas": pernas, "bloqueios": bloqueios,
        "veredito": veredito,
        "nota": ("diagnóstico apenas: sem vencedora, sem perdedora e sem "
                 "ranking antes do piso pré-registrado" if veredito == "sem_veredito"
                 else "elegibilidade para consideração sob PORTAO.md; não é "
                      "troca de tese, não é P1 e nunca é dinheiro real"
                 if veredito == "elegivel_para_consideracao"
                 else "descartada pelo próprio critério após o piso; regra "
                      "mudada é versão nova, com carteira e relógio próprios"
                 if veredito == "nao_elegivel_apos_o_piso" else
                 "evidência insuficiente ou inconsistente; nenhum número inventado"),
    }


def coletar_julgamento(state_dir: Path = Path("state"),
                       config: Config = DEFAULT_CONFIG) -> dict:
    fita = fita_de_precos(state_dir)
    # One cache for this judgement only: theses on the exact same
    # window share each ruler replay, and the cache dies with the
    # call -- nothing persisted, nothing carried between judgements.
    compartilhadas: dict = {}
    teses = {
        nome: julgar_tese(nome, state_dir / "sleeves" / nome, fita,
                          config, compartilhadas)
        for nome, params in VARIANTES_TORNEIO.items()
        if not params.get("experimento_externo")
    }
    return {
        "fita_de_precos": {
            "ciclos": len(fita),
            "primeiro": fita[0][0].isoformat() if fita else None,
            "ultimo": fita[-1][0].isoformat() if fita else None,
            "fonte": "históricos comprometidos das réguas buy_and_hold/dca "
                     "(uma linha por moeda por ciclo, preço de execução)",
        },
        "teses": teses,
        "teses_julgadas": len(teses),
        "aviso_comparacoes_multiplas": (
            f"{len(teses)} teses do torneio (20 modelos ao todo) comparadas "
            "ao mesmo tempo produzem uma sortuda por acaso; pisos, duas "
            "réguas e tetos de drawdown reduzem isso, não eliminam. "
            "Leia qualquer margem com este aviso junto."),
        "dinheiro_ficticio": True,
    }


def _usd(v) -> str:
    return "n/d" if v is None else f"US$ {v:,.2f}"


def formatar(resultado: dict) -> str:
    f = resultado["fita_de_precos"]
    fita = (f"{f['ciclos']} ciclos, {f['primeiro']} a {f['ultimo']}"
            if f["ciclos"] else "nenhum ciclo ainda")
    linhas = [f"Julgamento do torneio (fictício) — réguas recomputadas desde "
              f"o nascimento de cada manga; fita registrada: {fita}", ""]
    for t in resultado["teses"].values():
        if t["veredito"] == "nao_nascida":
            linhas.append(f"- {t['tese']}: ainda não nasceu (nasce por "
                          "código no primeiro ciclo)")
            continue
        if "reguas_mesma_janela" not in t:
            linhas.append(f"- {t['tese']}: {t['veredito']} — {t['nota']}")
            continue
        c, r = t["criterio"], t["reguas_mesma_janela"]
        amostra = (f"{t['fechados']}/{c['fechados_minimos']} fechados"
                   if "fechados_minimos" in c
                   else f"{t['eventos']}/{c['eventos_minimos']} eventos")
        linhas.append(
            f"- {t['tese']}: {t['dias_ao_vivo']}/{c['dias_minimos']} dias, "
            f"{amostra}, líquido {_usd(t['valor_liquido_usd'])} "
            f"(taxas {_usd(t['taxas_pagas_usd'])} + fechamento "
            f"{_usd(t['taxa_fechamento_usd'])}), DD {t['drawdown_max_pct']}%/"
            f"{c['drawdown_maximo_pct']}% | mesma janela: buy-and-hold "
            f"{_usd(r['buy_and_hold']['valor_liquido_usd'])}, DCA "
            f"{_usd(r['dca']['valor_liquido_usd'])} | {t['veredito']}")
        for b in t["bloqueios"]:
            linhas.append(f"    bloqueio: {b}")
    linhas += ["", resultado["aviso_comparacoes_multiplas"],
               "Dinheiro fictício apenas. Não é previsão nem promessa de lucro."]
    return "\n".join(linhas)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description="Julgamento do torneio: réguas da mesma janela (só leitura)")
    ap.add_argument("--state", default="state")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--version", action="version",
                    version=f"crypto-trading-robot-simulator {__version__}")
    args = ap.parse_args(argv)
    if not Path(args.state).is_dir():
        # A mistyped path is not an unborn sample: the panel
        # already refuses it by name, and a calm "still not
        # born" / empty verdict at exit 0 sent a hidden client
        # (2026-12-18) looking for a birth that had happened.
        raise SystemExit(
            f"Recusado: a pasta de estado {args.state!r} não "
            "existe (caminho errado, ou rodou fora da raiz do "
            "repositório?); nenhum número foi inventado.")
    try:
        resultado = coletar_julgamento(Path(args.state))
        saida = (json.dumps(resultado, indent=2, ensure_ascii=False,
                            default=str, allow_nan=False)
                 if args.json else formatar(resultado))
    except (ValueError, OSError, csv.Error) as e:
        # A tape the two rulers disagree about, or a history that is
        # not UTF-8 CSV, escaped as a raw traceback (hidden clients
        # of 0.7.7); the panel already refused the same class by
        # name.  The collector still raises for its library callers.
        raise SystemExit(f"Julgamento recusado: {e}") from None
    print(saida)
    indisponiveis = [t["tese"] for t in resultado["teses"].values()
                     if t["veredito"] == "indisponivel"]
    if indisponiveis:
        # The reconciliation checker's rule (0.7.6), here: a thesis
        # whose evidence is corrupt or inconsistent was named in the
        # text and the command still exited 0, so a script -- or a
        # hurried reader checking only the code -- read a clean
        # judgement.  Unborn and too-early stay 0: they are the
        # sample working, not evidence failing.  The full report
        # above stands either way, and --json stdout stays pure.
        print(f"⚠️ Julgamento indisponível em "
              f"{', '.join(indisponiveis)}: exit 1 (evidência "
              "corrompida ou inconsistente nomeada acima não sai 0; "
              "nada foi corrigido nem alterado).",
              file=sys.stderr if args.json else sys.stdout)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
