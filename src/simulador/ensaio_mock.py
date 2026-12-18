"""End-to-end mock rehearsal (ruler R19): one chain, no test glue.

2026-12-18. Decision -> intent -> pre-trade risk -> adapter (mock) ->
fills -> reconciliation -> panel, in one function, starting from a
plan the real decision code emitted (``intencao_primeiro.emitir_plano``)
-- never from hand-written intents pretending to be a strategy.

The chain, piece by piece, all of them the repository's own:

- **Intent -> adapter shape:** ``intencoes_sombra.para_testnet``,
  with the cycle time, so an expired or validity-less signal is
  refused before anything else sees it.
- **Pre-trade risk:** ``order_machine.OrderManager.submit`` runs the
  mandatory ``pre_trade_check`` (offline guard + exposure, size,
  mid-deviation, kill switch) under the limits the caller built the
  manager with. This module invents no risk number; the rehearsal's
  limits are explicit at the call site and are rehearsal numbers, not
  pre-registered P2 numbers (ruler R03).
- **Adapter:** injected, never constructed here. The gated adapter
  refuses to exist without P1 plus an express recorded decision
  (``exchange_adapter.py``), and this module will not fabricate either.
  The sanctioned rehearsal path is the in-memory mock transport with
  the tests' labelled synthetic fixture (``tests/_offline_exchange.py``);
  that is the declared limit of R19 -- a behaviour mock, infinite
  liquidity, scripted fills, no fee model, never testnet evidence.
- **Cash/exposure between intents:** conservative and declared. An
  opening intent that was not refused or rejected keeps its notional
  reserved -- including UNKNOWN, because a timeout may have executed
  -- so a later intent is judged against the worst book, not the
  hoped-for one. Only an explicit refusal/rejection releases it.
- **Reconciliation:** ``OrderManager.reconcile_with_exchange`` at the
  end; divergences are named and engage the kill switch by its own
  rule. UNKNOWN orders are listed in the report whether or not the
  books reconcile: reconciled is not resolved.
- **Panel:** ``formatar_ensaio`` (readable, Portuguese like the real
  panel) plus ``resumir_no_painel``, which materialises the fills as
  a state directory and reads it back through the real
  ``painel.resumir_modelo`` -- the same code the owner reads live.
  The mock charges no fees, so the materialised fees paid are 0 and
  labelled as the mock's limit, never presented as a cost estimate.

What the rehearsal cannot prove, stated: the plan assumed full fills
at reference prices (``intencao_primeiro`` docstring), so after a
partial fill, rejection or timeout the remaining intents are still
the cycle's wishes, judged conservatively -- a real venue would
re-plan the next cycle from the reconciled book. Prices, liquidity
and latency are scripted. Nothing here is market evidence, starts
P2, or touches a network, key or account; shorts stay suspended by
the guard itself.
"""
from __future__ import annotations

import csv
import json
from decimal import Decimal
from pathlib import Path

from simulador.config import Config
from simulador.intencoes_sombra import para_testnet
from simulador.order_machine import OrderState, reduce_only_intent_for
from simulador.testnet import GuardContext

_LIVRES = (OrderState.REFUSED_BEFORE_SEND, OrderState.REJECTED)


def _linha(intencao, record) -> dict:
    return {
        "id_cliente": intencao.id_cliente if intencao else record.intent.reference,
        "moeda": intencao.moeda if intencao else "",
        "simbolo": record.intent.symbol,
        "lado": record.intent.side,
        "reduzir_apenas": bool(record.intent.reduce_only),
        "valor_usd": float(record.intent.notional_usd),
        "preco_referencia": (intencao.preco_referencia if intencao
                             else float(record.decision_price_usd)),
        "motivo": intencao.motivo if intencao else "",
        "estado": record.state.value,
        "quantidade_executada": str(record.executed_qty),
        "quote_usd": str(record.quote_qty) if record.quote_qty else "0",
        "razoes": list(record.reasons),
        "client_order_id": record.client_order_id,
    }


