"""The single order-intent contract (ruler R02, 2026-12-17).

A strategy emits an intent -- what it wants, why, at which reference
price, and until when the signal may still be acted on -- never an
order. Before this module the repository had two unrelated intent
shapes: ``execucao_simulada.IntencaoOrdem`` (the faithful-execution
shadow) and ``testnet.OrderIntent`` (the offline guard / order
machine), and the live strategy emitted neither.

The unification chosen here, and why:

- ``IntencaoOrdem`` below is the ONE strategy-facing contract. It is
  the faithful-execution dataclass moved into a neutral module and
  extended with the fields R02 names (reason, validity) plus the
  fields a consumer cannot guess (model, reduce-only, exact target
  quantity on a close). ``execucao_simulada`` re-exports it, so the
  paper consumer keeps working unchanged -- and the live cycle can
  carry the contract in shadow WITHOUT importing the faithful
  execution model, which stays off inside the running P1 sample
  (``ATIVO_NO_VIVO = False``, EXECUCAO_FIEL.md).
- ``testnet.OrderIntent`` is not a second strategy contract any
  more: it is the downstream guard/order shape, produced only by
  projection from this contract (``intencoes_sombra.para_testnet``).
  It deliberately carries less (symbol, notional, flags); the
  projection is where a coin becomes a symbol and where an
  undeclared reduce-only flag is refused instead of guessed.

Sizing semantics, stated because the live books mix them:

- An OPENING intent is sized in dollars: ``valor_usd`` is the gross
  US$ the strategy commits (the live engine embeds the fee inside
  it), and ``quantidade_alvo`` is None -- the quantity is an outcome
  of execution, not part of the wish.
- A CLOSING (reduce-only) intent is sized in quantity:
  ``quantidade_alvo`` is the exact base quantity to close, and
  ``valor_usd`` is that quantity at the reference price. Closing by
  notional alone would leave dust or exceed the position the moment
  the price moves; consumers that only understand notional (the
  guard) get the reference-price notional, and that loss is declared
  at the projection, not hidden.

Paper trading only. An intent moves no money, names no account and
carries no key; nothing here talks to a network.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

# Signal validity for an hourly cycle: an intent older than this is
# stale and must be refused, not executed at a price its signal never
# saw. One source -- the faithful-execution shadow reads it too.
VALIDADE_PADRAO_S = 600.0


def instante(texto: str) -> datetime:
    """ISO-8601 text (``Z`` accepted) as an aware datetime."""
    momento = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento


@dataclass(frozen=True)
class IntencaoOrdem:
    """A strategy emits an intent, never an order (see module doc)."""
    id_cliente: str                 # deterministic: cycle+model+coin
    moeda: str
    lado: str                       # "comprar" | "vender"
    valor_usd: float                # notional intended, at reference price
    preco_referencia: float         # price the signal saw
    tipo: str = "long"              # "long" (spot fee) | "short" (futures fee)
    preco_limite: float | None = None
    taxa_maker_pct: float | None = None   # required for a limit intent
    idade_sinal_s: float = 0.0
    # R02 fields (2026-12-17). Defaults keep the older shadow callers
    # working, but an undeclared field is never guessed downstream:
    # the guard projection refuses ``reduzir_apenas=None`` and the
    # validity check refuses a missing ``valida_ate``.
    motivo: str = ""                # the strategy's own reason, verbatim
    modelo: str = ""                # which thesis/sleeve emitted it
    reduzir_apenas: bool | None = None   # True = close/trim, False = open
    quantidade_alvo: float | None = None  # exact quantity on a close
    emitida_em: str = ""            # ISO-8601, cycle time
    valida_ate: str = ""            # ISO-8601; after this, refuse

    def __post_init__(self):
        if self.lado not in ("comprar", "vender"):
            raise ValueError(f"lado invalido: {self.lado!r}")
        if self.tipo not in ("long", "short"):
            raise ValueError(f"tipo invalido: {self.tipo!r}")
        if not self.id_cliente:
            raise ValueError("id_cliente e obrigatorio (idempotencia)")
        if self.reduzir_apenas is not None \
                and not isinstance(self.reduzir_apenas, bool):
            raise ValueError("reduzir_apenas deve ser bool ou None")
        if self.quantidade_alvo is not None and not (
                isinstance(self.quantidade_alvo, (int, float))
                and not isinstance(self.quantidade_alvo, bool)
                and math.isfinite(self.quantidade_alvo)
                and self.quantidade_alvo > 0):
            raise ValueError("quantidade_alvo deve ser positiva e finita")
        if self.emitida_em and self.valida_ate \
                and instante(self.valida_ate) < instante(self.emitida_em):
            raise ValueError("valida_ate anterior a emitida_em")

    @property
    def abertura(self) -> bool | None:
        """True adds risk, False only reduces it, None undeclared."""
        if self.reduzir_apenas is None:
            return None
        return not self.reduzir_apenas


def validade_de(emitida_em: str,
                validade_s: float = VALIDADE_PADRAO_S) -> str:
    """The instant an intent emitted at ``emitida_em`` stops being
    actionable, as ISO-8601 text in the same offset."""
    return (instante(emitida_em) + timedelta(seconds=validade_s)).isoformat()


def motivo_recusa_vigencia(intencao: IntencaoOrdem, agora: str) -> str | None:
    """None while the intent may be acted on, else why it may not.

    Fail closed: an intent with no declared validity is refused, not
    treated as valid forever -- a signal from an hourly cycle acted
    on hours later is a different trade from the one that was judged.
    """
    if not intencao.valida_ate:
        return ("sem validade declarada: intencao sem valida_ate nunca "
                "e executavel (falha fechada)")
    if instante(agora) > instante(intencao.valida_ate):
        return (f"sinal vencido: valida ate {intencao.valida_ate}, "
                f"agora {agora} (decaimento de sinal)")
    return None
