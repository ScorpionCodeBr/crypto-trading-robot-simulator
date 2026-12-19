"""Ledger glue and persistence for the simulated robot cohort.

2026-12-18. The cohort design is in ``ROBOT_COHORT.md``; this module
is the part that did not exist: turning a faithful-execution result
(``execucao_simulada``) into a book entry without inventing or losing
money, committing one cycle atomically, and proving afterwards that
the record IS the wallet (replay). Fictitious money only; every fill
here is simulated and labelled so.

Three money traps are closed here, each with a test:

1. **A close must never sell more than the target.** The venue model
   prices by USD notional. A reduce-only intent is sized by exact
   quantity, and the faithful sell price is below the mid, so a
   notional fill would move MORE coins than the position holds. The
   booked quantity is capped at the target and every dollar is
   recomputed from booked quantity x faithful price -- never copied
   from the venue result when the quantity was capped.
2. **A close must not leave dust either.** Submitting the close at
   its reference-price notional would move FEWER coins than the
   target whenever the book mid sits above the decision price
   (typically ~0.1% on the real tape, larger than spread+impact):
   a stop would sell 99.9% and strand a sub-minimum remainder no
   venue would ever accept again. A real robot sends a reduce-only
   order sized by quantity, so the glue expresses it to the
   notional-only venue at the current mid (rounded up to the cent):
   the faithful sell price is never above the mid, so the target
   always fills in full unless the venue refuses it outright.
   Impact is computed on that notional, which is the order's real
   market size; declared, not hidden.
3. **An opening must never debit more than was committed.** Live,
   ``valor_usd`` is the committed dollars with the fee inside;
   faithfully, the taker fee is on top. The submitted copy is
   ``valor / (1 + taker)`` and, after the book's 6-decimal quantity
   rounding, the quantity is trimmed by micro-coins until
   executed + fee <= committed, to the cent. The reserve floor the
   pre-trade guard judged therefore still holds after the fill.

Accounting mirrors the live book where the thesis can see it:
``preco_medio`` is the faithful price WITHOUT the fee inside (stops
read it; changing the convention would change the thesis), quantity
rounds to 6 decimals, cash moves in exact cents. Each fill records
``fluxo_caixa_usd`` -- the signed cents that actually moved -- so
replay is addition, not re-derivation.

Persistence is one commit point per thesis per cycle: the complete
cycle line (fills, refusals, wallet after) appended to
``ciclos.jsonl`` with flush+fsync. ``estado.json`` is a cache written
afterwards and is never trusted over the tape: a crash between the
two rebuilds from the last line, a truncated final line is cut and
the cycle redone once, and a cycle key already on the tape is a named
no-op. There is never a fill without a wallet or a wallet without
its fills.
"""
from __future__ import annotations

import copy
import json
import math
import os
from dataclasses import replace
from pathlib import Path

from simulador.config import Config
from simulador.estado_atomico import escrever_json_atomico
from simulador.execucao_simulada import PARCIAL, PREENCHIDA
from simulador.intencao import IntencaoOrdem
from simulador.portfolio import Carteira

try:                                   # POSIX lock; absent on some platforms
    import fcntl
except ImportError:                    # pragma: no cover
    fcntl = None

# Position keys the executor owns; anything else is strategy state.
_CHAVES_EXECUTOR = ("qtd", "preco_medio", "tipo")
# Tail read for the cycle path: the tape grows for years and no cycle
# may read it whole (SPEED.md). 1 MiB holds far more than the 300
# lines the governor (72h + 5 days) and the dedup check can use.
_CAUDA_BYTES = 1024 * 1024
_CAUDA_LINHAS = 300


class ErroReconciliacao(RuntimeError):
    """A cycle whose fills do not add up to its wallet. Not written."""


def _finito(valor) -> bool:
    try:
        return not isinstance(valor, bool) \
            and isinstance(valor, (int, float)) and math.isfinite(valor)
    except OverflowError:          # a 400-digit JSON integer
        return False


def _centavos(valor: float) -> float:
    return round(float(valor) + 0.0, 2)


def recusa(etapa: str, intencao: IntencaoOrdem | None, motivos,
           moeda: str = "") -> dict:
    """One recorded refusal: who was refused, where, and why."""
    linha = {"tipo": "recusa", "etapa": etapa,
             "moeda": moeda or (intencao.moeda if intencao else ""),
             "motivos": [str(m) for m in motivos], "simulado": True}
    if intencao is not None:
        linha.update(id_cliente=intencao.id_cliente,
                     lado=intencao.lado,
                     reduzir_apenas=intencao.reduzir_apenas,
                     valor_usd=intencao.valor_usd,
                     preco_referencia=intencao.preco_referencia,
                     quantidade_alvo=intencao.quantidade_alvo,
                     motivo_tese=intencao.motivo)
    return linha