def ensaiar_plano(plano, manager, *, config: Config,
                  antes_de_cada=None) -> dict:
    """Submit every intent of a real plan through risk and the adapter.

    ``antes_de_cada(indice, intencao)`` is the rehearsal script's hook
    (script the mock's next outcome, engage the kill switch); the
    chain itself does not know what will happen to an order.
    """
    if not plano.executavel:
        raise ValueError("plano nao executavel, ensaio recusado: "
                         + "; ".join(plano.motivos_recusa()))
    caixa = float(plano.caixa_inicio_usd)
    exposicao = sum(abs(p["qtd"]) * p["preco_medio"]
                    for p in plano.posicoes_inicio.values())
    linhas = []
    for indice, intencao in enumerate(plano.intencoes):
        if antes_de_cada is not None:
            antes_de_cada(indice, intencao)
        projetada = para_testnet(intencao, agora=plano.agora,
                                 por_quantidade=True)
        pos = plano.posicoes_inicio.get(intencao.moeda)
        contexto = GuardContext(
            cash_usd=max(caixa, 0.0),
            existing_position_usd=(abs(pos["qtd"])
                                   * intencao.preco_referencia
                                   if pos else 0.0),
            existing_position_quantity=(str(abs(pos["qtd"]))
                                        if pos else None),
            config=config)
        record = manager.submit(
            projetada, contexto,
            decision_price_usd=intencao.preco_referencia,
            mid_price_usd=intencao.preco_referencia,
            current_total_exposure_usd=exposicao)
        if record.state not in _LIVRES:
            if intencao.reduzir_apenas:
                exposicao = max(0.0, exposicao - intencao.valor_usd)
            else:
                caixa -= intencao.valor_usd      # UNKNOWN keeps it reserved
                exposicao += intencao.valor_usd
        linhas.append(_linha(intencao, record))
    return _fechar_relatorio(plano, manager, linhas)


def fechar_executado(ensaio: dict, plano, manager, *, indice: int,
                     referencia: str, config: Config) -> dict:
    """Operator close of what actually executed, through the same chain.

    ``order_machine.reduce_only_intent_for`` shapes it (a cancel is not
    a close); the kill switch never blocks it. Appends to the report
    and re-reconciles.
    """
    linha = ensaio["linhas"][indice]
    record = manager.records[linha["client_order_id"]]
    preco = linha["preco_referencia"]
    fechamento = reduce_only_intent_for(record, referencia, preco)
    novo = manager.submit(
        fechamento,
        GuardContext(cash_usd=max(ensaio["caixa_inicio_usd"], 0.0),
                     existing_position_usd=fechamento.notional_usd,
                     existing_position_quantity=fechamento.quantity,
                     config=config),
        decision_price_usd=preco, mid_price_usd=preco,
        current_total_exposure_usd=0.0)
    extra = _linha(None, novo)
    extra["moeda"] = linha["moeda"]
    extra["motivo"] = "operator reduce-only close of the executed quantity"
    return _fechar_relatorio(plano, manager, ensaio["linhas"] + [extra])


def _fechar_relatorio(plano, manager, linhas) -> dict:
    reconciliacao = manager.reconcile_with_exchange()
    return {
        "modelo": plano.modelo, "ciclo": plano.ciclo, "agora": plano.agora,
        "caixa_inicio_usd": float(plano.caixa_inicio_usd),
        "linhas": linhas,
        "desconhecidas": [l["id_cliente"] for l in linhas
                          if l["estado"] == OrderState.UNKNOWN.value],
        "reconciliacao_ok": reconciliacao.ok,
        "divergencias": list(reconciliacao.divergences),
        "kill_switch_ativo": manager.kill_switch.is_active(),
        "limite": ("mock de comportamento: liquidez infinita, fills "
                   "roteirizados, sem modelo de taxas; nao e evidencia "
                   "de testnet nem de mercado"),
    }


