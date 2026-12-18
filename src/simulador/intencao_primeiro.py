"""Intent-first cycle engine, behind a flag that is OFF (ruler R02).

2026-12-18. What this is, exactly -- and where it stops.

The live strategy still trades directly. ``agente.rodar_ciclo`` (plus
the rulers and ``teses_torneio``) interleaves rules and wallet
mutation in a dozen branches: stops before funding before signals,
each buy sized against the cash the previous trade left, reserve and
regime gates reading the book mid-cycle, tournament theses updating
strategy state inside positions (trailing peak, dip tranches, entry
cycle) and cooldowns on some sells but not others. There is no
branch-level seam to lift out without rewriting the live path inside
the running P1 sample, and a second, cleaner rule set is forbidden
(S01: one decision engine). So this module makes the smallest honest
cut, at the wallet boundary:

1. **Emission (``emitir_plano``).** The real decision code runs, once,
   on a planning copy of the wallet. Nothing in the real wallet moves.
   The cycle's trades become ordered ``intencao.IntencaoOrdem``
   intents through the same book/rows mapping the live shadow tape
   already proves (``intencoes_sombra.intencoes_do_ciclo``), reordered
   into decision order, BEFORE any execution. Non-order effects travel
   beside the intents, named as what they are: strategy state
   (cooldowns, per-position meta such as the trailing peak -- a peak
   update happens even in a cycle with no trade, and no order contract
   can carry it) and funding rows (an account event, not an order).
2. **Paper execution (``executar_plano_paper``).** One canonical
   executor consumes only the contract: opening intents sized in
   dollars with the fee inside, reduce-only intents sized by exact
   quantity, fees from ``Config`` (the single source), funding and
   strategy state applied as declared. It re-checks no strategy guard
   -- the plan was already judged -- and it refuses, whole, a plan
   whose intents do not reconcile (see below).
3. **The flag (``rodar_ciclo_com_flag``, default OFF).** Off, it calls
   ``agente.rodar_ciclo`` itself; ``main.py`` does not call this module
   at all and ``agente.py`` is unedited, so the live path is untouched
   byte for byte, not merely equivalent. On, it emits and executes the
   plan and returns the same decision rows the history records.

Where it stops, stated so nobody inflates it:

- Emission is intent-first at the wallet boundary, not branch-level:
  inside the planning copy the rules still mutate as they decide, so
  the plan assumes every intent fills in full at its reference price.
  That is exactly true for the paper executor and false for a real
  venue (partial fill, rejection, timeout) -- the mock rehearsal
  (``ensaio_mock.py``) shows those outcomes, and a real adapter needs
  re-planning from the reconciled book, never blind continuation.
- The canonical executor normalises accounting the live branches do
  inconsistently: a long stop credits cash unrounded while a score
  sell rounds to cents, and tournament rebalance buys commit
  unrounded dollars while the recorded intent is in cents. Executing
  the contract therefore differs from the live book by sub-cent to
  few-cent rounding in those branches. ``comparar_ciclo`` measures it
  per cycle and names it; it is not hidden behind a tolerance.
- One live branch is not an intent at all: a tournament trim whose
  remainder is worth less than the minimum trade deletes the position
  but credits only the trimmed amount -- up to that minimum in dust
  leaves the book unpaid. The shadow mapping already flags the
  dollars as non-reconciling; here such a plan is REFUSED whole
  (fail closed), because an executor that reproduced it would be
  encoding money vanishing, and one that paid the dust would silently
  change the thesis. Fixing the dust rule belongs to its module and a
  dated decision, not to this engine.

R02 therefore does NOT close with the flag off: the live strategy
still trades directly. What exists now is the proven replacement and
the measured price of switching; switching is the owner's dated
decision (mid-sample with this equivalence, or a new sample).

Paper trading only: no network, no key, no account, no order. New
shorts stay suspended by the gate inside the decision code; nothing
here reopens them.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

from simulador import agente
from simulador.config import Config
from simulador.intencao import IntencaoOrdem
from simulador.intencoes_sombra import ACOES_TRADE, intencoes_do_ciclo
from simulador.portfolio import Carteira

# The flag. False = the live engine, untouched. Flipping the live
# cycle to the intent-first path is a dated decision (see module
# docstring), never a patch; main.py does not read this yet.
INTENCAO_PRIMEIRO_ATIVO_NO_VIVO = False

# Position keys the executor owns; anything else in a position is
# strategy state (ciclo_entrada, maior_fechamento, tranches, ...).
_CHAVES_EXECUTOR = ("qtd", "preco_medio", "tipo")


class PlanoRecusado(ValueError):
    """A plan whose intents do not reconcile; nothing was executed."""


@dataclass
class PlanoCiclo:
    """One cycle, decided but not executed.

    ``eventos`` is the execution order: ``("intencao", IntencaoOrdem,
    evidencia)`` and ``("funding", linha, {})`` interleaved exactly as
    the decision rows came out (stops, funding, signals).
    ``divergencias`` are structural (no intent could be built);
    an intent whose evidence says ``divergente`` is non-reconciling.
    Either makes the plan non-executable.
    """
    modelo: str
    ciclo: int
    agora: str
    decisoes: list
    eventos: list
    divergencias: list
    cooldowns: dict          # strategy state after the cycle
    meta_posicoes: dict      # moeda -> strategy-state fields
    caixa_inicio_usd: float
    posicoes_inicio: dict

    @property
    def intencoes(self) -> list:
        return [e[1] for e in self.eventos if e[0] == "intencao"]

    @property
    def nao_reconciliam(self) -> list:
        return [(e[1], e[2]) for e in self.eventos
                if e[0] == "intencao"
                and e[2].get("equivalencia") != "ok"]

    @property
    def executavel(self) -> bool:
        return not self.divergencias and not self.nao_reconciliam

    def motivos_recusa(self) -> list:
        motivos = [f"{d['moeda']}: {d['nota']}" for d in self.divergencias]
        motivos += [f"{i.moeda}: {ev.get('nota') or 'dolares nao reconciliam'}"
                    for i, ev in self.nao_reconciliam]
        return motivos


def _copia(carteira: Carteira) -> Carteira:
    copia = Carteira(config=carteira.config,
                     caixa_usd=carteira.caixa_usd,
                     posicoes=copy.deepcopy(carteira.posicoes),
                     trades=list(carteira.trades),
                     funding_acumulado_usd=carteira.funding_acumulado_usd,
                     cooldowns=dict(carteira.cooldowns))
    # Carteira.__post_init__ reads 0.0 cash as "new wallet"; a planning
    # copy of an empty-cash wallet must stay empty.
    copia.caixa_usd = carteira.caixa_usd
    return copia


def emitir_plano(series, carteira: Carteira, config: Config, *,
                 agora: str, variante: str = "controle", ciclo: int = 0,
                 funding_rates: dict | None = None,
                 funding_fontes: dict | None = None,
                 governador: dict | None = None) -> PlanoCiclo:
    """Decide one cycle on a planning copy; the real wallet never moves.

    Same arguments as ``agente.rodar_ciclo`` (``agora`` required: an
    intent needs a declared emission time and validity).
    """
    planejamento = _copia(carteira)
    posicoes_antes = copy.deepcopy(carteira.posicoes)
    decisoes = agente.rodar_ciclo(
        series, planejamento, config, agora=agora,
        funding_rates=funding_rates, funding_fontes=funding_fontes,
        variante=variante, ciclo=ciclo, governador=governador)
    resultado = intencoes_do_ciclo(
        modelo=variante, ciclo=ciclo, agora=agora, decisoes=decisoes,
        posicoes_antes=posicoes_antes,
        posicoes_depois=planejamento.posicoes)
    por_moeda = {i.moeda: (i, ev) for i, ev in resultado["intencoes"]}
    eventos = []
    for linha in decisoes:
        if linha.get("acao") == "funding":
            eventos.append(("funding", linha, {}))
        elif linha.get("acao") in ACOES_TRADE \
                and linha.get("moeda") in por_moeda:
            intencao, evidencia = por_moeda.pop(linha["moeda"])
            eventos.append(("intencao", intencao, evidencia))
    # intencoes_do_ciclo builds at most one intent per traded coin and
    # names the rest as divergences, so nothing may be left over.
    assert not por_moeda, f"intencoes sem linha de decisao: {sorted(por_moeda)}"
    return PlanoCiclo(
        modelo=variante, ciclo=ciclo, agora=agora, decisoes=decisoes,
        eventos=eventos, divergencias=resultado["divergencias"],
        cooldowns=dict(planejamento.cooldowns),
        meta_posicoes={
            moeda: {k: v for k, v in pos.items()
                    if k not in _CHAVES_EXECUTOR}
            for moeda, pos in planejamento.posicoes.items()},
        caixa_inicio_usd=carteira.caixa_usd,
        posicoes_inicio=posicoes_antes)


def _executar_intencao(carteira: Carteira, config: Config,
                       intencao: IntencaoOrdem) -> dict:
    """Apply one intent, full fill at the reference price (paper).

    Returns the fill: fee charged and quantity moved. Canonical
    accounting, one rule per contract shape -- see module docstring
    for the live branches this normalises.
    """
    moeda, preco = intencao.moeda, intencao.preco_referencia
    if intencao.reduzir_apenas is None:
        raise PlanoRecusado(f"{moeda}: reduzir_apenas nao declarado")
    # The contract's numbers and shape, before any money moves. The
    # plan was judged by the strategy, but until 2026-12-18 this
    # executor trusted the SHAPE blindly (all measured): a NaN
    # notional booked a NaN wallet, -US$ 400 credited cash and
    # opened a negative "long", a zero price crashed, a long opening
    # marked "vender" bought anyway, a long close over a SHORT
    # position credited sale proceeds for coins never held, and a
    # buy whose quantity rounds to zero at 6 decimals debited the
    # cash into a 0.0 position. Valid plans -- the equivalence
    # oracle's included -- carry none of these shapes.
    def _finito(v):
        try:
            return not isinstance(v, bool) \
                and isinstance(v, (int, float)) and math.isfinite(v)
        except OverflowError:
            return False
    if not (_finito(preco) and preco > 0):
        raise PlanoRecusado(f"{moeda}: preco de referencia invalido "
                            f"({preco!r})")
    if not (_finito(intencao.valor_usd)
            and (intencao.valor_usd > 0 or intencao.reduzir_apenas
                 and intencao.valor_usd >= 0)):
        raise PlanoRecusado(f"{moeda}: valor_usd invalido "
                            f"({intencao.valor_usd!r})")
    esperado = {("long", False): "comprar", ("short", False): "vender",
                ("long", True): "vender", ("short", True): "comprar"}[
                    (intencao.tipo, intencao.reduzir_apenas)]
    if intencao.lado != esperado:
        raise PlanoRecusado(
            f"{moeda}: lado {intencao.lado!r} incompativel com "
            f"{intencao.tipo}/reduzir_apenas={intencao.reduzir_apenas} "
            f"(esperado {esperado!r}); forma nao registrada")
    pos_atual = carteira.posicoes.get(moeda)
    if pos_atual and not _finito(pos_atual.get("qtd")):
        raise PlanoRecusado(f"{moeda}: posicao corrompida (quantidade "
                            "nao finita); nada e executado sobre ela")
    if not intencao.reduzir_apenas and intencao.tipo == "long":
        valor = float(intencao.valor_usd)
        taxa = config.custo_trade(valor, "long")
        qtd_nova = (valor - taxa) / preco
        if round(qtd_nova, 6) <= 0:
            raise PlanoRecusado(
                f"{moeda}: compra abaixo de um micro-coin no livro de "
                "6 casas; debitar o caixa numa posicao 0.0 seria "
                "dinheiro sumindo")
        carteira.caixa_usd -= valor
        pos = carteira.posicoes.get(moeda)
        if pos and pos["qtd"] > 0:
            qtd_total = pos["qtd"] + qtd_nova
            pos["preco_medio"] = round(
                (pos["qtd"] * pos["preco_medio"] + (valor - taxa))
                / qtd_total, 6)
            pos["qtd"] = round(qtd_total, 6)
        elif pos:
            raise PlanoRecusado(f"{moeda}: compra longa sobre short aberto")
        else:
            carteira.posicoes[moeda] = {"qtd": round(qtd_nova, 6),
                                        "preco_medio": preco}
        return {"taxa_usd": taxa, "quantidade": qtd_nova}
    if not intencao.reduzir_apenas:  # open short (gate already judged it)
        valor = float(intencao.valor_usd)
        taxa = config.custo_trade(valor, "short")
        if moeda in carteira.posicoes:
            raise PlanoRecusado(f"{moeda}: short sobre posicao aberta")
        if round((valor - taxa) / preco, 6) <= 0:
            raise PlanoRecusado(
                f"{moeda}: short abaixo de um micro-coin no livro de "
                "6 casas; creditar o caixa numa posicao 0.0 seria "
                "dinheiro inventado")
        carteira.caixa_usd += valor - taxa
        carteira.posicoes[moeda] = {
            "qtd": round(-(valor - taxa) / preco, 6),
            "preco_medio": preco, "tipo": "short"}
        return {"taxa_usd": taxa, "quantidade": (valor - taxa) / preco}
    # Reduce-only: exact quantity, never more than the position.
    alvo = intencao.quantidade_alvo
    pos = carteira.posicoes.get(moeda)
    if alvo is None or not pos:
        raise PlanoRecusado(
            f"{moeda}: fechamento sem quantidade_alvo ou sem posicao")
    if (pos["qtd"] > 0) != (intencao.tipo == "long") or not pos["qtd"]:
        raise PlanoRecusado(
            f"{moeda}: fechamento {intencao.tipo} sobre posicao de "
            f"sinal contrario ({pos['qtd']:g}); nao e um fechamento")
    if alvo > abs(pos["qtd"]) + 1e-9:
        raise PlanoRecusado(
            f"{moeda}: fechamento {alvo:g} maior que a posicao "
            f"{abs(pos['qtd']):g}")
    bruto = alvo * preco
    taxa = config.custo_trade(bruto, intencao.tipo)
    if intencao.tipo == "long":
        carteira.caixa_usd += max(round(bruto - taxa, 2), 0.0)
    else:
        # Buy-back, as the live short close charges it: the unrounded
        # rate on the repurchased notional (fee recorded in cents).
        carteira.caixa_usd -= bruto * (1 + config.taxa_pct("short"))
    restante = round(abs(pos["qtd"]) - alvo, 6)
    if restante <= 0:
        del carteira.posicoes[moeda]
    else:
        pos["qtd"] = restante if pos["qtd"] > 0 else -restante
    return {"taxa_usd": taxa, "quantidade": alvo}


def executar_plano_paper(plano: PlanoCiclo, carteira: Carteira,
                         config: Config) -> list:
    """Execute a plan into ``carteira``; refuse a non-reconciling plan
    whole, before moving anything. Returns one fill per intent."""
    if not plano.executavel:
        raise PlanoRecusado(
            "plano nao executavel, nada foi executado: "
            + "; ".join(plano.motivos_recusa()))
    # Atomic: the plan runs on a copy and only a whole, successful
    # plan lands in the wallet -- a refusal mid-plan (a close beyond
    # the position, say) must not leave half a cycle executed.
    destino, carteira = carteira, _copia(carteira)
    fills = []
    vistos = set()
    for tipo, item, _evidencia in plano.eventos:
        if tipo == "funding":
            bruto = item.get("valor_usd") if isinstance(item, dict) else None
            if isinstance(bruto, bool) \
                    or not isinstance(bruto, (int, float)) \
                    or not math.isfinite(bruto):
                # NaN/infinite funding booked a NaN/infinite wallet
                # (measured 2026-12-18); the whole plan refuses.
                raise PlanoRecusado(
                    f"funding invalido ({bruto!r}); plano recusado inteiro")
            carteira.caixa_usd += float(bruto)
            carteira.funding_acumulado_usd = round(
                carteira.funding_acumulado_usd + float(bruto), 4)
        else:
            if item.id_cliente in vistos:
                # The same intent twice in one plan debited the cash
                # twice (measured 2026-12-18); ids are deterministic
                # per cycle+model+coin, so a repeat is never two
                # trades.
                raise PlanoRecusado(
                    f"id_cliente repetido no plano ({item.id_cliente!r}); "
                    "a mesma intencao nao executa duas vezes")
            vistos.add(item.id_cliente)
            fills.append({"id_cliente": item.id_cliente,
                          "moeda": item.moeda,
                          **_executar_intencao(carteira, config, item)})
    # Strategy state, declared as such: cooldowns and per-position
    # meta (trailing peak, tranches, entry cycle). Meta for a position
    # the execution did not leave open is dropped, never resurrected.
    carteira.cooldowns = dict(plano.cooldowns)
    for moeda, meta in plano.meta_posicoes.items():
        if moeda in carteira.posicoes:
            carteira.posicoes[moeda].update(meta)
    destino.caixa_usd = carteira.caixa_usd
    destino.posicoes = carteira.posicoes
    destino.cooldowns = carteira.cooldowns
    destino.funding_acumulado_usd = carteira.funding_acumulado_usd
    return fills


def rodar_ciclo_com_flag(series, carteira: Carteira, config: Config, *,
                         intencao_primeiro: bool = False, **kw) -> list:
    """The flag. Off (default): ``agente.rodar_ciclo`` itself -- the
    live path, not a reimplementation of it. On: emit, then execute
    the contract, returning the same decision rows."""
    if not intencao_primeiro:
        return agente.rodar_ciclo(series, carteira, config, **kw)
    if not kw.get("agora"):
        raise ValueError("intencao-primeiro exige agora= declarado "
                         "(emissao e validade da intencao)")
    plano = emitir_plano(series, carteira, config, **kw)
    executar_plano_paper(plano, carteira, config)
    return plano.decisoes


# --- Equivalence oracle -------------------------------------------------------

@dataclass
class ComparacaoCiclo:
    """Live book x intent-first book, same start, same inputs."""
    modelo: str
    ciclo: int
    trades: int
    executavel: bool
    motivos_recusa: list = field(default_factory=list)
    decisoes_iguais: bool = True
    taxas_iguais: bool = True        # per intent, executor x recorded
    diferencas_taxa: list = field(default_factory=list)
    caixa_vivo: float = 0.0
    caixa_intencao: float = 0.0
    posicoes_iguais: bool = True
    diferencas_posicao: list = field(default_factory=list)
    cooldowns_iguais: bool = True
    funding_igual: bool = True

    @property
    def diferenca_caixa_usd(self) -> float:
        return round(self.caixa_intencao - self.caixa_vivo, 6)

    @property
    def estado_persistido_igual(self) -> bool:
        """What ``salvar_estado`` would write: cash in cents, positions,
        cooldowns, funding. (The in-memory ``trades`` list is not
        persisted -- the count comes from the history -- and the live
        branches append to it inconsistently, so it is not compared.)"""
        return (self.executavel and self.posicoes_iguais
                and self.cooldowns_iguais and self.funding_igual
                and round(self.caixa_vivo, 2) == round(self.caixa_intencao, 2))


def comparar_ciclo(series, carteira_inicio: Carteira, config: Config,
                   **kw) -> ComparacaoCiclo:
    """Run one cycle both ways from copies of the same wallet.

    ``carteira_inicio`` is never mutated. A refused plan is reported,
    not executed and not counted as equivalent.
    """
    vivo = _copia(carteira_inicio)
    decisoes_vivo = agente.rodar_ciclo(series, vivo, config, **kw)
    plano = emitir_plano(series, carteira_inicio, config, **kw)
    comparacao = ComparacaoCiclo(
        modelo=plano.modelo, ciclo=plano.ciclo,
        trades=len(plano.intencoes), executavel=plano.executavel,
        motivos_recusa=plano.motivos_recusa(),
        decisoes_iguais=decisoes_vivo == plano.decisoes,
        caixa_vivo=vivo.caixa_usd)
    if not plano.executavel:
        comparacao.posicoes_iguais = False
        return comparacao
    outra = _copia(carteira_inicio)
    fills = executar_plano_paper(plano, outra, config)
    registradas = {e[1].id_cliente: e[2]["taxas_usd"]
                   for e in plano.eventos if e[0] == "intencao"}
    for fill in fills:
        registrada = registradas[fill["id_cliente"]]
        if round(fill["taxa_usd"], 2) != round(registrada, 2):
            comparacao.diferencas_taxa.append(
                f"{fill['moeda']}: executor US$ {fill['taxa_usd']:.2f} x "
                f"registrada US$ {registrada:.2f}")
    comparacao.taxas_iguais = not comparacao.diferencas_taxa
    comparacao.caixa_intencao = outra.caixa_usd
    comparacao.cooldowns_iguais = vivo.cooldowns == outra.cooldowns
    comparacao.funding_igual = (vivo.funding_acumulado_usd
                                == outra.funding_acumulado_usd)
    for moeda in sorted(set(vivo.posicoes) | set(outra.posicoes)):
        a, b = vivo.posicoes.get(moeda), outra.posicoes.get(moeda)
        if a != b:
            comparacao.diferencas_posicao.append(
                f"{moeda}: vivo {a} x intencao {b}")
    comparacao.posicoes_iguais = not comparacao.diferencas_posicao
    return comparacao


def comparar_repeticao(series, variante: str, config: Config | None = None,
                       inicio: int = 31) -> list:
    """Trade-for-trade oracle over recorded series, one model.

    The backtest cadence (``backtest.py``: one cycle per daily close,
    cycle number advancing 24/day, governor judged on the run's own
    value history, no funding rates so no new shorts). The LIVE wallet
    is the one that advances; each cycle the intent-first path starts
    from a copy of the live wallet at that cycle's start, so a
    divergence is measured where it happens instead of cascading into
    different later decisions and hiding its own cause.
    """
    from datetime import datetime, timedelta, timezone

    from simulador.data import SeriePrecos
    from simulador.governador import avaliar_governador

    config = config or Config()
    epoca = datetime(2000, 1, 1, tzinfo=timezone.utc)  # backtest epoch
    carteira = Carteira(config=config)
    pontos: list = []
    comparacoes = []
    for dia in range(inicio, min(len(s.precos) for s in series)):
        parcial = [SeriePrecos(s.moeda, s.precos[:dia + 1], fonte=s.fonte)
                   for s in series]
        precos = {s.moeda: s.precos[dia] for s in series}
        agora_dt = epoca + timedelta(days=dia)
        kw = dict(agora=agora_dt.isoformat(), funding_rates=None,
                  variante=variante, ciclo=(dia - inicio) * 24 + 1,
                  governador=avaliar_governador(
                      pontos, carteira.valor_total(precos), agora_dt, config))
        comparacoes.append(comparar_ciclo(parcial, carteira, config, **kw))
        agente.rodar_ciclo(parcial, carteira, config, **kw)
        pontos.append((agora_dt, carteira.valor_total(precos)))
    return comparacoes


def resumir_comparacoes(comparacoes: list) -> dict:
    """Counts and worst differences; divergences named, never averaged
    away. ``recusados`` are cycles no executor may run (dust/structural)."""
    executaveis = [c for c in comparacoes if c.executavel]
    return {
        "ciclos": len(comparacoes),
        "trades": sum(c.trades for c in comparacoes),
        "ciclos_com_trade": sum(c.trades > 0 for c in comparacoes),
        "recusados": [f"{c.modelo} c{c.ciclo}: {m}" for c in comparacoes
                      if not c.executavel for m in c.motivos_recusa],
        "decisoes_diferentes": sum(not c.decisoes_iguais
                                   for c in comparacoes),
        "taxas_diferentes": [d for c in executaveis
                             for d in c.diferencas_taxa],
        "posicoes_diferentes": [f"{c.modelo} c{c.ciclo}: {d}"
                                for c in executaveis
                                for d in c.diferencas_posicao],
        "cooldowns_ou_funding_diferentes": sum(
            not (c.cooldowns_iguais and c.funding_igual)
            for c in executaveis),
        "pior_diferenca_caixa_usd": max(
            (abs(c.diferenca_caixa_usd) for c in executaveis), default=0.0),
        "ciclos_caixa_persistido_diferente": sum(
            round(c.caixa_vivo, 2) != round(c.caixa_intencao, 2)
            for c in executaveis),
        "estado_persistido_igual": sum(c.estado_persistido_igual
                                       for c in comparacoes),
    }
