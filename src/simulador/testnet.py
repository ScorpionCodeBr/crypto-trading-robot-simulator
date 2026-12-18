"""Offline safety guard for a future testnet execution layer (gate P2).

Preparation slice, 2026-12-16 (advance front approved by the owner
while the P1 evidence gate matures in market time). This module is
PURE and OFFLINE by construction:

- no network calls, no sockets, no HTTP client imports;
- no API key, secret, account or credential handling of any kind;
- no order placement — it only answers "would this endpoint / this
  order intent be allowed?" with structured reasons.

It exists so that, when P2 (mandatory testnet, only after P1, at
least 14 days — PORTAO.md) eventually starts, the execution layer is
born behind a fail-closed guard instead of growing one later. The
owner's account/identity verification and any testnet key are a
later real-person step; nothing here starts, requests or assumes
them. Mainnet is rejected by allowlist, not by denylist: anything
that is not exactly a known testnet host is refused.

The guard enforces the same hard limits the simulator already lives
under (config.py): per-coin cap, stablecoin reserve floor, shorts
only in the configured shortable coins at the short cap with no
leverage, and — while ``config.funding_verificado`` is False (gate
P0.3) — no new shorts at all. It adds the P2 execution limits:
daily loss limit (portao.CRITERIOS.perda_diaria_max_pct) and a kill
switch, both of which block opening orders but never block
reduce-only (closing) orders: a safety switch must never trap a
position.

Validation never raises on bad caller input; it returns a
``ValidationResult`` with every reason found, each reason prefixed
with a stable machine-readable code (``"code: human explanation"``).
The only raising function is ``client_order_id``, which is a
programmer-error boundary: derive an id only from a validated
intent.
"""
from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
from urllib.parse import urlsplit

from .config import Config
from .portao import CRITERIOS

# --- Endpoint allowlist -------------------------------------------------
# Exactly these hosts, nothing else. The Binance demo hosts
# (demo-api / demo-fapi) are deliberately NOT included: they could
# not be verified offline at writing time, and an allowlist grows
# only with evidence, in a dated change. Mainnet hosts
# (api.binance.com, fapi.binance.com) and every lookalike fail the
# exact-match test by construction.
ALLOWED_TESTNET_HOSTS = {
    "testnet.binance.vision": "spot_testnet",
    "testnet.binancefuture.com": "futures_testnet",
}

# Shortable coin (config.short_moedas names) -> exchange symbol.
# Mirrors data.SIMBOLOS_BINANCE for the four shortable coins; kept
# local so this guard imports no price/network module. A coin name
# in config.short_moedas that is not in this map is NOT shortable
# through the guard (fail closed).
SHORTABLE_SYMBOLS = {
    "bitcoin": "BTCUSDT",
    "ethereum": "ETHUSDT",
    "binancecoin": "BNBUSDT",
    "solana": "SOLUSDT",
}

# \Z, never $: $ also matches before a trailing newline, which let
# "BTCUSDT\n" and "ref\n" through the guard (2026-12-18 hunt).
_SYMBOL_RE = re.compile(r"^[A-Z0-9]{2,12}(USDT|USDC)\Z")
_REFERENCE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
_PATH_RE = re.compile(r"^/[A-Za-z0-9._~/-]*\Z")


def is_valid_symbol(value) -> bool:
    """The guard's symbol shape, for layers that must re-check it."""
    return isinstance(value, str) and bool(_SYMBOL_RE.match(value))