def submeter_e_lancar(carteira: Carteira, config: Config,
                      intencao: IntencaoOrdem, mercado, executor, *,
                      fonte_spread: str,
                      fonte_volatilidade: str = "medida") -> dict:
    """Submit one judged intent to the simulated venue and book it.

    Returns a fill dict or a refusal dict (``tipo`` says which).
    Long only, by the cohort's dated rule: the caller refuses shorts
    before the guard, and this function refuses them again rather
    than book a shape the cohort never registered.
    """
    moeda = intencao.moeda
    if intencao.tipo != "long" or intencao.reduzir_apenas is None:
        return recusa("coorte", intencao, [
            "forma_nao_registrada: the cohort books long openings and "
            "long reduce-only closes only (new shorts are suspended "
            "and no short position can exist here)"])
    taker = config.taxa_spot_pct
    pos = carteira.posicoes.get(moeda)
    # Idempotency has to hold in the LEDGER, not only at the venue:
    # the shadow venue correctly returns the recorded outcome for a
    # repeated id_cliente, and until 2026-12-18 this glue booked
    # that same fill a second time (measured: US$ 400 debited twice,
    # position doubled, execucoes_reais still 1). A retry is a named
    # refusal; the first booking stands.
    consultar = getattr(executor, "consultar", None)
    if consultar is not None and consultar(intencao.id_cliente) is not None:
        return recusa("coorte", intencao, [
            "id_cliente_ja_executado: this intent already has a "
            "recorded outcome at the venue; booking it again would "
            "move the money twice"])
    if pos and not _finito(pos.get("qtd")):
        # A NaN quantity compared False against every bound below,
        # so a close on a NaN position filled and credited cash
        # (reconciliation caught it only after the wallet moved);
        # text crashed the thesis (measured 2026-12-18).
        return recusa("coorte", intencao, [
            "posicao_corrompida: the booked quantity is not a finite "
            "number; nothing is booked on a wallet like that"])
    if intencao.reduzir_apenas:
        if intencao.lado != "vender":
            # Measured: a reduce-only "comprar" was priced at the BUY
            # price, credited as a sale and stranded dust. A long
            # close is a sell, exactly as a long opening is a buy.
            return recusa("coorte", intencao, [
                "fechamento_nao_e_venda: a long reduce-only intent "
                "that is not a sell is not a shape this cohort "
                "registered"])
        alvo = intencao.quantidade_alvo
        if alvo is None or not pos or pos["qtd"] <= 0:
            return recusa("coorte", intencao, [
                "fechamento_sem_posicao: reduce-only intent with no "
                "target quantity or no long position to reduce"])
        if alvo > pos["qtd"] + 1e-9:
            return recusa("coorte", intencao, [
                f"fechamento_maior_que_posicao: target {alvo:g} above "
                f"the position {pos['qtd']:g}; nothing is sold"])
        if not (_finito(mercado.preco_medio) and mercado.preco_medio > 0):
            # ceil(NaN) crashed the thesis instead of the venue's
            # named refusal (measured 2026-12-18).
            return recusa("venue", intencao, [
                "preco_medio invalido: NaN/zero/negativo nunca vira ordem"])
        # Quantity order expressed at the mid, up to the cent (trap 2).
        submetido = math.ceil(alvo * mercado.preco_medio * 100) / 100
    else:
        if intencao.lado != "comprar":
            return recusa("coorte", intencao, [
                "abertura_nao_e_compra: a long opening that is not a "
                "buy is not a shape this cohort registered"])
        if pos and pos["qtd"] < 0:
            return recusa("coorte", intencao, [
                "compra_sobre_short: no short can exist in the cohort; "
                "the state is wrong and nothing is booked on it"])
        if not (_finito(intencao.valor_usd) and intencao.valor_usd > 0):
            return recusa("venue", intencao, [
                "valor_usd invalido: NaN/zero/negativo/texto nunca "
                "vira ordem"])
        submetido = round(intencao.valor_usd / (1.0 + taker), 2)
    resultado = executor.enviar(
        replace(intencao, valor_usd=submetido), mercado)
    if resultado.status not in (PREENCHIDA, PARCIAL):
        return recusa("venue", intencao, [resultado.motivo])
    preco = resultado.preco_executado
    sinal = 1.0 if intencao.lado == "comprar" else -1.0
    zerou = False
    if intencao.reduzir_apenas:
        alvo = intencao.quantidade_alvo
        if resultado.quantidade >= alvo - 1e-12:
            quantidade = alvo                      # trap 1: exact target
            status = PREENCHIDA
        else:                                      # venue capped it
            quantidade = math.floor(resultado.quantidade * 1e6) / 1e6
            status = PARCIAL
        if quantidade <= 0:
            return recusa("venue", intencao, [
                "fill_sem_quantidade_lancavel: the venue moved less "
                "than one micro-coin; nothing is booked"])
        executado = _centavos(quantidade * preco)
        taxa = round(quantidade * preco * taker + config.gas_usd, 2)
        fluxo = _centavos(executado - taxa)
        restante = round(pos["qtd"] - quantidade, 6)
        if restante <= 0:
            del carteira.posicoes[moeda]
            zerou = True
        else:
            pos["qtd"] = restante
    else:
        quantidade = round(resultado.quantidade, 6)
        comprometido = _centavos(intencao.valor_usd)
        while quantidade > 0:
            executado = _centavos(quantidade * preco)
            taxa = round(quantidade * preco * taker + config.gas_usd, 2)
            excesso = _centavos(executado + taxa) - comprometido
            if excesso <= 0:
                break
            # Trap 3, in one step: a micro-coin of a cheap coin is
            # worth almost nothing, so trimming coin by coin could
            # loop a hundred thousand times over one cent.
            corte = max(math.ceil(excesso / preco * 1e6) / 1e6, 1e-6)
            quantidade = round(quantidade - corte, 6)
        if quantidade <= 0:
            return recusa("venue", intencao, [
                "fill_sem_quantidade_lancavel: no micro-coin fits "
                "inside the committed dollars; nothing is booked"])
        fluxo = -_centavos(executado + taxa)
        status = resultado.status
        if pos and pos["qtd"] > 0:
            total = pos["qtd"] + quantidade
            pos["preco_medio"] = round(
                (pos["qtd"] * pos["preco_medio"] + executado) / total, 6)
            pos["qtd"] = round(total, 6)
        else:
            carteira.posicoes[moeda] = {"qtd": quantidade,
                                        "preco_medio": preco}
    carteira.caixa_usd = _centavos(carteira.caixa_usd + fluxo)
    fator = quantidade / resultado.quantidade if resultado.quantidade else 0.0
    ideal = quantidade * intencao.preco_referencia
    return {
        "tipo": "fill", "id_cliente": intencao.id_cliente,
        "moeda": moeda, "lado": intencao.lado,
        "reduzir_apenas": intencao.reduzir_apenas,
        "motivo_tese": intencao.motivo,
        "preco_referencia": intencao.preco_referencia,
        "mid": mercado.preco_medio, "spread_pct": mercado.spread_pct,
        "fonte_spread": fonte_spread,
        "volatilidade_diaria_pct": mercado.volatilidade_diaria_pct,
        "fonte_volatilidade": fonte_volatilidade,
        "valor_intencao_usd": intencao.valor_usd,
        "valor_submetido_usd": submetido,
        "quantidade_alvo": intencao.quantidade_alvo,
        "preco_executado": preco, "quantidade": quantidade,
        "valor_executado_usd": executado, "taxa_usd": taxa,
        "fluxo_caixa_usd": fluxo, "zerou_posicao": zerou,
        "custo_spread_usd": round(resultado.custo_spread_usd * fator, 4),
        "custo_impacto_usd": round(resultado.custo_impacto_usd * fator, 4),
        "custo_latencia_usd": round(resultado.custo_latencia_usd * fator, 4),
        # Extra cost versus the live ideal (reference price + all-in
        # fee) on the BOOKED quantity; negative = the live fixed
        # slippage provision was generous for this size.
        "delta_vs_ideal_usd": round(
            sinal * (quantidade * preco - ideal) + taxa
            - config.custo_trade(ideal, "long"), 4),
        "status": status, "simulado": True,
    }


