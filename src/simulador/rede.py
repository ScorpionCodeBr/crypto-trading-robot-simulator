"""Rate-limit and ban policy for public market-data requests.

One rule, applied everywhere data is fetched (2026-12-17, execution
front; fictitious money only, public read-only endpoints, no key):

- HTTP 429 (rate limited): wait AT LEAST as long as the provider
  asked (`Retry-After`), with exponential backoff when it asks for
  nothing. Never retry earlier than `Retry-After` — capping the wait
  at 60s, as the old code did, means retrying inside the window the
  provider just closed. If the asked wait exceeds this cycle's
  budget, do not retry at all this cycle: stopping is always allowed,
  retrying early never is.
- HTTP 418 (IP banned for ignoring limits): STOP talking to that
  provider for the rest of the cycle. No retry, no secondary route,
  no workaround of any kind. The old code treated 418 exactly like
  429 and retried after at most 60s, which is how a short ban becomes
  a long one.
- A limit is per-IP, not per-coin: when it persists, the whole source
  stops for the cycle instead of hammering the next coin.

This module is pure policy (no I/O, no sleeping): callers pass the
status/headers/attempt and receive a decision, so every branch is
unit-testable without a network. Generic on purpose — no provider
name or endpoint lives here.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

# How long one hourly cycle may spend waiting on a single provider
# before giving up for the cycle. This caps OUR patience, never the
# provider's asked wait: a Retry-After above it means "stop", not
# "retry at the cap".
ORCAMENTO_ESPERA_S = 120.0
ESPERA_BASE_S = 10.0     # first backoff when Retry-After is absent
ESPERA_MAXIMA_BACKOFF_S = 120.0


@dataclass(frozen=True)
class DecisaoRede:
    acao: str            # "tentar_de_novo" | "parar_fonte" | "seguir"
    espera_s: float = 0.0
    motivo: str = ""


def ler_retry_after(headers: dict | None,
                   agora: datetime | None = None) -> float | None:
    """`Retry-After` in seconds, or None when absent/unreadable.

    Accepts both legal forms: delta-seconds ("120") and an HTTP-date.
    An unreadable header returns None (caller falls back to backoff)
    instead of raising inside a data cycle; a date in the past or a
    negative value means the window is already open (0.0).
    """
    if not headers:
        return None
    bruto = None
    for chave, valor in headers.items():          # headers are case-insensitive
        if str(chave).lower() == "retry-after":
            bruto = str(valor).strip()
            break
    if not bruto:
        return None
    try:
        return max(0.0, float(bruto))
    except ValueError:
        pass
    try:
        quando = parsedate_to_datetime(bruto)
    except (TypeError, ValueError):
        return None
    if quando is None:
        return None
    if quando.tzinfo is None:
        quando = quando.replace(tzinfo=timezone.utc)
    agora = agora or datetime.now(timezone.utc)
    return max(0.0, (quando - agora).total_seconds())


def backoff_s(tentativa: int, jitter: float = 0.0) -> float:
    """Exponential backoff for attempt 0, 1, 2, ... (10s, 20s, 40s...).

    `jitter` is an injected fraction in [0, 1] (tests pass 0; a caller
    that wants decorrelation passes a random draw) adding up to +25%.
    Jitter only ever ADDS wait — it must never shorten a provider's
    asked window.
    """
    base = min(ESPERA_BASE_S * (2 ** max(0, tentativa)),
               ESPERA_MAXIMA_BACKOFF_S)
    return base * (1.0 + 0.25 * min(1.0, max(0.0, jitter)))


def decidir(status: int, headers: dict | None = None, tentativa: int = 0,
            max_tentativas: int = 3,
            orcamento_s: float = ORCAMENTO_ESPERA_S,
            jitter: float = 0.0,
            agora: datetime | None = None) -> DecisaoRede:
    """What to do after one HTTP response from a data provider.

    `tentativa` is the 0-based attempt that just failed. Any status
    other than 429/418 is "seguir" (the caller's normal handling,
    including raise_for_status, decides).
    """
    if status == 418:
        espera = ler_retry_after(headers, agora)
        detalhe = (f" provider asked {espera:.0f}s;" if espera else "")
        return DecisaoRede(
            "parar_fonte",
            motivo=("HTTP 418: IP banned by the data provider;" + detalhe +
                    " stopping this source for the cycle, no retry and "
                    "no workaround"))
    if status != 429:
        return DecisaoRede("seguir")
    pedida = ler_retry_after(headers, agora)
    # Retry-After is a floor, and so is our own backoff: measured
    # 2026-12-18, a 429 carrying "0", a negative value or a date in
    # the past waited 0s -- three immediate requests into a per-IP
    # limit that had just closed. Waiting longer than asked is
    # always allowed; retrying instantly never is.
    espera = max(pedida or 0.0, backoff_s(tentativa, jitter))
    if pedida is not None and pedida > orcamento_s:
        return DecisaoRede(
            "parar_fonte",
            motivo=(f"HTTP 429: Retry-After {pedida:.0f}s exceeds this "
                    f"cycle's {orcamento_s:.0f}s budget; stopping this "
                    "source for the cycle instead of retrying early"))
    if tentativa + 1 >= max_tentativas:
        return DecisaoRede(
            "parar_fonte",
            motivo=(f"HTTP 429 persisted for {max_tentativas} attempts; "
                    "the limit is per-IP, so the whole source stops "
                    "for the cycle"))
    return DecisaoRede("tentar_de_novo", espera_s=espera,
                       motivo=f"HTTP 429: waiting {espera:.0f}s "
                              f"(Retry-After respected)")