_EPS = 1e-9  # float dust on dollar boundaries, never a real cent


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of a guard check: ok, or every reason it is not."""

    ok: bool
    reasons: tuple = ()
    environment: str | None = None  # endpoint checks only

    @property
    def codes(self) -> tuple:
        return tuple(r.split(":", 1)[0] for r in self.reasons)


def _reject(reasons, environment=None):
    return ValidationResult(ok=False, reasons=tuple(reasons),
                            environment=environment)


# --- Endpoint validation ------------------------------------------------

def validate_endpoint(url) -> ValidationResult:
    """Accept only an https URL on an allowlisted testnet host.

    Fail closed on: non-string/blank/padded input, non-https scheme,
    credentials in the URL, query string, fragment, non-443 port,
    IP-literal or lookalike/subdomain-spoof hosts, and paths with
    backslashes, percent-encoding, empty or ``..`` segments.
    """
    reasons = []
    if not isinstance(url, str) or not url:
        return _reject(["endpoint_not_a_url: endpoint must be a non-empty string"])
    if url != url.strip() or any(ord(c) <= 0x20 or ord(c) == 0x7F for c in url):
        reasons.append("endpoint_whitespace: whitespace/control characters are not allowed")
    if "\\" in url:
        reasons.append("endpoint_backslash: backslashes are not allowed")
    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port  # raises ValueError on a malformed port
    except ValueError:
        return _reject(reasons + ["endpoint_unparseable: URL could not be parsed"])

    if parts.scheme.lower() != "https":
        reasons.append("endpoint_not_https: only https endpoints are allowed")
    if parts.username is not None or parts.password is not None:
        reasons.append("endpoint_credentials: credentials in the URL are not allowed")
    if parts.query:
        reasons.append("endpoint_query: query strings are not allowed on a base endpoint")
    if parts.fragment:
        reasons.append("endpoint_fragment: fragments are not allowed")
    if port is not None and port != 443:
        reasons.append("endpoint_port: only the default https port (443) is allowed")

    environment = None
    if not host:
        reasons.append("endpoint_no_host: URL has no host")
    elif host in ALLOWED_TESTNET_HOSTS:
        environment = ALLOWED_TESTNET_HOSTS[host]
    else:
        # Covers mainnet, lookalikes (testnet.binance.vision.evil.example,
        # evil-testnet.binance.vision), trailing-dot hosts, IP literals
        # and punycode: exact match or nothing.
        reasons.append(
            "endpoint_not_allowlisted: host is not a known testnet host "
            "(mainnet and lookalike hosts are refused)")

    path = parts.path or ""
    if path not in ("", "/"):
        if not _PATH_RE.match(path) or "//" in path or ".." in path.split("/"):
            reasons.append("endpoint_path: path contains disallowed characters or segments")

    if reasons:
        return _reject(reasons)
    return ValidationResult(ok=True, reasons=(), environment=environment)


# --- Order-intent validation --------------------------------------------

@dataclass(frozen=True)
class OrderIntent:
    """One intended order, before any execution layer exists.

    ``side`` is "buy" or "sell". ``short`` marks the short book:
    sell + short + not reduce_only opens a short; buy + short +
    reduce_only closes one. ``reference`` is the caller's unique id
    for this decision (e.g. cycle + sleeve + coin): retrying the
    same decision reuses it (idempotency), a new decision must use
    a new one. ``leverage`` exists only to be refused above 1x —
    this project never uses leverage.
    """

    side: str
    symbol: str
    notional_usd: float
    reference: str
    reduce_only: bool = False
    short: bool = False
    leverage: float = 1.0
    # Quantity-shaped close (2026-12-18, DATED_QUEUE item 4): the
    # exact base quantity to close, as a decimal string (never a
    # float). Reduce-only only -- openings stay notional-shaped
    # because caps and the reserve floor are dollar rules. Sizing a
    # close by notional alone strands dust the moment the price
    # moves (executed 4 at 100, floored 400/110 = 3.63636) or
    # exceeds the position when it falls. None keeps the historical
    # notional shape byte for byte (the live shadow projection).
    # ``notional_usd`` still travels: it is the close at the
    # reference price, what the dollar bound and the panel read.
    quantity: str = None


@dataclass(frozen=True)
class GuardContext:
    """Wallet/risk state the intent is judged against (all US$)."""

    cash_usd: float
    existing_position_usd: float = 0.0  # current exposure in this coin
    loss_today_usd: float = 0.0         # positive = lost today
    kill_switch_active: bool = False
    config: Config = None               # defaults to Config()
    # Explicit model-registered long cap / reserve floor, in US$
    # (limites_pre_trade.py, 2026-12-18). None keeps the historical
    # config defaults (4% of initial capital per coin, 20% of
    # initial capital in reserve). They exist because the config 4%
    # is only the DEFAULT thesis slice: several frozen theses
    # register their own slice/cap (6-12% of initial capital, a 10%
    # or 80% cap on current value, 4x4% dip tranches) and the live
    # reserve floor is 20% of CURRENT value for every non-ruler
    # model, so judging them by the config defaults refused
    # strategy-legal orders (the R02 shadow tape showed it). The
    # caller must derive these from the model's registered numbers,
    # never pass a number invented at the call site.
    per_coin_cap_usd: float = None
    reserve_floor_usd: float = None
    # The position in base quantity (decimal string), required to
    # judge a quantity-shaped close: dollars cannot bound a quantity
    # once the price has moved, and an unbounded quantity refuses.
    existing_position_quantity: str = None


_INTENT_FIELDS = {"side", "symbol", "notional_usd", "reference",
                  "reduce_only", "short", "leverage", "quantity"}


def _is_number(value) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:      # 10**400: finite in theory, unusable here
        return False


def _coerce_intent(intent, reasons):
    """Accept an OrderIntent or a plain dict; anything else rejects."""
    if isinstance(intent, OrderIntent):
        return intent
    if isinstance(intent, dict):
        unknown = set(intent) - _INTENT_FIELDS
        if unknown:
            reasons.append(
                "intent_unknown_fields: unknown field(s) "
                + ", ".join(sorted(str(k) for k in unknown))
                + " (a typo must never silently drop a safety flag)")
            return None
        missing = {"side", "symbol", "notional_usd", "reference"} - set(intent)
        if missing:
            reasons.append("intent_missing_fields: missing "
                           + ", ".join(sorted(missing)))
            return None
        return OrderIntent(**intent)
    reasons.append("intent_wrong_type: intent must be an OrderIntent or dict")
    return None


def validate_order_intent(intent, context) -> ValidationResult:
    """Judge one order intent against caps, reserve and risk switches.

    Opening orders (open long / open short) face every limit.
    Reduce-only (closing) orders face only sanity checks — size,
    symbol, leverage, and not exceeding the existing position — so
    the kill switch, the daily loss limit and the reserve floor can
    never trap an open position.
    """
    reasons = []
    intent = _coerce_intent(intent, reasons)
    if intent is None:
        return _reject(reasons)
    if not isinstance(context, GuardContext):
        return _reject(["context_wrong_type: context must be a GuardContext"])
    config = context.config if context.config is not None else Config()
    if not isinstance(config, Config):
        return _reject(["config_wrong_type: context.config must be a Config"])

    # -- context sanity (bad state must fail closed, never guess) --
    capital = config.capital_inicial
    if not _is_number(capital) or capital <= 0:
        reasons.append("capital_invalid: capital must be a positive finite number")
        capital = None
    for name, value in (("cash_usd", context.cash_usd),
                        ("existing_position_usd", context.existing_position_usd),
                        ("loss_today_usd", context.loss_today_usd)):
        if not _is_number(value) or value < 0:
            reasons.append(f"context_{name}_invalid: must be a finite number >= 0")
    if not isinstance(context.kill_switch_active, bool):
        reasons.append("kill_switch_invalid: kill_switch_active must be a bool")
    if context.per_coin_cap_usd is not None and (
            not _is_number(context.per_coin_cap_usd)
            or context.per_coin_cap_usd <= 0):
        reasons.append("context_per_coin_cap_usd_invalid: must be a "
                       "positive finite number or None")
    if context.reserve_floor_usd is not None and (
            not _is_number(context.reserve_floor_usd)
            or context.reserve_floor_usd < 0):
        reasons.append("context_reserve_floor_usd_invalid: must be a "
                       "finite number >= 0 or None")
    for name in ("max_por_moeda_pct", "reserva_minima_stablecoin_pct", "short_pct"):
        value = getattr(config, name)
        if not _is_number(value) or not 0 < value <= 1:
            reasons.append(f"config_{name}_invalid: must be a fraction in (0, 1]")

    # -- intent sanity --
    side = intent.side.strip().lower() if isinstance(intent.side, str) else None
    if side not in ("buy", "sell"):
        reasons.append("side_invalid: side must be 'buy' or 'sell'")
        side = None
    symbol = intent.symbol if isinstance(intent.symbol, str) else None
    if symbol is None or not _SYMBOL_RE.match(symbol):
        reasons.append("symbol_invalid: symbol must look like BTCUSDT "
                       "(uppercase base + USDT/USDC quote)")
        symbol = None
    elif symbol[:-4] in ("USDT", "USDC"):
        reasons.append("symbol_is_stablecoin: the cash stablecoin is never traded")
        symbol = None
    notional = intent.notional_usd
    if not _is_number(notional) or notional <= 0:
        reasons.append("notional_invalid: notional_usd must be a positive finite number")
        notional = None
    if not isinstance(intent.reference, str) or not _REFERENCE_RE.match(intent.reference):
        reasons.append("reference_invalid: reference must be 1-64 chars of "
                       "[A-Za-z0-9._-] starting alphanumeric")
    for name in ("reduce_only", "short"):
        if not isinstance(getattr(intent, name), bool):
            reasons.append(f"{name}_invalid: {name} must be a bool")
    quantity = _exact_decimal(intent.quantity) \
        if intent.quantity is not None else None
    if intent.quantity is not None and (quantity is None or quantity <= 0):
        reasons.append("quantity_invalid: quantity must be a positive "
                       "exact decimal string")
        quantity = None
    position_quantity = _exact_decimal(context.existing_position_quantity) \
        if context.existing_position_quantity is not None else None
    if context.existing_position_quantity is not None and (
            position_quantity is None or position_quantity < 0):
        reasons.append("position_quantity_invalid: "
                       "existing_position_quantity must be an exact "
                       "decimal string >= 0")
        position_quantity = None
    if not _is_number(intent.leverage) or intent.leverage != 1.0:
        reasons.append("leverage_refused: leverage must be exactly 1x "
                       "(this project never uses leverage)")

    # -- position semantics: exactly four coherent combinations --
    opening = None  # True = adds risk, False = reduce-only close
    if side is not None and isinstance(intent.reduce_only, bool) \
            and isinstance(intent.short, bool):
        combo = (side, intent.short, intent.reduce_only)
        if combo in (("buy", False, False), ("sell", True, False)):
            opening = True
        elif combo in (("sell", False, True), ("buy", True, True)):
            opening = False
        else:
            reasons.append(
                "intent_incoherent: side/short/reduce_only do not describe "
                "open-long, close-long, open-short or close-short")

    if opening and intent.quantity is not None:
        reasons.append("quantity_only_for_reduce_only: openings are "
                       "notional-shaped (caps and reserve are dollar "
                       "rules); only a close is sized by quantity")
    if reasons or opening is None or notional is None or capital is None:
        return _reject(reasons)

    # -- reduce-only: may close at most what exists, nothing more --
    if not opening:
        if notional > context.existing_position_usd + _EPS:
            reasons.append(
                "reduce_only_exceeds_position: a closing order may not "
                "exceed the existing position (it would flip or grow it)")
        if quantity is not None:
            if position_quantity is None:
                reasons.append(
                    "position_quantity_unreported: a quantity-shaped "
                    "close needs existing_position_quantity; dollars "
                    "cannot bound a quantity once the price moved")
            elif quantity > position_quantity:
                reasons.append(
                    "reduce_only_quantity_exceeds_position: a closing "
                    "quantity may not exceed the position quantity "
                    "(it would flip or grow it)")
        return ValidationResult(ok=not reasons, reasons=tuple(reasons))

    # -- opening orders: risk switches first --
    if context.kill_switch_active:
        reasons.append("kill_switch_active: kill switch blocks new opening orders")
    daily_limit = capital * CRITERIOS.perda_diaria_max_pct / 100.0
    if context.loss_today_usd >= daily_limit - _EPS:
        reasons.append(
            "daily_loss_limit_reached: today's loss reached the daily "
            "limit; only closing orders are allowed")

    if intent.short:
        # Open short: shortable coin, funding gate, short cap.
        shortable = {SHORTABLE_SYMBOLS[c] for c in config.short_moedas
                     if c in SHORTABLE_SYMBOLS}
        if symbol not in shortable:
            reasons.append("short_not_shortable: shorts are allowed only in "
                           + ", ".join(sorted(shortable)))
        if not config.funding_verificado:
            reasons.append(
                "shorts_suspended_funding_unverified: new shorts stay "
                "suspended until funding is verified (gate P0.3)")
        cap = capital * config.short_pct
        if context.existing_position_usd + notional > cap + _EPS:
            reasons.append(
                "short_cap_exceeded: existing + new short exposure exceeds "
                "the per-short cap (short_pct of capital)")
    else:
        # Open long (buy): per-coin cap including what is already held,
        # and the stablecoin reserve floor on cash after the buy.
        cap = (capital * config.max_por_moeda_pct
               if context.per_coin_cap_usd is None
               else context.per_coin_cap_usd)
        if context.existing_position_usd + notional > cap + _EPS:
            reasons.append(
                "per_coin_cap_exceeded: existing + new exposure exceeds "
                "the per-coin cap (the model-registered cap when given, "
                "else max_por_moeda_pct of capital)")
        reserve_floor = (capital * config.reserva_minima_stablecoin_pct
                         if context.reserve_floor_usd is None
                         else context.reserve_floor_usd)
        if context.cash_usd - notional < reserve_floor - _EPS:
            reasons.append(
                "reserve_floor_breached: cash after this buy would fall "
                "below the stablecoin reserve floor")

    return ValidationResult(ok=not reasons, reasons=tuple(reasons))


# --- Idempotency --------------------------------------------------------

def client_order_id(intent) -> str:
    """Deterministic client order id for a validated intent.

    Same intent (including the same ``reference``) -> same id, so a
    retry after a timeout is recognised by the exchange instead of
    duplicating the order. Any field differing -> a different id.
    Charset/length are exchange-safe: ``simtn-`` + 24 hex chars.

    Raises ValueError on a malformed intent: deriving an id from
    unvalidated input is a programmer error, not caller data.
    """
    reasons = []
    coerced = _coerce_intent(intent, reasons)
    if coerced is None:
        raise ValueError("; ".join(reasons))
    intent = coerced
    side = intent.side.strip().lower() if isinstance(intent.side, str) else ""
    if side not in ("buy", "sell"):
        raise ValueError("side_invalid: side must be 'buy' or 'sell'")
    if not isinstance(intent.symbol, str) or not _SYMBOL_RE.match(intent.symbol):
        raise ValueError("symbol_invalid: symbol must look like BTCUSDT")
    if not _is_number(intent.notional_usd) or intent.notional_usd <= 0:
        raise ValueError("notional_invalid: notional_usd must be positive and finite")
    if not isinstance(intent.reference, str) or not _REFERENCE_RE.match(intent.reference):
        raise ValueError("reference_invalid: bad reference")
    if not isinstance(intent.reduce_only, bool) or not isinstance(intent.short, bool):
        raise ValueError("flags_invalid: reduce_only/short must be bools")
    if not _is_number(intent.leverage):
        raise ValueError("leverage_invalid: leverage must be a finite number")

    quantity = _exact_decimal(intent.quantity) \
        if intent.quantity is not None else None
    if intent.quantity is not None and (quantity is None or quantity <= 0):
        raise ValueError("quantity_invalid: quantity must be a "
                         "positive exact decimal string")
    canonical = "|".join([
        "sim-testnet-v1",
        side,
        intent.symbol,
        repr(float(intent.notional_usd)),
        intent.reference,
        "reduce_only" if intent.reduce_only else "opening",
        "short" if intent.short else "long",
        repr(float(intent.leverage)),
    ] + (["quantity=" + format(quantity.normalize(), "f")]
         if quantity is not None else []))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return "simtn-" + digest[:24]


# --- Unsigned order payload (rehearsal only) -----------------------------

def build_unsigned_order_payload(intent, context, endpoint_url) -> dict:
    """Translate a guard-approved intent into an unsigned payload.

    Advance-front slice (gate P2 preparation, 2026-12-16): the future
    testnet execution layer must never be able to shape an order that
    bypassed the guard, so this builder re-runs BOTH checks itself —
    endpoint allowlist and order-intent limits — and raises ValueError
    with the guard's reason codes if either refuses. Long-book orders
    belong on the spot testnet, short-book orders on the futures
    testnet; a mismatch is refused here even if each check alone
    would pass.

    The result is a rehearsal artifact, not a request: it carries no
    timestamp, no signature and no credential, and this module still
    makes no network call and places no order. ``notionalUsd`` is the
    rehearsal size in dollars; converting it to a base-asset quantity
    needs a live price and the exchange's lot filters, which belong to
    the real P2 layer (after P1, with the owner's testnet account) —
    inventing that conversion offline would rehearse the wrong thing.
    """
    endpoint = validate_endpoint(endpoint_url)
    if not endpoint.ok:
        raise ValueError("; ".join(endpoint.reasons))
    verdict = validate_order_intent(intent, context)
    if not verdict.ok:
        raise ValueError("; ".join(verdict.reasons))
    reasons = []
    coerced = _coerce_intent(intent, reasons)
    if coerced is None:  # unreachable after a passing verdict; fail closed
        raise ValueError("; ".join(reasons))
    intent = coerced

    expected = "futures_testnet" if intent.short else "spot_testnet"
    if endpoint.environment != expected:
        raise ValueError(
            "endpoint_book_mismatch: "
            + ("short-book orders belong on the futures testnet"
               if intent.short else
               "long-book orders belong on the spot testnet"))

    # Exact, never cent-rounded: f"{399.999:.2f}" is "400.00", an
    # order larger than the guard approved -- and flooring to cents
    # would leave dust behind on a reduce-only close (2026-12-18
    # hunt). Exact cents keep the familiar two-decimal spelling.
    approved = Decimal(str(float(intent.notional_usd)))
    scaled = approved * 100
    cents = int(scaled) if scaled == scaled.to_integral_value() else None
    notional_text = (f"{cents // 100}.{cents % 100:02d}"
                     if cents is not None
                     else format(approved.normalize(), "f"))
    payload = {
        "environment": endpoint.environment,
        "symbol": intent.symbol,
        "side": intent.side.strip().upper(),
        "type": "MARKET",
        "notionalUsd": notional_text,
        "reduceOnly": intent.reduce_only,
        "newClientOrderId": client_order_id(intent),
        "unsigned": True,
    }
    if intent.quantity is not None:
        # Not "quantity" yet: lot filters have not judged it. The
        # quantity builders floor it to the step and name the dust.
        payload["requestedQuantity"] = format(
            _exact_decimal(intent.quantity).normalize(), "f")
    if intent.short:
        payload["leverage"] = 1
    return payload


# --- Notional -> quantity conversion (rehearsal only) -------------------
#
# The payload builder above deliberately keeps size in dollars: turning
# dollars into a base-asset quantity needs a live price and the
# exchange's lot filters, which belong to the real P2 layer. This
# converter is the pure arithmetic half of that step, ready for P2:
# the caller must supply price and filters explicitly (fetched from
# the testnet exchangeInfo at P2 time); nothing here invents, caches
# or fetches them. Rounding is always DOWN to the step size, so the
# converted order can never exceed the guard-approved notional — the
# per-coin/short caps the guard checked stay true after conversion.


@dataclass(frozen=True)
class QuantityConversion:
    """Result of converting a guard-approved notional to a quantity.

    All fields are decimal strings (exchange-shaped, no float dust):
    ``quantity`` is a whole multiple of the step size,
    ``effective_notional_usd`` is quantity x price and never exceeds
    the approved notional, ``remainder_usd`` is the unspent difference
    (always >= 0 and smaller than one step's worth at the price).
    """

    quantity: str
    effective_notional_usd: str
    remainder_usd: str


def _as_decimal(name, value):
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{name}_invalid: must be a finite decimal number")
    try:
        dec = Decimal(str(value)) if isinstance(value, float) else Decimal(value)
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"{name}_invalid: must be a finite decimal number")
    if not dec.is_finite() or not _decimal_in_bounds(dec):
        raise ValueError(f"{name}_invalid: must be a finite decimal "
                         "number of sane magnitude")
    return dec


def _decimal_in_bounds(dec) -> bool:
    """Refuse absurd exponents/digit counts from external documents.

    ``1E+999999`` is a finite Decimal whose fixed-point spelling is a
    megabyte, and ``1E+1000000`` overflows the default context on
    first arithmetic (2026-12-18 hunt). Real prices, quantities and
    filters live far inside these bounds.
    """
    if dec == 0:
        return True
    tup = dec.as_tuple()
    return (len(tup.digits) <= 40 and tup.exponent >= -40
            and -30 <= dec.adjusted() <= 30)


def convert_notional_to_quantity(notional_usd, price_usd, step_size,
                                 min_qty="0", min_notional_usd="0"):
    """Convert an approved dollar notional to a base-asset quantity.

    Pure and offline: ``price_usd``, ``step_size``, ``min_qty`` and
    ``min_notional_usd`` are supplied by the caller (at P2, from the
    testnet's own filters); this function fetches and assumes nothing.
    Quantity is floored to a whole multiple of ``step_size`` so the
    effective notional never exceeds ``notional_usd``. Raises
    ValueError with a stable code when an input is invalid or the
    floored quantity falls below ``min_qty`` / ``min_notional_usd``
    (fail closed: a too-small order is refused, never rounded up
    past the guard-approved size).
    """
    notional = _as_decimal("notional_usd", notional_usd)
    price = _as_decimal("price_usd", price_usd)
    step = _as_decimal("step_size", step_size)
    min_q = _as_decimal("min_qty", min_qty)
    min_n = _as_decimal("min_notional_usd", min_notional_usd)
    if notional <= 0:
        raise ValueError("notional_usd_invalid: must be positive")
    if price <= 0:
        raise ValueError("price_usd_invalid: must be positive")
    if step <= 0:
        raise ValueError("step_size_invalid: must be positive")
    if min_q < 0:
        raise ValueError("min_qty_invalid: must be >= 0")
    if min_n < 0:
        raise ValueError("min_notional_usd_invalid: must be >= 0")

    # Exact rational floor: Decimal division rounds to the context's
    # 28 digits first, so 2.999...9 floored to 3 -- larger than the
    # approved notional, with a negative remainder (2026-12-18 hunt).
    steps = int(Fraction(notional) // (Fraction(price) * Fraction(step)))
    with localcontext() as ctx:
        ctx.prec = 200
        quantity = Decimal(steps) * step
        effective = quantity * price
    if quantity <= 0 or quantity < min_q:
        raise ValueError(
            "quantity_below_min_qty: floored quantity is below min_qty "
            "(refused, never rounded up past the approved notional)")
    if effective < min_n:
        raise ValueError(
            "quantity_below_min_notional: floored quantity is worth "
            "less than min_notional_usd at the supplied price")
    with localcontext() as ctx:
        ctx.prec = 200
        return QuantityConversion(
            quantity=format(quantity.normalize(), "f"),
            effective_notional_usd=format(effective.normalize(), "f"),
            remainder_usd=format((notional - effective).normalize(), "f"),
        )


def _size_payload(payload, price_usd, step_size, min_qty, min_notional_usd):
    """Size a guard-approved payload: notional, or exact quantity.

    A quantity-shaped close is floored to the lot step (never rounded
    up past the position), the sub-step remainder is named
    ``dustQuantity`` (a balance can be non-step after base-asset
    fees; hiding it would rehearse a close the venue never made),
    and a floored quantity below the filters refuses by name.
    ``remainderUsd`` is then the dust at the supplied price.
    """
    if "requestedQuantity" not in payload:
        conv = convert_notional_to_quantity(
            payload["notionalUsd"], price_usd, step_size,
            min_qty=min_qty, min_notional_usd=min_notional_usd)
        payload["quantity"] = conv.quantity
        payload["effectiveNotionalUsd"] = conv.effective_notional_usd
        payload["remainderUsd"] = conv.remainder_usd
        return payload
    requested = _as_decimal("quantity", payload["requestedQuantity"])
    price = _as_decimal("price_usd", price_usd)
    step = _as_decimal("step_size", step_size)
    min_q = _as_decimal("min_qty", min_qty)
    min_n = _as_decimal("min_notional_usd", min_notional_usd)
    if price <= 0:
        raise ValueError("price_usd_invalid: must be positive")
    if step <= 0:
        raise ValueError("step_size_invalid: must be positive")
    if min_q < 0:
        raise ValueError("min_qty_invalid: must be >= 0")
    if min_n < 0:
        raise ValueError("min_notional_usd_invalid: must be >= 0")
    steps = int(Fraction(requested) // Fraction(step))
    with localcontext() as ctx:
        ctx.prec = 200
        quantity = Decimal(steps) * step
        dust = requested - quantity
        effective = quantity * price
        if quantity <= 0 or quantity < min_q:
            raise ValueError(
                "quantity_below_min_qty: the close floored to the lot "
                "step is below min_qty (dust the venue will not take; "
                "refused by name, never rounded up)")
        if effective < min_n:
            raise ValueError(
                "quantity_below_min_notional: the close is worth less "
                "than min_notional_usd at the supplied price")
        payload["quantity"] = format(quantity.normalize(), "f")
        payload["dustQuantity"] = format(dust.normalize(), "f")
        payload["effectiveNotionalUsd"] = format(effective.normalize(), "f")
        payload["remainderUsd"] = format((dust * price).normalize(), "f")
    return payload


def build_unsigned_quantity_payload(intent, context, endpoint_url,
                                    price_usd, step_size,
                                    min_qty="0", min_notional_usd="0"):
    """Guard-approved rehearsal payload sized in base-asset quantity.

    Advance-front slice (gate P2 preparation, 2026-12-16): joins the
    two rehearsal halves — ``build_unsigned_order_payload`` re-runs
    both guard checks (endpoint allowlist + intent limits, book
    match) and ``convert_notional_to_quantity`` floors the approved
    notional to the caller-supplied lot filters. The result carries
    ``quantity`` (what the exchange would receive), the
    ``effectiveNotionalUsd`` that quantity is worth at the supplied
    price (never above the guard-approved notional) and the unspent
    ``remainderUsd``. Any guard or conversion refusal propagates as
    ValueError with its stable code; no payload is shaped for a
    refused order. Still a rehearsal artifact: unsigned, no
    timestamp, no credential, no network call, no order placed.
    Price and filters are caller-supplied (at P2, from the testnet's
    own exchangeInfo); nothing is fetched or assumed here.
    """
    payload = build_unsigned_order_payload(intent, context, endpoint_url)
    return _size_payload(payload, price_usd, step_size,
                         min_qty, min_notional_usd)


# --- exchangeInfo lot filters (rehearsal only) ---------------------------
#
# The converter above takes price and lot filters from the caller. At
# P2 those filters come from the testnet's own exchangeInfo response,
# whose per-symbol entry carries a "filters" list (LOT_SIZE with
# minQty/maxQty/stepSize; MIN_NOTIONAL with minNotional on spot or
# notional on futures; newer spot entries use NOTIONAL/minNotional).
# This extractor is the pure, offline half of reading that response:
# the caller supplies the already-fetched entry, nothing is fetched,
# cached or assumed here, and anything missing, duplicated or
# contradictory is refused (fail closed) instead of guessed — a
# guessed step size would rehearse an order the exchange rejects, or
# worse, one larger than the guard approved.

@dataclass(frozen=True)
class LotFilters:
    """Lot filters extracted from one exchangeInfo symbol entry.

    All fields are decimal strings exactly as validated: ``step_size``
    (> 0), ``min_qty`` / ``max_qty`` (max_qty None when the entry
    carries none), ``min_notional_usd`` and ``max_notional_usd``
    (None when the entry carries no maxNotional ceiling).
    """

    symbol: str
    step_size: str
    min_qty: str
    max_qty: str | None
    min_notional_usd: str
    max_notional_usd: str | None = None


def _filters_by_type(symbol_entry):
    """Validate one exchangeInfo entry's shell; return (symbol, by_type).

    Shared fail-closed front door for every filter extractor: a
    non-dict entry, an invalid symbol, a status other than TRADING, a
    malformed filters list or a duplicated filterType is refused
    before any filter value is read.
    """
    if not isinstance(symbol_entry, dict):
        raise ValueError("exchange_info_not_a_dict: symbol entry must be a dict")
    symbol = symbol_entry.get("symbol")
    if not isinstance(symbol, str) or not _SYMBOL_RE.match(symbol):
        raise ValueError("exchange_info_symbol_invalid: entry symbol must "
                         "look like BTCUSDT")
    if symbol_entry.get("status") != "TRADING":
        raise ValueError("exchange_info_not_trading: only a TRADING symbol "
                         "may be rehearsed")
    filters = symbol_entry.get("filters")
    if not isinstance(filters, list) or not all(
            isinstance(f, dict) for f in filters):
        raise ValueError("exchange_info_filters_invalid: filters must be "
                         "a list of dicts")
    by_type = {}
    for entry in filters:
        ftype = entry.get("filterType")
        if not isinstance(ftype, str) or not ftype:
            raise ValueError("exchange_info_filter_type_invalid: every "
                             "filter needs a filterType")
        if ftype in by_type:
            raise ValueError(f"exchange_info_filter_duplicated: {ftype} "
                             "appears twice; refusing to guess which wins")
        by_type[ftype] = entry
    return symbol, by_type


def extract_lot_filters(symbol_entry) -> LotFilters:
    """Extract lot filters from a caller-supplied exchangeInfo entry.

    Refuses (ValueError with a stable code): a non-dict entry, an
    invalid symbol, a status other than TRADING, a missing/duplicated
    LOT_SIZE filter, a missing min-notional filter, MIN_NOTIONAL and
    NOTIONAL disagreeing (minimum or maxNotional ceiling), and any
    non-decimal or incoherent value (step <= 0, negative mins,
    max_qty below min_qty, maxNotional below the minimum).
    """
    symbol, by_type = _filters_by_type(symbol_entry)

    lot = by_type.get("LOT_SIZE")
    if lot is None:
        raise ValueError("exchange_info_lot_size_missing: no LOT_SIZE "
                         "filter; step size is never assumed")
    step = _as_decimal("step_size", lot.get("stepSize"))
    min_q = _as_decimal("min_qty", lot.get("minQty"))
    max_q = (_as_decimal("max_qty", lot["maxQty"])
             if lot.get("maxQty") is not None else None)
    if step <= 0:
        raise ValueError("step_size_invalid: must be positive")
    if min_q < 0:
        raise ValueError("min_qty_invalid: must be >= 0")
    if max_q is not None and (max_q <= 0 or max_q < min_q):
        raise ValueError("max_qty_invalid: must be positive and >= min_qty")

    min_notional = None
    max_notional = None
    for ftype, keys in (("MIN_NOTIONAL", ("minNotional", "notional")),
                        ("NOTIONAL", ("minNotional",))):
        entry = by_type.get(ftype)
        if entry is None:
            continue
        raw = next((entry[k] for k in keys if entry.get(k) is not None),
                   None)
        value = _as_decimal("min_notional_usd", raw)
        if min_notional is not None and value != min_notional:
            raise ValueError("exchange_info_min_notional_disagrees: "
                             "MIN_NOTIONAL and NOTIONAL differ; "
                             "refusing to guess which wins")
        min_notional = value
        if entry.get("maxNotional") is not None:
            ceiling = _as_decimal("max_notional_usd",
                                   entry["maxNotional"])
            if max_notional is not None and ceiling != max_notional:
                raise ValueError(
                    "exchange_info_max_notional_disagrees: "
                    "MIN_NOTIONAL and NOTIONAL ceilings differ; "
                    "refusing to guess which wins")
            max_notional = ceiling
    if min_notional is None:
        raise ValueError("exchange_info_min_notional_missing: no "
                         "MIN_NOTIONAL/NOTIONAL filter; the minimum "
                         "is never assumed")
    if min_notional < 0:
        raise ValueError("min_notional_usd_invalid: must be >= 0")
    if max_notional is not None and (max_notional <= 0
                                     or max_notional < min_notional):
        raise ValueError("max_notional_usd_invalid: must be positive "
                         "and >= min_notional_usd")

    return LotFilters(
        symbol=symbol,
        step_size=format(step.normalize(), "f"),
        min_qty=format(min_q.normalize(), "f"),
        max_qty=(format(max_q.normalize(), "f")
                 if max_q is not None else None),
        min_notional_usd=format(min_notional.normalize(), "f"),
        max_notional_usd=(format(max_notional.normalize(), "f")
                          if max_notional is not None else None),
    )


@dataclass(frozen=True)
class MarketLotFilters:
    """MARKET_LOT_SIZE extracted from one exchangeInfo symbol entry.

    The rehearsal payload is a MARKET order, and the exchange judges
    market-order quantities by MARKET_LOT_SIZE (minQty/maxQty/
    stepSize), not by LOT_SIZE — sizing by LOT_SIZE alone could
    rehearse a quantity the market filter rejects (e.g. a finer
    LOT_SIZE step than the market step). All fields are decimal
    strings exactly as validated; ``max_qty`` is None when the entry
    carries none.
    """

    symbol: str
    step_size: str
    min_qty: str
    max_qty: str | None


def extract_market_lot_filters(symbol_entry) -> MarketLotFilters:
    """Extract MARKET_LOT_SIZE from a caller-supplied entry.

    Advance-front slice (gate P2 preparation, 2026-12-17): refuses
    (ValueError with a stable code) the shared entry-shell failures,
    a missing MARKET_LOT_SIZE (the market step is never assumed from
    LOT_SIZE), and any non-decimal or incoherent value (step <= 0,
    negative min, max below min).
    """
    symbol, by_type = _filters_by_type(symbol_entry)
    entry = by_type.get("MARKET_LOT_SIZE")
    if entry is None:
        raise ValueError("exchange_info_market_lot_size_missing: no "
                         "MARKET_LOT_SIZE filter; the market-order "
                         "step size is never assumed from LOT_SIZE")
    step = _as_decimal("market_step_size", entry.get("stepSize"))
    min_q = _as_decimal("market_min_qty", entry.get("minQty"))
    max_q = (_as_decimal("market_max_qty", entry["maxQty"])
             if entry.get("maxQty") is not None else None)
    if step <= 0:
        raise ValueError("market_step_size_invalid: must be positive")
    if min_q < 0:
        raise ValueError("market_min_qty_invalid: must be >= 0")
    if max_q is not None and (max_q <= 0 or max_q < min_q):
        raise ValueError("market_max_qty_invalid: must be positive "
                         "and >= market min_qty")
    return MarketLotFilters(
        symbol=symbol,
        step_size=format(step.normalize(), "f"),
        min_qty=format(min_q.normalize(), "f"),
        max_qty=(format(max_q.normalize(), "f")
                 if max_q is not None else None),
    )


@dataclass(frozen=True)
class PriceFilter:
    """PRICE_FILTER extracted from one exchangeInfo symbol entry.

    All fields are decimal strings exactly as validated: ``tick_size``
    (> 0), ``min_price`` and ``max_price`` (max_price None when the
    entry carries none).
    """

    symbol: str
    tick_size: str
    min_price: str
    max_price: str | None


def extract_price_filter(symbol_entry) -> PriceFilter:
    """Extract PRICE_FILTER from a caller-supplied exchangeInfo entry.

    Advance-front slice (gate P2 preparation, 2026-12-17): the
    quantity rehearsal takes a caller-supplied price, and until now
    nothing checked that price against the entry's own PRICE_FILTER
    (tickSize/minPrice/maxPrice) — an off-tick or out-of-range price
    would rehearse a size the exchange rejects. Refuses (ValueError
    with a stable code): the shared entry-shell failures, a missing
    PRICE_FILTER (the tick is never assumed), and any non-decimal or
    incoherent value (tick <= 0, negative min, max below min).
    """
    symbol, by_type = _filters_by_type(symbol_entry)
    entry = by_type.get("PRICE_FILTER")
    if entry is None:
        raise ValueError("exchange_info_price_filter_missing: no "
                         "PRICE_FILTER; the tick size is never assumed")
    tick = _as_decimal("tick_size", entry.get("tickSize"))
    min_p = _as_decimal("min_price", entry.get("minPrice"))
    max_p = (_as_decimal("max_price", entry["maxPrice"])
             if entry.get("maxPrice") is not None else None)
    if tick <= 0:
        raise ValueError("tick_size_invalid: must be positive")
    if min_p < 0:
        raise ValueError("min_price_invalid: must be >= 0")
    if max_p is not None and (max_p <= 0 or max_p < min_p):
        raise ValueError("max_price_invalid: must be positive and >= min_price")
    return PriceFilter(
        symbol=symbol,
        tick_size=format(tick.normalize(), "f"),
        min_price=format(min_p.normalize(), "f"),
        max_price=(format(max_p.normalize(), "f")
                   if max_p is not None else None),
    )


def validate_price_against_filter(price_usd, price_filter) -> str:
    """Check a caller-supplied price against an extracted PriceFilter.

    Returns the price as a normalized decimal string when it is
    positive, inside [min_price, max_price] and an exact whole
    multiple of tick_size; otherwise raises ValueError with a stable
    code. The price is refused, never rounded to the tick: rounding
    would silently change the size the guard approved.
    """
    if not isinstance(price_filter, PriceFilter):
        raise ValueError("price_filter_wrong_type: price_filter must be "
                         "a PriceFilter from extract_price_filter")
    price = _as_decimal("price_usd", price_usd)
    if price <= 0:
        raise ValueError("price_usd_invalid: must be positive")
    if price < _as_decimal("min_price", price_filter.min_price):
        raise ValueError("price_below_min_price: supplied price is below "
                         "the entry's minPrice")
    if price_filter.max_price is not None and \
            price > _as_decimal("max_price", price_filter.max_price):
        raise ValueError("price_above_max_price: supplied price is above "
                         "the entry's maxPrice")
    tick = _as_decimal("tick_size", price_filter.tick_size)
    if tick <= 0 or (Fraction(price) / Fraction(tick)).denominator != 1:
        # Fraction, not Decimal %: a quotient wider than the context
        # raises InvalidOperation instead of answering.
        raise ValueError("price_off_tick: supplied price is not a whole "
                         "multiple of the entry's tickSize (refused, "
                         "never rounded)")
    return format(price.normalize(), "f")


def validate_market_order_allowed(symbol_entry) -> tuple:
    """Check the entry allows MARKET orders; return its orderTypes.

    Advance-front slice (gate P2 preparation, 2026-12-17): the
    rehearsal payload is a MARKET order, but until now nothing
    checked the entry's own ``orderTypes`` — an entry allowing only
    LIMIT-style orders would rehearse a payload the exchange
    rejects. Refuses (ValueError with a stable code): the shared
    entry-shell failures, a missing/non-list/empty ``orderTypes``,
    non-string or duplicated entries, and ``MARKET`` absent (the
    allowed types are never assumed).
    """
    _symbol, _by_type = _filters_by_type(symbol_entry)
    order_types = symbol_entry.get("orderTypes")
    if not isinstance(order_types, list) or not order_types or not all(
            isinstance(t, str) and t for t in order_types):
        raise ValueError("exchange_info_order_types_invalid: orderTypes "
                         "must be a non-empty list of strings; the "
                         "allowed order types are never assumed")
    if len(set(order_types)) != len(order_types):
        raise ValueError("exchange_info_order_types_duplicated: "
                         "orderTypes repeats a type; refusing to "
                         "guess which list wins")
    if "MARKET" not in order_types:
        raise ValueError("exchange_info_market_order_not_allowed: "
                         "entry does not allow MARKET orders "
                         f"(orderTypes={order_types}); the rehearsal "
                         "payload is a MARKET order")
    return tuple(order_types)


def validate_symbol_assets(symbol_entry) -> tuple:
    """Check the entry's baseAsset/quoteAsset compose its symbol.

    Advance-front slice (gate P2 preparation, 2026-12-17): the
    rehearsal sized orders from an entry matched only by ``symbol``,
    but nothing checked the entry's own ``baseAsset``/``quoteAsset``
    — an entry labelled BTCUSDT whose assets say ETH/BTC (a stale,
    spliced or wrong-book document) would rehearse BTC sizing
    against another pair's filters. Refuses (ValueError with a
    stable code): the shared entry-shell failures, missing or
    malformed assets, a quote asset that is not the symbol's
    USDT/USDC suffix, a base asset that is not the symbol's prefix,
    and a stablecoin base (the cash asset is never traded). Returns
    ``(base_asset, quote_asset)`` when coherent; the assets are
    never assumed from the symbol alone.
    """
    symbol, _by_type = _filters_by_type(symbol_entry)
    base = symbol_entry.get("baseAsset")
    quote = symbol_entry.get("quoteAsset")
    if not isinstance(base, str) or not re.match(r"^[A-Z0-9]{2,12}\Z", base) \
            or not isinstance(quote, str) \
            or not re.match(r"^[A-Z0-9]{2,12}\Z", quote):
        raise ValueError("exchange_info_assets_invalid: baseAsset and "
                         "quoteAsset must be uppercase asset codes; "
                         "they are never assumed from the symbol")
    if quote not in ("USDT", "USDC") or symbol != base + quote:
        raise ValueError("exchange_info_assets_mismatch: entry symbol "
                         f"{symbol} does not compose from baseAsset "
                         f"{base} + quoteAsset {quote}; refusing to "
                         "size against another pair's filters")
    if base in ("USDT", "USDC"):
        raise ValueError("exchange_info_base_is_stablecoin: the cash "
                         "stablecoin is never the traded base asset")
    return (base, quote)


def validate_spot_trading_allowed(symbol_entry) -> bool:
    """Check a spot entry actually allows spot trading.

    Advance-front slice (gate P2 preparation, 2026-12-17): a spot
    exchangeInfo entry can be TRADING yet carry
    ``isSpotTradingAllowed: false`` (e.g. margin-only or delisting
    symbols), and until now such an entry still sized a spot
    rehearsal payload the exchange would reject. Refuses
    (ValueError with a stable code): the shared entry-shell
    failures, and the flag absent, false or non-bool (``1`` /
    ``"true"`` are not evidence; spot permission is never assumed).
    Spot-book only: futures entries do not carry this flag, so the
    payload builder applies it only on the spot testnet.
    """
    _symbol, _by_type = _filters_by_type(symbol_entry)
    flag = symbol_entry.get("isSpotTradingAllowed")
    if flag is not True:
        raise ValueError("exchange_info_spot_trading_not_allowed: "
                         "entry does not affirm isSpotTradingAllowed; "
                         "spot permission is never assumed")
    return True


def validate_spot_permission(symbol_entry) -> bool:
    """Check a spot entry's permissions affirm SPOT.

    Advance-front slice (gate P2 preparation, 2026-12-17): spot
    exchangeInfo entries also carry the symbol's permissions —
    ``permissions: ["SPOT", ...]`` in the older shape,
    ``permissionSets: [["SPOT", ...]]`` in the newer one — and an
    entry whose permissions name only e.g. MARGIN would rehearse a
    spot payload the exchange rejects, even with
    ``isSpotTradingAllowed`` affirmed. Refuses (ValueError with a
    stable code): the shared entry-shell failures, neither field
    present, a present field malformed (non-list, empty, non-string
    or duplicated entries), and SPOT not affirmed in every present
    field (two fields disagreeing is refused, never resolved by
    picking the permissive one). Spot-book only, like
    ``validate_spot_trading_allowed``: futures entries do not carry
    these fields and are not judged by them.
    """
    _symbol, _by_type = _filters_by_type(symbol_entry)
    affirmed = []
    permissions = symbol_entry.get("permissions")
    if "permissions" in symbol_entry:
        if not isinstance(permissions, list) or not permissions \
                or not all(isinstance(p, str) and p
                           for p in permissions) \
                or len(set(permissions)) != len(permissions):
            raise ValueError("exchange_info_permissions_invalid: "
                             "permissions must be a non-empty list "
                             "of distinct strings; spot permission "
                             "is never assumed")
        affirmed.append("SPOT" in permissions)
    permission_sets = symbol_entry.get("permissionSets")
    if "permissionSets" in symbol_entry:
        if not isinstance(permission_sets, list) \
                or not permission_sets or not all(
                    isinstance(s, list) and s and all(
                        isinstance(p, str) and p for p in s)
                    and len(set(s)) == len(s)
                    for s in permission_sets):
            raise ValueError("exchange_info_permission_sets_invalid: "
                             "permissionSets must be a non-empty "
                             "list of non-empty lists of distinct "
                             "strings; spot permission is never "
                             "assumed")
        affirmed.append(any("SPOT" in s for s in permission_sets))
    if not affirmed or not all(affirmed):
        raise ValueError("exchange_info_spot_permission_missing: "
                         "entry does not affirm SPOT in its "
                         "permissions/permissionSets; spot "
                         "permission is never assumed")
    return True


def build_unsigned_quantity_payload_from_exchange_info(
        intent, context, endpoint_url, price_usd, symbol_entry):
    """Quantity payload sized by a caller-supplied exchangeInfo entry.

    Advance-front slice (gate P2 preparation, 2026-12-16): joins the
    guard, the floored converter and ``extract_lot_filters`` so the
    rehearsal size comes from the same filter shape the testnet will
    publish at P2 — supplied by the caller, never fetched or invented
    here. The entry's symbol must match the intent's (filters for the
    wrong symbol are refused, not applied), the supplied price must
    satisfy the entry's PRICE_FILTER (tick/min/max, 2026-12-17), and
    the quantity is floored to the entry's MARKET_LOT_SIZE step/min
    (2026-12-17: the payload is a MARKET order, so the market filter
    sizes it, not LOT_SIZE; a missing MARKET_LOT_SIZE is refused).
    A floored quantity above the market maxQty is refused rather
    than silently shrunk, and an effective (floored) notional above
    the entry's maxNotional ceiling, when it carries one, is refused
    the same way (2026-12-17). The entry must also allow MARKET
    orders in its ``orderTypes`` (2026-12-17: the payload is a
    MARKET order; a LIMIT-only entry is refused), and its
    ``baseAsset``/``quoteAsset`` must compose the symbol
    (2026-12-17: an entry whose assets name another pair is
    refused), and on the spot book the entry must affirm
    ``isSpotTradingAllowed`` (2026-12-17: a TRADING but
    spot-disallowed entry is refused; futures entries carry no
    such flag and are not judged by it) and affirm SPOT in its
    ``permissions``/``permissionSets`` (2026-12-17: a margin-only
    permission list is refused the same way). Still unsigned, no timestamp, no
    credential, no network call, no order placed.
    """
    payload = build_unsigned_order_payload(intent, context, endpoint_url)
    filters = extract_lot_filters(symbol_entry)
    if filters.symbol != payload["symbol"]:
        raise ValueError(
            "exchange_info_symbol_mismatch: filters are for "
            f"{filters.symbol}, intent is {payload['symbol']}")
    validate_market_order_allowed(symbol_entry)
    validate_symbol_assets(symbol_entry)
    if payload["environment"] == "spot_testnet":
        validate_spot_trading_allowed(symbol_entry)
        validate_spot_permission(symbol_entry)
    validate_price_against_filter(price_usd,
                                  extract_price_filter(symbol_entry))
    market = extract_market_lot_filters(symbol_entry)
    _size_payload(payload, price_usd, market.step_size,
                  market.min_qty, filters.min_notional_usd)
    if market.max_qty is not None and \
            Decimal(payload["quantity"]) > Decimal(market.max_qty):
        raise ValueError(
            "quantity_above_max_qty: floored quantity exceeds the "
            "entry's MARKET_LOT_SIZE maxQty (refused, never "
            "silently shrunk)")
    if filters.max_notional_usd is not None and \
            Decimal(payload["effectiveNotionalUsd"]) > \
            Decimal(filters.max_notional_usd):
        raise ValueError(
            "notional_above_max_notional: effective notional exceeds "
            "the entry's maxNotional (refused, never silently shrunk)")
    return payload


# --- Whole exchangeInfo document (rehearsal only) -------------------------
#
# At P2 the caller fetches ONE exchangeInfo document whose "symbols"
# list carries every symbol's entry; the extractor above reads a
# single entry. Selecting that entry is its own fail-closed step: a
# symbol absent from the document, or present twice with possibly
# different filters, must be refused rather than guessed — picking
# the first match would silently rehearse against whichever entry
# the document happened to list first. Still caller-supplied and
# offline: nothing is fetched, cached or assumed here.


def select_symbol_entry(exchange_info, symbol) -> dict:
    """Select one symbol's entry from a caller-supplied exchangeInfo.

    Refuses (ValueError with a stable code): a non-dict document, an
    invalid requested symbol, a missing/non-list "symbols", a
    non-dict entry or an entry without a string symbol (a malformed
    document is never partially trusted), the symbol absent, and the
    symbol present more than once.
    """
    if not isinstance(exchange_info, dict):
        raise ValueError("exchange_info_document_not_a_dict: exchangeInfo "
                         "must be a dict")
    if not isinstance(symbol, str) or not _SYMBOL_RE.match(symbol):
        raise ValueError("exchange_info_symbol_invalid: requested symbol "
                         "must look like BTCUSDT")
    symbols = exchange_info.get("symbols")
    if not isinstance(symbols, list):
        raise ValueError("exchange_info_symbols_invalid: symbols must be "
                         "a list of symbol entries")
    matches = []
    for entry in symbols:
        if not isinstance(entry, dict) or not isinstance(
                entry.get("symbol"), str):
            raise ValueError("exchange_info_entry_invalid: every symbols "
                             "entry must be a dict with a string symbol")
        if entry["symbol"] == symbol:
            matches.append(entry)
    if not matches:
        raise ValueError(f"exchange_info_symbol_absent: {symbol} is not "
                         "in the supplied exchangeInfo; its filters are "
                         "never assumed")
    if len(matches) > 1:
        raise ValueError(f"exchange_info_symbol_duplicated: {symbol} "
                         "appears more than once; refusing to guess "
                         "which entry wins")
    return matches[0]


def build_unsigned_quantity_payload_from_exchange_info_document(
        intent, context, endpoint_url, price_usd, exchange_info):
    """Quantity payload sized from a whole exchangeInfo document.

    Advance-front slice (gate P2 preparation, 2026-12-17): the entry
    for the intent's own symbol is selected fail-closed from the
    caller-supplied document (absent/duplicated refused), then the
    guard + floored converter + lot-filter path above runs unchanged.
    Still unsigned, no timestamp, no credential, no network call, no
    order placed; the document is supplied by the caller (at P2,
    fetched from the testnet's own exchangeInfo), never fetched or
    invented here.
    """
    payload = build_unsigned_order_payload(intent, context, endpoint_url)
    entry = select_symbol_entry(exchange_info, payload["symbol"])
    return build_unsigned_quantity_payload_from_exchange_info(
        intent, context, endpoint_url, price_usd, entry)


# --- Request timing (clock skew / validity window, rehearsal only) ------
#
# A signed request at P2 will be judged against the exchange clock by
# the exchange's documented asymmetric rule: the timestamp must be
# less than serverTime + 1000 ms AND no more than recvWindow behind
# serverTime (recvWindow defaults to 5000 ms, exchange maximum
# 60000 ms, documented recommendation 5000 or less). A fast local
# clock therefore fails after ~1 s no matter how wide the window is,
# and widening the window only widens the replay period of a captured
# request. This guard is stricter than the exchange on purpose: it
# refuses any recvWindow above the recommended 5000 ms instead of
# letting a drifting clock be masked. Pure and offline: both clocks
# are caller-supplied integers (at P2, server time fetched from the
# testnet's public time endpoint); nothing is fetched, signed or sent.

MAX_RECV_WINDOW_MS = 5000
FUTURE_TOLERANCE_MS = 1000


def validate_request_timing(timestamp_ms, server_time_ms,
                            recv_window_ms=5000) -> ValidationResult:
    """Would a request stamped ``timestamp_ms`` pass the clock check?

    Advance-front slice (gate P2 preparation, 2026-12-17). Fail
    closed: non-integer (bool/float/string), non-positive clocks and
    a recvWindow outside 1..5000 ms are refused with stable codes,
    never coerced. Boundaries follow the documented rule exactly:
    exactly recvWindow behind is accepted, 1 ms older is not;
    999 ms ahead is accepted, 1000 ms ahead is not.
    """
    reasons = []
    for name, value in (("timestamp_ms", timestamp_ms),
                        ("server_time_ms", server_time_ms),
                        ("recv_window_ms", recv_window_ms)):
        if isinstance(value, bool) or not isinstance(value, int):
            reasons.append(f"timing_{name}_invalid: must be an integer "
                           "number of milliseconds, never coerced")
    if reasons:
        return _reject(reasons)
    if timestamp_ms <= 0 or server_time_ms <= 0:
        reasons.append("timing_clock_invalid: both clocks must be "
                       "positive epoch milliseconds")
    if not 1 <= recv_window_ms <= MAX_RECV_WINDOW_MS:
        reasons.append("timing_recv_window_invalid: recvWindow must be "
                       "1..5000 ms (the documented recommendation; a "
                       "wider window masks clock drift and widens the "
                       "replay period, so the guard refuses it)")
    if reasons:
        return _reject(reasons)
    if timestamp_ms >= server_time_ms + FUTURE_TOLERANCE_MS:
        reasons.append("timing_timestamp_ahead: timestamp is 1000 ms "
                       "or more ahead of server time; fix the local "
                       "clock, no recvWindow widens this side")
    if server_time_ms - timestamp_ms > recv_window_ms:
        reasons.append("timing_timestamp_stale: timestamp is more "
                       "than recvWindow behind server time")
    if reasons:
        return _reject(reasons)
    return ValidationResult(ok=True)


# --- Execution-response reconciliation (rehearsal only) ------------------
# Gate P2 passes only with "no unexplained execution failure" and
# testnet behaviour replicating the simulator "within real
# fill/slippage tolerance" (PORTAO.md). Those sentences are checkable
# only if every exchange response is mechanically reconciled against
# the guard-approved payload that produced it: same symbol, side,
# client order id and original quantity; executed quantity inside
# [0, quantity]; status coherent with what actually executed; and
# the average fill price judged for ADVERSE slippage in the order's
# own direction (a buy filling above, a sell filling below the
# decision price). Anything incoherent, unknown or outside the
# caller-supplied tolerance is classified unexplained / flagged for
# investigation, never rounded into success. The tolerance is a
# required argument on purpose: P2 has not pre-registered a number
# yet, so this module must not invent one. Pure and offline: the
# response is caller-supplied (at P2, the testnet's own reply);
# nothing is fetched, signed or sent, and no order is placed here.

_EXECUTION_STATUSES = {"NEW", "PARTIALLY_FILLED", "FILLED", "CANCELED",
                       "REJECTED", "EXPIRED", "EXPIRED_IN_MATCH"}
_TERMINAL_STATUSES = {"FILLED", "CANCELED", "REJECTED", "EXPIRED",
                      "EXPIRED_IN_MATCH"}


@dataclass(frozen=True)
class ExecutionReconciliation:
    """Verdict on one exchange response vs the approved payload.

    ``classification`` is one of ``filled``, ``partially_filled``
    (still open), ``terminal_partial`` (canceled/expired after a
    partial fill — real exposure exists and must be booked),
    ``rejected``, ``open``, ``terminal_unfilled`` or
    ``unexplained``. ``needs_investigation`` is True for anything
    unexplained and for a coherent fill whose adverse slippage
    exceeds the caller's tolerance: under P2 neither may be filed
    as a clean execution. Money/quantity fields are decimal strings
    or None when the response could not be trusted that far.
    """

    classification: str
    terminal: bool
    needs_investigation: bool
    reasons: tuple = ()
    executed_qty: str | None = None
    quote_qty: str | None = None
    average_price: str | None = None
    adverse_slippage_fraction: str | None = None

    @property
    def codes(self) -> tuple:
        return tuple(r.split(":", 1)[0] for r in self.reasons)


def _exact_decimal(value):
    """Decimal from str/int/Decimal only; floats/bools never coerced."""
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        return None
    try:
        number = Decimal(value.strip()) if isinstance(value, str) else Decimal(value)
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() and _decimal_in_bounds(number) \
        else None


exact_decimal = _exact_decimal  # for layers re-checking wire shapes


def reconcile_execution_response(payload, response, expected_price_usd,
                                 max_adverse_slippage_fraction):
    """Reconcile one (future testnet) order response, fail closed.

    Advance-front slice (gate P2 preparation, 2026-12-17). Spot
    spells the spent quote ``cummulativeQuoteQty``, futures
    ``cumQuote``; either is accepted, both present must agree.
    Bad caller input never raises: it returns ``unexplained`` with
    stable reason codes, because at P2 an unreadable response is
    itself an execution failure to investigate, not a crash that
    loses the record.
    """
    def unexplained(reasons, terminal=False):
        return ExecutionReconciliation("unexplained", terminal, True,
                                       tuple(reasons))

    if not isinstance(payload, dict) or not isinstance(response, dict):
        return unexplained(["execution_not_a_record: payload and "
                            "response must both be dicts"])
    expected = _exact_decimal(expected_price_usd)
    tolerance = _exact_decimal(max_adverse_slippage_fraction)
    quantity = _exact_decimal(payload.get("quantity"))
    reasons = []
    if expected is None or expected <= 0:
        reasons.append("execution_expected_price_invalid: decision "
                       "price must be a positive exact decimal")
    if tolerance is None or tolerance < 0:
        reasons.append("execution_tolerance_invalid: adverse-slippage "
                       "tolerance must be a non-negative exact "
                       "fraction supplied by the caller")
    if quantity is None or quantity <= 0:
        reasons.append("execution_quantity_invalid: payload carries "
                       "no positive quantity to reconcile against")
    if not is_valid_symbol(payload.get("symbol")) \
            or payload.get("side") not in ("BUY", "SELL") \
            or not isinstance(payload.get("newClientOrderId"), str) \
            or not payload["newClientOrderId"].strip() \
            or payload["newClientOrderId"] \
            != payload["newClientOrderId"].strip():
        # Missing identity used to "match" missing identity and file
        # a clean fill tied to no decision at all (2026-12-18 hunt).
        reasons.append("execution_payload_identity_invalid: payload "
                       "needs a valid symbol, BUY/SELL side and client "
                       "order id to reconcile against")
    if reasons:
        return unexplained(reasons)

    status = response.get("status")
    if not isinstance(status, str):   # a list crashed the set lookup
        return unexplained([f"execution_status_unknown: {status!r} is "
                            "not a documented order status"])
    terminal = status in _TERMINAL_STATUSES
    if status not in _EXECUTION_STATUSES:
        return unexplained([f"execution_status_unknown: {status!r} is "
                            "not a documented order status"])
    if response.get("symbol") != payload.get("symbol"):
        reasons.append("execution_symbol_mismatch: response is for a "
                       "different symbol than the approved payload")
    if response.get("side") != payload.get("side"):
        reasons.append("execution_side_mismatch: response side "
                       "differs from the approved payload")
    if response.get("clientOrderId") != payload.get("newClientOrderId"):
        reasons.append("execution_client_id_mismatch: response does "
                       "not carry the payload's idempotency id, so it "
                       "cannot be tied to this decision")
    if "origQty" in response and _exact_decimal(response["origQty"]) != quantity:
        reasons.append("execution_orig_qty_mismatch: exchange "
                       "recorded a different original quantity")

    executed = _exact_decimal(response.get("executedQty"))
    quote_spot = (_exact_decimal(response["cummulativeQuoteQty"])
                  if "cummulativeQuoteQty" in response else None)
    quote_fut = (_exact_decimal(response["cumQuote"])
                 if "cumQuote" in response else None)
    if ("cummulativeQuoteQty" in response and "cumQuote" in response
            and quote_spot != quote_fut):
        reasons.append("execution_quote_contradictory: spot and "
                       "futures quote fields disagree")
    quote = quote_spot if quote_spot is not None else quote_fut
    if executed is None or quote is None:
        reasons.append("execution_amounts_invalid: executedQty and "
                       "the cumulative quote must be exact decimals")
        return unexplained(reasons, terminal)
    if not 0 <= executed <= quantity:
        reasons.append("execution_executed_out_of_range: executed "
                       "quantity is outside [0, approved quantity]")
    if (executed == 0) != (quote == 0) or quote < 0:
        reasons.append("execution_quote_incoherent: quote spent must "
                       "be positive exactly when something executed")
    coherent = {
        "FILLED": executed == quantity,
        "PARTIALLY_FILLED": 0 < executed < quantity,
        "NEW": executed == 0,
        "REJECTED": executed == 0,
    }.get(status, executed < quantity)
    # canceled/expired may carry any partial -- but a FULLY executed
    # order reported canceled contradicts itself and is investigated
    if not coherent:
        reasons.append(f"execution_status_incoherent: status {status} "
                       "contradicts the executed quantity")
    if reasons:
        return unexplained(reasons, terminal)

    if status == "FILLED":
        classification = "filled"
    elif status == "PARTIALLY_FILLED":
        classification = "partially_filled"
    elif status == "REJECTED":
        classification = "rejected"
    elif status == "NEW":
        classification = "open"
    elif executed > 0:
        classification = "terminal_partial"
    else:
        classification = "terminal_unfilled"

    average = adverse = None
    investigate = classification == "rejected"
    if executed > 0:
        average = quote / executed
        adverse = ((average - expected) if payload.get("side") == "BUY"
                   else (expected - average)) / expected
        if adverse > tolerance:
            investigate = True
            reasons.append(
                "execution_slippage_beyond_tolerance: adverse fill "
                f"slippage {adverse} exceeds the caller-supplied "
                f"tolerance {tolerance}")
    return ExecutionReconciliation(
        classification, terminal, investigate, tuple(reasons),
        executed_qty=str(executed), quote_qty=str(quote),
        average_price=None if average is None else str(average),
        adverse_slippage_fraction=None if adverse is None else str(adverse))