def aplicar_estado_estrategia(carteira: Carteira, plano, *,
                              preenchidas: set, recusadas: set,
                              cooldowns_antes: dict) -> None:
    """Strategy state from the plan, only for what actually happened.

    The plan assumed full fills. Meta (trailing peak, dip tranches,
    entry cycle) lands on a coin that filled or had no intent -- a
    refused tranche must not count as done, and a refused coin keeps
    its previous meta untouched. A new cooldown lands only when the
    sale that started it filled. Meta for a position execution did
    not leave open is dropped, never resurrected.
    """
    for moeda, meta in plano.meta_posicoes.items():
        pos = carteira.posicoes.get(moeda)
        if pos is None or moeda in recusadas:
            continue
        for chave in [k for k in pos if k not in _CHAVES_EXECUTOR]:
            del pos[chave]
        pos.update(copy.deepcopy(meta))
    cooldowns = dict(cooldowns_antes)
    for moeda, inicio in plano.cooldowns.items():
        if cooldowns_antes.get(moeda) == inicio:
            cooldowns[moeda] = inicio
        elif moeda in preenchidas:
            cooldowns[moeda] = inicio
    carteira.cooldowns = cooldowns


def reconciliar_ciclo(*, caixa_antes: float, posicoes_antes: dict,
                      carteira: Carteira, eventos: list) -> None:
    """The cycle adds up, to the cent, or it is not written at all."""
    fills = [e for e in eventos if e.get("tipo") == "fill"]
    # The fills themselves, before any arithmetic on them. Until
    # 2026-12-18 only the WALLET was checked finite: a fill with a
    # NaN quantity passed (abs(NaN) > 1e-6 is False) whenever the
    # cash happened to match, and a "sell" of -4 coins explained a
    # position appearing from nothing. A fill moves a positive
    # finite quantity, on a named side, for finite cents.
    por_moeda: dict = {}
    for e in fills:
        alvo = e.get("quantidade_alvo")
        if not (isinstance(e.get("moeda"), str) and e["moeda"]
                and e.get("lado") in ("comprar", "vender")
                and _finito(e.get("quantidade")) and e["quantidade"] > 0
                and _finito(e.get("fluxo_caixa_usd"))
                and (alvo is None or (_finito(alvo) and alvo > 0))):
            raise ErroReconciliacao(
                f"fill corrompido ({e.get('moeda')!r}, "
                f"{e.get('lado')!r}, quantidade="
                f"{e.get('quantidade')!r}, fluxo="
                f"{e.get('fluxo_caixa_usd')!r}); no cycle is written "
                "on a fill like that")
        por_moeda.setdefault(e["moeda"], []).append(e)
    esperado = _centavos(caixa_antes
                         + sum(e["fluxo_caixa_usd"] for e in fills))
    if esperado != _centavos(carteira.caixa_usd):
        raise ErroReconciliacao(
            f"cash {carteira.caixa_usd:.2f} != {caixa_antes:.2f} plus "
            f"the fills ({esperado:.2f})")
    if carteira.caixa_usd < 0 or not math.isfinite(carteira.caixa_usd):
        raise ErroReconciliacao(
            f"cash is {carteira.caixa_usd!r}; a cohort wallet never "
            "goes negative and never holds a non-finite number")
    moedas = set(posicoes_antes) | set(carteira.posicoes) \
        | {e["moeda"] for e in fills}
    for moeda in moedas:
        antes = (posicoes_antes.get(moeda) or {}).get("qtd", 0.0)
        depois = (carteira.posicoes.get(moeda) or {}).get("qtd", 0.0)
        # Every comparison with NaN is False, so until 2026-12-18 a
        # NaN quantity (and a NaN preco_medio, which stops read)
        # PASSED this gate. Valid wallets are untouched: real
        # quantities and average prices are finite numbers.
        medio = (carteira.posicoes.get(moeda) or {}).get("preco_medio")
        for _nome, _valor in (("qtd antes", antes), ("qtd", depois),
                              ("preco_medio", medio)):
            if _valor is None and _nome == "preco_medio":
                continue
            try:
                _ok = not isinstance(_valor, bool) \
                    and isinstance(_valor, (int, float)) \
                    and math.isfinite(_valor)
            except OverflowError:
                _ok = False
            if not _ok or (_nome == "preco_medio" and _valor <= 0):
                raise ErroReconciliacao(
                    f"{moeda}: {_nome} {_valor!r} is not a finite "
                    "number a wallet can hold")
        if depois < 0 or (moeda in carteira.posicoes and depois <= 0):
            raise ErroReconciliacao(
                f"{moeda}: position {depois:g} is not a long position")
        # Grouped once above: rescanning every fill per coin was
        # quadratic in a hostile cycle (5,000 fills x 50 coins).
        movido = sum(e["quantidade"] if e["lado"] == "comprar"
                     else -e["quantidade"]
                     for e in por_moeda.get(moeda, ()))
        if abs(round(antes + movido, 6) - depois) > 1e-6:
            raise ErroReconciliacao(
                f"{moeda}: {antes:g} plus the fills ({movido:g}) is "
                f"not the booked {depois:g}")
        for e in por_moeda.get(moeda, ()):
            if e.get("quantidade_alvo") is not None \
                    and e["quantidade"] > e["quantidade_alvo"] + 1e-9:
                raise ErroReconciliacao(
                    f"{moeda}: fill above its target quantity")