def formatar_ensaio(ensaio: dict) -> str:
    """Readable rehearsal panel (Portuguese, like painel.py)."""
    linhas = [f"Ensaio ponta a ponta (mock) — {ensaio['modelo']}, "
              f"ciclo {ensaio['ciclo']}, {ensaio['agora']}",
              f"Caixa inicial: US$ {ensaio['caixa_inicio_usd']:,.2f}"]
    for l in ensaio["linhas"]:
        linhas.append(
            f"  {l['moeda'] or l['simbolo']}: {l['lado']} "
            f"US$ {l['valor_usd']:,.2f} @ {l['preco_referencia']} -> "
            f"{l['estado']}, executado {l['quantidade_executada']} "
            f"(US$ {l['quote_usd']})"
            + (f" [{'; '.join(r.split(':')[0] for r in l['razoes'])}]"
               if l["razoes"] else ""))
    linhas.append(
        "Reconciliacao: " + ("limpa" if ensaio["reconciliacao_ok"]
                             else "; ".join(ensaio["divergencias"])))
    if ensaio["desconhecidas"]:
        linhas.append("UNKNOWN (reconciliado nao e resolvido; so o "
                      "operador resolve, nunca reenvio automatico): "
                      + ", ".join(ensaio["desconhecidas"]))
    linhas.append(f"Kill switch: {'ATIVO' if ensaio['kill_switch_ativo'] else 'livre'}")
    linhas.append(f"Limite: {ensaio['limite']}")
    return "\n".join(linhas)


def resumir_no_painel(ensaio: dict, pasta: Path, config: Config) -> dict:
    """Materialise the fills and read them through the real panel.

    Only executed quantity moves the book: a partial fill is a partial
    position, an UNKNOWN order is not a position (and stays named in
    the report), a rejection is nothing. Mock fees are 0 by the mock's
    own limit.
    """
    from simulador.painel import resumir_modelo

    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    caixa = Decimal(str(ensaio["caixa_inicio_usd"]))
    posicoes: dict = {}
    historico = []
    for l in ensaio["linhas"]:
        qtd = Decimal(l["quantidade_executada"])
        if qtd <= 0 or not l["moeda"]:
            continue
        quote = Decimal(l["quote_usd"])
        pos = posicoes.setdefault(l["moeda"], {"qtd": Decimal(0),
                                               "custo": Decimal(0)})
        if l["lado"] == "buy":
            caixa -= quote
            pos["qtd"] += qtd
            pos["custo"] += quote
        else:
            caixa += quote
            pos["custo"] -= (pos["custo"] * qtd / pos["qtd"]
                             if pos["qtd"] else Decimal(0))
            pos["qtd"] -= qtd
        historico.append({"quando": ensaio["agora"], "moeda": l["moeda"],
                          "acao": "compra" if l["lado"] == "buy" else "venda",
                          "preco": l["preco_referencia"], "score": 0.0,
                          "motivo": l["motivo"], "taxas_usd": 0.0,
                          "valor_usd": float(quote)})
    abertas = {m: {"qtd": float(p["qtd"]),
                   "preco_medio": float(p["custo"] / p["qtd"])}
               for m, p in posicoes.items() if p["qtd"] > 0}
    precos = {h["moeda"]: h["preco"] for h in historico}
    valor = float(caixa) + sum(p["qtd"] * precos[m]
                               for m, p in abertas.items())
    (pasta / "estado.json").write_text(json.dumps({
        "caixa_usd": round(float(caixa), 2), "posicoes": abertas,
        "ciclos": ensaio["ciclo"], "trades": len(historico),
        "funding_acumulado_usd": 0.0, "cooldowns": {}}), encoding="utf-8")
    for nome, linhas in (
            ("historico.csv", historico),
            ("evolucao.csv", [{"quando": ensaio["agora"],
                               "caixa_usd": round(float(caixa), 2),
                               "valor_total_usd": round(valor, 2),
                               "retorno_pct": 0.0, "posicoes": ";".join(abertas),
                               "trades_total": len(historico),
                               "taxas_acumuladas_usd": 0.0,
                               "funding_acumulado_usd": 0.0}])):
        if linhas:
            with (pasta / nome).open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(linhas[0]))
                w.writeheader()
                w.writerows(linhas)
    resumo = resumir_modelo(ensaio["modelo"], pasta, config)
    resumo["taxas_pagas_nota"] = "0 = o mock nao tem modelo de taxas"
    return resumo
