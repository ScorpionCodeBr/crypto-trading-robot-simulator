"""Shadow order intents from the live cycle (ruler R02, 2026-12-17).

What this is, exactly -- and what it is not.

The live strategy still trades directly: ``agente.rodar_ciclo`` (plus
the rulers and the tournament theses) moves cash and positions inline,
in a dozen branches, inside a pre-registered P1 sample. Refactoring
that path to emit intents and consume them back, mid-sample, would
risk changing which trades happen, in which order, at which size --
the sample would stop being evidence about anything, which is the
same reason faithful execution and the data breakers entered in
shadow (EXECUCAO_FIEL.md). So R02 does NOT close here.

What closes here is everything behind that gate that can be proven
without touching a decision:

1. **One contract** (``intencao.IntencaoOrdem``), with the reason,
   reference price and validity R02 names. The paper consumer
   (``execucao_simulada.executar``) reads it directly; the
   guard/adapter shape (``testnet.OrderIntent``) is produced only by
   ``para_testnet`` below.
2. **A live shadow tape.** After a cycle has already decided, traded
   and persisted, this module reconstructs one intent per trade the
   cycle actually made, from two independent records of that cycle:
   the decision rows (coin, action, price, reason, fee) and the
   position book before/after (the quantity that really moved). It
   writes ``intencoes_sombra.csv`` beside the model's state and
   touches no wallet, history or score. ``main.py`` calls it
   fail-open, like the other shadows: a shadow failure alerts and
   never kills the cycle it observes.
3. **Equivalence, checked -- not assumed.** An intent whose dollars
   do not reconcile with the quantity that moved and the fee that was
   recorded is written as ``divergente`` with both numbers; a trade
   with no quantity movement, a quantity movement with no trade, two
   trades in one coin in one cycle, or a position flip produce a
   named divergence instead of an invented intent. The oracle is the
   book and the recorded rows; no fee or sizing formula of the engine
   is re-run here to "confirm" itself.
4. **The guard's verdict on real intents.** Every shadow intent is
   projected and judged by the offline testnet guard (cycle-start
   cash, the coin's real prior position), and the refusal codes are
   recorded. This is already informative: several live theses buy
   slices above the guard's per-coin cap (``config.max_por_moeda_pct``,
   4%, while variants run 8% and tournament theses up to 12%), so the
   future robot could not place those intents as they stand. No risk
   number is changed or invented here -- the numbers are
   pre-registered at P2 (ruler R03); the tape just stops the mismatch
   being a surprise then.

Two honest limits, declared in every row (``origem``):

- The intent is reconstructed AFTER the trade, so its validity
  window (cycle time + the contract's 600s) is what the intent would
  have carried, not proof the strategy emitted it beforehand. The
  remaining R02 step is exactly that emission, in a new sample or
  behind a dated decision, with this tape as the equivalence oracle
  the refactor must reproduce trade for trade.
- ``historico.csv`` alone could not have built these intents: a short
  close records ``valor_usd`` as the absolute P&L (or, on a stop, the
  buy-back cost with fee), never the notional, and no row records
  quantity. The before/after book is what makes the close exact;
  offline replay of the committed history would have had to guess,
  which is why this runs in the cycle, in shadow, instead.

Paper trading only: no network, no key, no account, no order. The
guard judged here is the offline one; a new short is refused by it
while funding is unverified, and nothing here reopens shorts.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

from simulador.config import DEFAULT_CONFIG, Config
from simulador.data import SIMBOLOS_BINANCE
from simulador.intencao import (IntencaoOrdem, motivo_recusa_vigencia,
                                validade_de)
from simulador.testnet import GuardContext, OrderIntent, validate_order_intent

ACOES_TRADE = ("compra", "venda", "short")
ORIGEM = "sombra_pos_ciclo"

_CAMPOS = ["quando", "ciclo", "modelo", "id_cliente", "moeda", "simbolo",
           "acao_historico", "lado", "tipo", "reduzir_apenas", "valor_usd",
           "preco_referencia", "quantidade_alvo", "quantidade_antes",
           "quantidade_depois", "quantidade_observada",
           "valor_historico_usd", "taxas_usd", "valida_ate",
           "equivalencia", "guarda_testnet", "guarda_contexto",
           "origem", "motivo", "nota"]


def para_testnet(intencao: IntencaoOrdem, agora: str | None = None,
                 simbolos: dict | None = None,
                 por_quantidade: bool = False) -> OrderIntent:
    """Project the one contract onto the guard/adapter shape.

    Refuses, loudly, what it would otherwise have to guess: an
    undeclared reduce-only flag, a coin with no known symbol, and --
    when ``agora`` is given -- an expired or validity-less signal.
    Declared loss by default: a close travels at its
    reference-price notional and the exact ``quantidade_alvo`` stays
    on the canonical intent -- the LIVE shadow shape, untouched
    mid-sample. ``por_quantidade=True`` (2026-12-18, the offline
    P2 chain) carries the target quantity into the guard shape so
    lot filters floor it and name the dust; the caller's context
    must then report the position quantity, and a close with no
    target quantity is refused, never guessed.
    """
    if agora is not None:
        recusa = motivo_recusa_vigencia(intencao, agora)
        if recusa:
            raise ValueError(recusa)
    if intencao.reduzir_apenas is None:
        raise ValueError(
            "reduzir_apenas nao declarado: a projecao nao adivinha se "
            "a intencao abre ou fecha risco")
    simbolo = (simbolos or SIMBOLOS_BINANCE).get(intencao.moeda)
    if not simbolo:
        raise ValueError(
            f"moeda sem simbolo conhecido: {intencao.moeda!r} "
            "(falha fechada, nenhum simbolo e inventado)")
    quantidade = None
    if por_quantidade and intencao.reduzir_apenas:
        alvo = intencao.quantidade_alvo
        if not _numero_finito(alvo) or alvo <= 0:
            raise ValueError(
                "quantidade_alvo ausente: fechamento por quantidade "
                "sem quantidade exata nao e adivinhado")
        from decimal import Decimal
        quantidade = format(Decimal(str(alvo)).normalize(), "f")
    return OrderIntent(
        side="buy" if intencao.lado == "comprar" else "sell",
        symbol=simbolo,
        notional_usd=float(intencao.valor_usd),
        reference=intencao.id_cliente,
        reduce_only=intencao.reduzir_apenas,
        short=intencao.tipo == "short",
        leverage=1.0, quantity=quantidade)


def _numero_finito(valor) -> bool:
    try:
        return not isinstance(valor, bool) \
            and isinstance(valor, (int, float)) and math.isfinite(valor)
    except OverflowError:
        return False


def _quantidade(posicoes: dict, moeda: str) -> float | None:
    """The booked quantity, 0.0 when there is no position, or None
    when a position EXISTS with a quantity no wallet can hold.

    Until 2026-12-18 a NaN/text quantity read as 0.0 here: a NaN
    position before AND after produced no divergence at all, and a
    position that became NaN beside a sell row invented a clean
    full close, equivalencia="ok". Corruption is a named divergence,
    never an empty book."""
    pos = (posicoes or {}).get(moeda)
    if not pos:
        return 0.0
    if not isinstance(pos, dict) or not _numero_finito(pos.get("qtd")):
        return None
    return float(pos["qtd"])


def _tolerancia_usd(preco: float) -> float:
    # Cents on the recorded dollars/fee, plus the book's 6-decimal
    # quantity rounding at this price (half a micro-coin of a
    # six-figure coin is real cents). Nothing larger is forgiven.
    return 0.02 + abs(preco) * 1e-6


def intencoes_do_ciclo(*, modelo: str, ciclo: int, agora: str,
                       decisoes: list[dict], posicoes_antes: dict,
                       posicoes_depois: dict) -> dict:
    """One intent per trade the cycle made, or a named divergence.

    Pure: reads the decision rows and the before/after book, moves
    nothing. Returns ``{"intencoes": [(IntencaoOrdem, evidencia)],
    "divergencias": [dict]}`` where the evidence carries the observed
    quantities and whether the dollars reconcile.
    """
    trades: dict[str, list[dict]] = {}
    for decisao in decisoes:
        if decisao.get("acao") in ACOES_TRADE and decisao.get("moeda"):
            trades.setdefault(decisao["moeda"], []).append(decisao)
    moedas = sorted(set(trades) | set(posicoes_antes or {})
                    | set(posicoes_depois or {}))
    intencoes, divergencias = [], []

    def divergir(moeda, nota, decisao=None):
        divergencias.append({
            "moeda": moeda, "nota": nota,
            "acao_historico": (decisao or {}).get("acao", ""),
            "motivo": (decisao or {}).get("motivo", ""),
            "preco_referencia": (decisao or {}).get("preco", ""),
            "valor_historico_usd": (decisao or {}).get("valor_usd", ""),
            "taxas_usd": (decisao or {}).get("taxas_usd", ""),
            "quantidade_antes": _quantidade(posicoes_antes, moeda),
            "quantidade_depois": _quantidade(posicoes_depois, moeda),
        })

    for moeda in moedas:
        antes = _quantidade(posicoes_antes, moeda)
        depois = _quantidade(posicoes_depois, moeda)
        if antes is None or depois is None:
            divergir(moeda, "quantidade corrompida no livro (NaN/texto/"
                            "bool/ausente numa posicao aberta); nenhuma "
                            "intencao e inventada sobre ela",
                     (trades.get(moeda) or [None])[0])
            continue
        delta = round(depois - antes, 10)
        linhas = trades.get(moeda, [])
        if not linhas:
            if delta:
                divergir(moeda, f"quantidade moveu {delta:g} sem trade "
                                "registrado no ciclo; nenhuma intencao "
                                "e inventada")
            continue
        if len(linhas) > 1:
            divergir(moeda, f"{len(linhas)} trades na mesma moeda no "
                            "mesmo ciclo: o livro antes/depois nao separa "
                            "os tamanhos, nenhuma intencao e chutada",
                     linhas[0])
            continue
        decisao = linhas[0]
        acao = decisao["acao"]
        preco = decisao.get("preco")
        if not (_numero_finito(preco) and preco > 0):
            divergir(moeda, f"preco do trade invalido ({preco!r})", decisao)
            continue
        if not delta:
            divergir(moeda, "trade registrado sem movimento de "
                            "quantidade no livro", decisao)
            continue
        if antes and depois and (antes > 0) != (depois > 0):
            divergir(moeda, f"posicao virou de sinal ({antes:g} -> "
                            f"{depois:g}): nao e uma intencao unica",
                     decisao)
            continue

        bruto_valor = decisao.get("valor_usd")
        bruto_taxas = decisao.get("taxas_usd")
        bruto_valor = 0.0 if bruto_valor is None else bruto_valor
        bruto_taxas = 0.0 if bruto_taxas is None else bruto_taxas
        if not (_numero_finito(bruto_valor)
                and _numero_finito(bruto_taxas) and bruto_taxas >= 0):
            # Every comparison with NaN is False, so NaN dollars or a
            # NaN fee RECONCILED (equivalencia="ok", a NaN-notional
            # intent the cohort would then judge), a -100 "fee" made
            # US$ 300 explain US$ 400 of coins, and text crashed the
            # shadow outright (measured 2026-12-18).
            divergir(moeda, f"dolares do trade invalidos (valor="
                            f"{bruto_valor!r}, taxas={bruto_taxas!r}); "
                            "NaN nao reconcilia e taxa negativa nao "
                            "explica moeda nenhuma", decisao)
            continue
        valor_historico = float(bruto_valor)
        taxas = float(bruto_taxas)
        observada = abs(delta)
        nota = ""
        if acao == "compra" and delta > 0 and antes >= 0:
            lado, tipo, reduzir = "comprar", "long", False
            valor, alvo = valor_historico, None
            # Fee inside the committed dollars (the live accounting):
            # committed - fee must be the quantity that arrived.
            esperado = valor - taxas
        elif acao == "short" and delta < 0 and antes == 0:
            lado, tipo, reduzir = "vender", "short", False
            valor, alvo = valor_historico, None
            esperado = valor - taxas
        elif acao == "venda" and antes > 0 and delta < 0:
            lado, tipo, reduzir = "vender", "long", True
            valor, alvo = round(observada * preco, 2), observada
            # The history records the NET proceeds; net + fee must be
            # the gross quantity that left. A tournament trim that
            # deletes sub-minimum dust fails this on purpose.
            esperado = valor_historico + taxas
        elif acao == "venda" and antes < 0 and delta > 0:
            lado, tipo, reduzir = "comprar", "short", True
            valor, alvo = round(observada * preco, 2), observada
            esperado = None
            nota = ("valor_usd do historico nao e o nocional neste "
                    "fechamento de short (|P&L|, ou recompra+taxa no "
                    "stop); o nocional vem da quantidade do livro")
        else:
            divergir(moeda, f"acao {acao!r} incompativel com o livro "
                            f"({antes:g} -> {depois:g})", decisao)
            continue

        bruto_observado = observada * preco
        equivalencia = "ok"
        if esperado is not None and abs(esperado - bruto_observado) \
                > _tolerancia_usd(preco):
            equivalencia = "divergente"
            nota = (f"dolares nao reconciliam: registro implica "
                    f"US$ {esperado:.2f}, quantidade que moveu vale "
                    f"US$ {bruto_observado:.2f} ao preco de referencia"
                    + (f"; {nota}" if nota else ""))
        intencao = IntencaoOrdem(
            id_cliente=f"c{ciclo}-{modelo}-{moeda}",
            moeda=moeda, lado=lado, valor_usd=round(float(valor), 2),
            preco_referencia=float(preco), tipo=tipo,
            motivo=str(decisao.get("motivo", "")), modelo=modelo,
            reduzir_apenas=reduzir, quantidade_alvo=alvo,
            emitida_em=agora, valida_ate=validade_de(agora))
        intencoes.append((intencao, {
            "acao_historico": acao, "quantidade_antes": antes,
            "quantidade_depois": depois,
            "quantidade_observada": observada,
            "valor_historico_usd": valor_historico, "taxas_usd": taxas,
            "equivalencia": equivalencia, "nota": nota}))
    return {"intencoes": intencoes, "divergencias": divergencias}


def veredito_guarda(intencao: IntencaoOrdem, *, agora: str,
                    caixa_inicio_usd: float, posicao_antes_usd: float,
                    config: Config = DEFAULT_CONFIG,
                    kill_switch_active: bool = False,
                    valor_atual_usd: float | None = None) -> str:
    """``ok`` or the offline guard's refusal codes, comma-joined.

    Cycle-start cash is the declared context: the shadow does not
    re-run the cycle's cash sequence (that would be a second
    accounting), so a reserve-floor pass here is necessary, not
    sufficient. Per-coin cap, shorts, kill switch and the
    reduce-only bound read the coin's real prior position.
    """
    try:
        projetada = para_testnet(intencao, agora=agora)
    except ValueError as erro:
        return f"projecao_recusada: {erro}"
    # R03 wiring (2026-12-18): judge the intent against THIS model's
    # registered cap/reserve (limites_pre_trade), not the guard's old
    # global 4% default, which refused 3 of the tape's first 7 legal
    # buys. Shadow only -- no decision, size or sample changes. An
    # unknown model keeps the historical context, named by the tape.
    try:
        from simulador.limites_pre_trade import limites_do_modelo
        contexto = limites_do_modelo(
            intencao.modelo, config=config,
            valor_atual_usd=valor_atual_usd).contexto_guarda(
                caixa_usd=max(float(caixa_inicio_usd), 0.0),
                posicao_existente_usd=abs(float(posicao_antes_usd)),
                kill_switch_ativo=kill_switch_active)
    except (ValueError, KeyError):
        contexto = GuardContext(
            cash_usd=max(float(caixa_inicio_usd), 0.0),
            existing_position_usd=abs(float(posicao_antes_usd)),
            kill_switch_active=kill_switch_active, config=config)
    veredito = validate_order_intent(projetada, contexto)
    return "ok" if veredito.ok else ",".join(veredito.codes)


def registrar_intencoes_sombra(caminho: Path, *, modelo: str, ciclo: int,
                               agora: str, decisoes: list[dict],
                               posicoes_antes: dict, posicoes_depois: dict,
                               caixa_inicio_usd: float,
                               config: Config = DEFAULT_CONFIG,
                               valor_atual_usd: float | None = None) -> dict:
    """Append this cycle's shadow intents/divergences, idempotently.

    A cycle with no trade and no divergence writes nothing (the tape
    is trades, not a heartbeat -- cycle health has its own record).
    Re-recording the same cycle adds nothing: ids are deterministic
    and already-present ids are skipped.
    """
    resultado = intencoes_do_ciclo(
        modelo=modelo, ciclo=ciclo, agora=agora, decisoes=decisoes,
        posicoes_antes=posicoes_antes, posicoes_depois=posicoes_depois)
    linhas = []
    recusadas = 0
    for intencao, evidencia in resultado["intencoes"]:
        guarda = veredito_guarda(
            intencao, agora=agora, caixa_inicio_usd=caixa_inicio_usd,
            posicao_antes_usd=evidencia["quantidade_antes"]
            * intencao.preco_referencia, config=config,
            valor_atual_usd=valor_atual_usd)
        recusadas += guarda != "ok"
        linhas.append({
            "quando": agora, "ciclo": ciclo, "modelo": modelo,
            "id_cliente": intencao.id_cliente, "moeda": intencao.moeda,
            "simbolo": SIMBOLOS_BINANCE.get(intencao.moeda, ""),
            "lado": intencao.lado, "tipo": intencao.tipo,
            "reduzir_apenas": intencao.reduzir_apenas,
            "valor_usd": intencao.valor_usd,
            "preco_referencia": intencao.preco_referencia,
            "quantidade_alvo": intencao.quantidade_alvo or "",
            "valida_ate": intencao.valida_ate,
            "guarda_testnet": guarda,
            "guarda_contexto": "caixa_do_inicio_do_ciclo",
            "origem": ORIGEM, "motivo": intencao.motivo, **evidencia})
    for divergencia in resultado["divergencias"]:
        linhas.append({
            "quando": agora, "ciclo": ciclo, "modelo": modelo,
            "id_cliente": f"c{ciclo}-{modelo}-{divergencia['moeda']}"
                          "-divergencia",
            "simbolo": SIMBOLOS_BINANCE.get(divergencia["moeda"], ""),
            "equivalencia": "divergente", "origem": ORIGEM,
            **divergencia})
    gravadas = 0
    if linhas:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        # Bounded tail, not the whole growing tape every cycle
        # (fitas_idempotentes.py): re-recording a cycle happens on
        # its retry, whose rows are the tail, and an instant older
        # than that is refused by the wallet guard before this runs.
        from simulador.fitas_idempotentes import linhas_cauda_csv
        existentes = {r.get("id_cliente")
                      for r in linhas_cauda_csv(caminho)}
        novas = [l for l in linhas if l["id_cliente"] not in existentes]
        if novas:
            novo = not caminho.exists()
            with caminho.open("a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=_CAMPOS,
                                   extrasaction="ignore")
                if novo:
                    w.writeheader()
                for linha in novas:
                    w.writerow({c: linha.get(c, "") for c in _CAMPOS})
            gravadas = len(novas)
    return {"intencoes": len(resultado["intencoes"]),
            "divergencias": len(resultado["divergencias"]),
            "guarda_recusou": recusadas, "gravadas": gravadas,
            "origem": ORIGEM}