# --- The tape: one atomic line per cycle --------------------------------------

def _cauda_texto(caminho: Path, max_bytes: int) -> tuple[str, bool]:
    """(tail text, truncated-at-start). Never reads a growing file whole."""
    tamanho = caminho.stat().st_size
    with caminho.open("rb") as f:
        if tamanho > max_bytes:
            f.seek(tamanho - max_bytes)
        bruto = f.read()
    return bruto.decode("utf-8", errors="ignore"), tamanho > max_bytes


class _NaoFinito(ValueError):
    """NaN/Infinity on the tape (or a float literal overflowing to one)."""


def _loads_finito(bruta: str):
    def constante(nome):
        raise _NaoFinito(nome)
    def flutuante(texto):
        valor = float(texto)
        if not math.isfinite(valor):     # 1e999 parses to inf in silence
            # The literal itself can be the hostile text (measured
            # 2026-12-18: a million digits before the point made a
            # million-character refusal on both tape readers); it is
            # named within the refusal ceiling below, its size said.
            raise _NaoFinito(_texto_no_teto(texto, _TETO_MOTIVO_RECUSA))
        return valor
    return json.loads(bruta, parse_constant=constante,
                      parse_float=flutuante)


# The ceiling the cohort report already puts on a wallet's error
# (relatorio_coorte cuts at 200 characters); every reason this module
# refuses a tape line with fits it whole, on every path, instead of
# being cut mid-name there and running unbounded on the cycle path.
# The identity reason first (0.7.14); the invalid ``chave``/``ciclo``
# reprs, the nested wallet reason and a non-finite literal joined it
# 2026-12-18 -- the same family, the same 200, no second pattern.
_TETO_MOTIVO_RECUSA = 200


def _texto_no_teto(texto: str, teto: int) -> str:
    """``texto`` within ``teto``, the cut named with its size.

    Anything that fits comes back byte-identical; past the ceiling
    only the wording changes, never what is accepted or refused.
    """
    if len(texto) <= teto:
        return texto
    marca = f"...[{len(texto)} chars]"
    return texto[:max(teto - len(marca), 0)] + marca


def _repr_no_teto(valor, teto: int) -> str:
    """``repr(valor)`` within ``teto``, the cut named with its size.

    A long string is cut before its repr, so a hostile thesis never
    makes this build the hundred-thousand-character text it exists
    to refuse; anything that fits comes back byte-identical.
    """
    if isinstance(valor, str) and len(valor) > teto:
        texto, tamanho, cortada = repr(valor[:teto]), len(valor), True
    else:
        try:
            texto = repr(valor)
        except ValueError:
            # An integer past the interpreter's string-conversion
            # limit (or a container holding one) has no repr at all:
            # the tape parser refuses it earlier, but a refusal must
            # never crash on the value it exists to refuse.
            texto = f"<{type(valor).__name__} too large to render>"
        cortada = False
        tamanho = len(texto)
    if not cortada and len(texto) <= teto:
        return texto
    marca = f"...[{tamanho} chars]"
    return texto[:max(teto - len(marca), 0)] + marca


def _recusa_do_valor(antes: str, valor) -> str:
    """``antes + repr(valor) + ")"``, the whole reason in the ceiling.

    One budget, not a cut after the fact: a reason that already fit
    the 200 is byte-identical, boundary included, because its repr
    already fit the budget the fixed words leave.
    """
    return (antes
            + _repr_no_teto(valor, _TETO_MOTIVO_RECUSA - len(antes) - 1)
            + ")")


def problema_identidade_tese(linha: dict, tese: str) -> str | None:
    """Why this parsed line is not this wallet's, or None.

    The one identity question, asked wherever a cohort tape line is
    read as a named wallet's: the cycle through
    ``problema_linha_coorte`` below, and the cohort report reader
    (``relatorio_coorte``, named queue 2026-12-18 -- until then a
    swapped tape was displayed, numbers and all, until the next
    cycle refused it). A line naming another thesis, no thesis, or
    a thesis that is not text is not this wallet; there is no second
    rule to drift. The wallet alert keeps its own inline comparison
    only because the checker imports no strategy code and must
    survive exactly the broken strategy it exists to report.

    Bounded (named queue 2026-12-18): a 100,000-character thesis
    made a 100,040-character reason on the cycle path. The whole
    reason now fits the report's own 200, this wallet named first in
    the budget and the stranger cut with its size said -- never a
    silent truncation, and every reason that already fit is
    byte-identical.
    """
    encontrada = linha.get("tese")
    if encontrada == tese:
        return None
    antes, meio, depois = "tese is ", ", not this wallet (", ")"
    estranha = _repr_no_teto(encontrada, _TETO_MOTIVO_RECUSA)
    propria = _repr_no_teto(tese, _TETO_MOTIVO_RECUSA)
    if len(antes + estranha + meio + propria + depois) \
            <= _TETO_MOTIVO_RECUSA:
        return antes + estranha + meio + propria + depois
    propria = _repr_no_teto(tese, 60)
    orcamento = (_TETO_MOTIVO_RECUSA
                 - len(antes + meio + propria + depois))
    return (antes + _repr_no_teto(encontrada, orcamento)
            + meio + propria + depois)


def problema_linha_coorte(linha, tese: str | None = None) -> str | None:
    """Why this parsed line is not a committed cycle, or None.

    Dated tape validation (DATED_QUEUE 9/16, owner decision
    2026-12-18): until now the cycle tail reader checked only that a
    line was an object with a key -- boolean cash became a US$ 1
    wallet and reconciled clean, NaN parsed, and a wallet shape the
    panel refuses traded here. The wallet question is the single one
    every boundary asks (``agente.problema_carteira``); this adds only
    the cycle line's own fields. Deliberately not stricter than what
    the writer commits: strategy meta, valuation shape and refusal
    detail stay judged where they are read.

    The two counters joined it 2026-12-18 (named queue), after an
    audit of every field a consumer indexes without ``.get``: the
    cycle reads ``chave``, ``ciclo``, ``valor_total_usd``,
    ``carteira_depois`` and its ``caixa_usd`` -- all already asked --
    plus ``taxas_acumuladas_usd`` and ``trades_total``, which were
    not: missing, they died in ``KeyError`` per thesis, boolean fees
    traded as US$ 1, and 1.5 trades carried forward in silence. The
    report's own strict reader already requires the fields only it
    indexes (``versao``, ``caixa_usd``, ``exposicao_long_usd``), the
    wallet alert and the idempotent-tape guard read with ``.get``
    only, and replay guards fill fields before indexing them, so a
    report-only field still never stops a live thesis.

    Every reason fits the 200-character refusal ceiling whole
    (2026-12-18, the queue's last unbounded refusal text): an invalid
    ``chave`` or ``ciclo`` was repr'd entire -- control-safe, but a
    million-character value made a million-character cycle refusal --
    and the nested wallet reason carried a giant cash repr or coin
    name the same way. Only the wording past the ceiling changes, the
    cut named with its size; what is accepted or refused, and every
    reason that already fit, are exactly what they were.
    """
    from datetime import datetime

    from simulador.agente import problema_carteira
    if not isinstance(linha, dict):
        return f"not a cycle object ({type(linha).__name__})"
    if tese is not None:
        # Whose tape this is (2026-12-18 hidden clients): the shape
        # check alone loaded another thesis's tape from a wallet's
        # folder, and that wallet would have traded it as its own.
        identidade = problema_identidade_tese(linha, tese)
        if identidade:
            return identidade
    chave = linha.get("chave")
    if not isinstance(chave, str) or not chave:
        return _recusa_do_valor("chave is not a cycle timestamp (", chave)
    try:
        datetime.fromisoformat(chave.replace("Z", "+00:00"))
    except ValueError:
        return _recusa_do_valor(
            "chave is not a readable timestamp (", chave)
    ciclo = linha.get("ciclo")
    if isinstance(ciclo, bool) or not isinstance(ciclo, int) or ciclo < 1:
        return _recusa_do_valor("ciclo is not a positive integer (", ciclo)
    if not _finito(linha.get("valor_total_usd")):
        return "valor_total_usd is not a finite number"
    if not _finito(linha.get("taxas_acumuladas_usd")):
        return "taxas_acumuladas_usd is not a finite number"
    trades = linha.get("trades_total")
    if isinstance(trades, bool) or not isinstance(trades, int) \
            or trades < 0:
        # No repr of the value: a hostile counter is named by its
        # field, never copied whole into the refusal.
        return "trades_total is not a non-negative integer"
    eventos = linha.get("eventos", [])
    if not isinstance(eventos, list) \
            or not all(isinstance(e, dict) for e in eventos):
        return "eventos is not a list of objects"
    carteira = linha.get("carteira_depois")
    if not isinstance(carteira, dict):
        return "carteira_depois is not a wallet object"
    if "posicoes" not in carteira:
        # The audit's one nested find: the report indexes it without
        # .get (KeyError) and the cycle defaulted it to {}, so a line
        # without it traded on with every position silently gone and
        # the cash kept. The writer always commits it; its shape
        # stays problema_carteira's, cooldowns stay optional.
        return "carteira_depois: posicoes is missing"
    problema = problema_carteira(carteira)
    if not problema:
        return None
    # The wallet question names the field first and the hostile text
    # after it (a giant cash repr, a million-character coin), so the
    # head is what a cut keeps; the shared question itself, and its
    # other boundaries, are untouched.
    antes = "carteira_depois: "
    return antes + _texto_no_teto(problema,
                                  _TETO_MOTIVO_RECUSA - len(antes))


def ler_cauda_ciclos(caminho: Path,
                     tese: str | None = None) -> tuple[list, list]:
    """(last cycle lines, notes). A truncated FINAL line -- a crash
    mid-append -- is cut from the file and named, so the cycle is
    redone once; corruption anywhere else raises, loudly."""
    caminho = Path(caminho)
    if not caminho.exists() or caminho.stat().st_size == 0:
        return [], []
    texto, cortado = _cauda_texto(caminho, _CAUDA_BYTES)
    brutas = texto.split("\n")
    if cortado:
        brutas = brutas[1:]              # first fragment is half a line
    notas = []
    linhas = []
    uteis = [l for l in brutas if l.strip()]
    if cortado and not uteis:
        # The whole tail window sits inside ONE line longer than it.
        # Returning [] here read as "no cycles yet" and would rebirth
        # the wallet at full capital over a real tape (measured
        # 2026-12-18 with a single line above 1 MiB). Stop loudly.
        raise ErroReconciliacao(
            f"{caminho}: the last cycle line alone exceeds the "
            f"{_CAUDA_BYTES}-byte tail window; this thesis stops "
            "instead of rebasing its wallet on an empty read")
    for indice, bruta in enumerate(uteis):
        try:
            linha = _loads_finito(bruta)
        except _NaoFinito as erro:
            # Complete JSON carrying NaN/Infinity is corruption, never
            # a crash-truncated append: named and stopped, even last.
            raise ErroReconciliacao(
                f"{caminho}: non-finite number ({erro}) on the cohort "
                "tape; this thesis stops instead of trading it") from None
        except RecursionError:
            # A line nested too deep to parse is whole corruption,
            # never a crash-truncated append (the writer's lines are
            # shallow): named and stopped, even last, instead of
            # being cut from the file in silence (2026-12-18).
            raise ErroReconciliacao(
                f"{caminho}: cycle line nested too deep to read "
                "safely; this thesis stops instead of guessing") from None
        except ValueError as erro:
            if indice != len(uteis) - 1:
                raise ErroReconciliacao(
                    f"{caminho}: corrupt cycle line before the end "
                    f"({erro}); this thesis stops instead of guessing")
            # Crash mid-append: the line only counts whole. Cut the
            # file back to the last complete newline.
            bruto = caminho.read_bytes()
            # Cut at the START of the last useful line, blank lines
            # after it included: with "good\\nbad\\n\\n" the old
            # last-newline arithmetic kept the corrupt line, the
            # redone cycle appended after it, and every later read
            # raised "corrupt before the end" forever (2026-12-18).
            corte = bruto.rstrip(b" \t\r\n").rfind(b"\n")
            with caminho.open("r+b") as f:
                f.truncate(corte + 1)
                f.flush()
                os.fsync(f.fileno())
            notas.append("linha final truncada cortada (crash no meio "
                         "do append); o ciclo e refeito uma vez")
            break
        problema = problema_linha_coorte(linha, tese)
        if problema:
            # A whole line that is not a wallet (boolean cash, text
            # quantity) is corruption by name, never cut in silence
            # and never traded: only a truncated append is redone.
            raise ErroReconciliacao(
                f"{caminho}: invalid cycle line: {problema}; "
                "this thesis "
                "stops instead of guessing")
        linhas.append(linha)
    return linhas[-_CAUDA_LINHAS:], notas


def ler_todos_ciclos(caminho: Path, tese: str | None = None) -> list:
    """The whole tape, for the on-demand report only -- never a cycle."""
    caminho = Path(caminho)
    if not caminho.exists():
        return []
    linhas = []
    try:
        brutas = caminho.read_bytes().decode("utf-8").splitlines()
    except UnicodeDecodeError:
        raise ErroReconciliacao(
            f"{caminho}: the tape is not UTF-8 text") from None
    for numero, bruta in enumerate(brutas, 1):
        if not bruta.strip():
            continue
        try:
            linha = _loads_finito(bruta)
        except RecursionError:
            raise ErroReconciliacao(
                f"{caminho}: line {numero} is nested too deep "
                "to read safely") from None
        except ValueError as erro:
            raise ErroReconciliacao(
                f"{caminho}: line {numero} is not readable finite "
                f"JSON ({erro})") from None
        problema = problema_linha_coorte(linha, tese)
        if problema:
            raise ErroReconciliacao(
                f"{caminho}: line {numero}: {problema}")
        linhas.append(linha)
    return linhas


def cometer_ciclo(pasta: Path, linha: dict) -> None:
    """Append the cycle line (the commit), then refresh the cache."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(linha, ensure_ascii=False, allow_nan=False,
                       sort_keys=True)
    caminho = pasta / "ciclos.jsonl"
    with caminho.open("a", encoding="utf-8") as f:
        if fcntl is not None:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        try:
            # The caller's dedup read the tape BEFORE deciding; two
            # concurrent cycles both pass it and both append the same
            # key. Rechecked under the lock, on a bounded tail (a
            # concurrent twin is the last line, never years back):
            # the second commit stops loudly, the first stands.
            if caminho.stat().st_size:
                cauda, _ = _cauda_texto(caminho, 256 * 1024)
                for bruta in cauda.split("\n"):
                    try:
                        anterior = json.loads(bruta)
                    except ValueError:
                        continue
                    if isinstance(anterior, dict) \
                            and anterior.get("chave") == linha["chave"]:
                        raise ErroReconciliacao(
                            f"{caminho}: cycle {linha['chave']!r} is "
                            "already on the tape; a concurrent twin "
                            "committed it and nothing is appended twice")
            f.write(texto + "\n")
            f.flush()
            os.fsync(f.fileno())
        finally:
            if fcntl is not None:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    escrever_json_atomico(pasta / "estado.json", {
        "chave": linha["chave"], "ciclo": linha["ciclo"],
        "tese": linha["tese"], "versao": linha["versao"],
        "carteira": linha["carteira_depois"],
        "valor_total_usd": linha["valor_total_usd"],
        "taxas_acumuladas_usd": linha["taxas_acumuladas_usd"],
        "trades_total": linha["trades_total"],
        "nota": ("cache da ultima linha de ciclos.jsonl, que e o "
                 "registro; dinheiro ficticio, fills simulados"),
    }, backups=0)


def carteira_da_linha(linha: dict | None, config: Config) -> Carteira:
    """The wallet the tape last committed, or a new fictitious one."""
    carteira = Carteira(config=config)
    if linha is None:
        return carteira
    dados = linha["carteira_depois"]
    carteira.caixa_usd = float(dados["caixa_usd"])
    carteira.posicoes = copy.deepcopy(dados.get("posicoes", {}))
    carteira.cooldowns = dict(dados.get("cooldowns", {}))
    return carteira


def replay(linhas: list, capital_inicial: float) -> dict:
    """US$ capital plus every fill must BE the last wallet.

    Cash to the cent, quantities to 6 decimals. Strategy meta is not
    replayed (it is not money) and the result says so.
    """
    caixa = _centavos(capital_inicial)
    quantidades: dict[str, float] = {}
    divergencias = []
    for linha in linhas:
        for e in linha.get("eventos", []):
            if e.get("tipo") != "fill":
                continue
            if not (isinstance(e.get("moeda"), str) and e["moeda"]
                    and e.get("lado") in ("comprar", "vender")
                    and _finito(e.get("quantidade"))
                    and e["quantidade"] > 0
                    and _finito(e.get("fluxo_caixa_usd"))):
                # Arithmetic alone certified corruption: a buy of -5
                # coins crediting US$ 500 replayed ok=True against a
                # matching negative wallet (measured 2026-12-18).
                divergencias.append(
                    f"fill corrompido na fita ({e.get('moeda')!r}, "
                    f"{e.get('lado')!r}, quantidade="
                    f"{e.get('quantidade')!r}); nenhuma carteira e "
                    "certificada assim")
                continue
            caixa = _centavos(caixa + e["fluxo_caixa_usd"])
            delta = e["quantidade"] if e["lado"] == "comprar" \
                else -e["quantidade"]
            quantidades[e["moeda"]] = round(
                quantidades.get(e["moeda"], 0.0) + delta, 6)
    quantidades = {m: q for m, q in quantidades.items() if q}
    if not linhas:
        return {"ok": True, "caixa_usd": caixa, "quantidades": {},
                "divergencias": [], "nota": "sem ciclos ainda"}
    ultima = linhas[-1]["carteira_depois"]
    registradas = {m: p["qtd"] for m, p in ultima.get("posicoes", {}).items()}
    if caixa < 0:
        divergencias.append(
            f"caixa replayada negativa ({caixa:.2f}); uma carteira "
            "da coorte nunca fica negativa")
    for moeda, qtd in sorted(quantidades.items()):
        if qtd < 0:
            divergencias.append(
                f"{moeda}: replay termina em {qtd:g}, posicao longa "
                "negativa (vendeu mais do que tinha)")
    if caixa != _centavos(ultima["caixa_usd"]):
        divergencias.append(
            f"caixa replayada {caixa:.2f} != registrada "
            f"{ultima['caixa_usd']:.2f}")
    for moeda in sorted(set(quantidades) | set(registradas)):
        # abs(NaN) > 1e-6 is False: a NaN wallet replayed ok=True
        # until 2026-12-18. Non-finite is a divergence by name.
        if not all(_finito(v) for v in (quantidades.get(moeda, 0.0),
                                        registradas.get(moeda, 0.0))):
            divergencias.append(
                f"{moeda}: quantidade nao finita no replay ou no "
                "registro; nenhuma carteira e certificada assim")
        elif abs(quantidades.get(moeda, 0.0)
                 - registradas.get(moeda, 0.0)) > 1e-6:
            divergencias.append(
                f"{moeda}: replay {quantidades.get(moeda, 0.0):g} != "
                f"registrado {registradas.get(moeda, 0.0):g}")
    return {"ok": not divergencias, "caixa_usd": caixa,
            "quantidades": quantidades, "divergencias": divergencias,
            "nota": ("caixa e quantidades; meta de estrategia nao e "
                     "dinheiro e nao entra no replay")}
