"""Credential handling designed WITHOUT any credential (gate P2 prep).

2026-12-17. This project has no exchange account, no API key and no
need for one today: paper trading uses public data. This module
exists so that, if gate P2 (mandatory testnet, only after P1 plus an
express recorded decision — PORTAO.md) ever starts, the key is born
into rules instead of habits:

- **No secret in the repository, ever.** Loading refuses any file
  that resolves inside the repository tree (symlinks included), any
  file readable by group/other on POSIX, and ambiguous sources.
  Secrets come from the environment (injected by a secrets vault /
  secret manager) or from a 0600 file outside the repo.
- **No secret in a log.** ``SecretValue`` masks ``str``/``repr``;
  ``redact`` and ``RedactingLogFilter`` scrub known values and the
  usual ``signature=`` / ``apiKey`` shapes from text on its way out.
- **Least privilege, checked, not assumed.** ``validate_key_
  permissions`` fails closed unless withdrawals are explicitly OFF,
  an IP allowlist is explicitly ON and trading is the only power.
  Missing fields refuse — an unreported permission is not a safe one.
- **Ed25519 where the exchange supports it** (asymmetric: the
  exchange never holds a secret that can sign), HMAC-SHA256 only as
  the fallback. The HMAC signer here is pure and tested against a
  public RFC 4231 vector. Ed25519 is an interface only: the standard
  library has no Ed25519, and adding a cryptography dependency is a
  P2 decision to make with the exchange's current documentation in
  hand — not something to smuggle in during preparation.
- **Rotation and revocation** are policy + runbook
  (RUNBOOK_TESTNET.md): rotate on a schedule and on any suspicion,
  revoke first and investigate second, never "delete and hope"
  (git history and logs remember).

Nothing here generates, requests or uses a real credential, and no
function here makes a network call. Field names for permissions are
generic on purpose; mapping them to a concrete exchange response is
confirmed against that exchange's documentation at P2 time.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import stat
import traceback
from dataclasses import dataclass
from types import MappingProxyType
from datetime import date
from pathlib import Path
from typing import Protocol
from urllib.parse import quote, quote_plus

ENV_API_KEY = "EXCHANGE_TESTNET_API_KEY"
ENV_API_SECRET = "EXCHANGE_TESTNET_API_SECRET"
ENV_CREDENTIALS_FILE = "EXCHANGE_TESTNET_CREDENTIALS_FILE"
ENV_ALGORITHM = "EXCHANGE_TESTNET_KEY_ALGORITHM"

ALGORITHMS = ("ed25519", "hmac_sha256")
MASK = "***redacted***"


class CredentialError(ValueError):
    """Refusal with a stable machine-readable code prefix."""


class SecretValue:
    """A secret that cannot print itself.

    ``str``, ``repr`` and f-strings yield the mask; the only way to
    the value is the explicit, greppable ``reveal_for_signing``.
    No equality, no length, no hashing of the value: comparisons and
    sizes of secrets do not belong in ordinary code.
    """

    __slots__ = ("_value",)

    def __init__(self, value):
        if not isinstance(value, str) or not value \
                or value != value.strip() \
                or any(ord(c) <= 0x20 for c in value):
            raise CredentialError(
                "secret_invalid: a secret must be a non-empty string "
                "without whitespace or control characters")
        self._value = value

    def reveal_for_signing(self) -> str:
        return self._value

    def __str__(self):
        return MASK

    def __repr__(self):
        return f"SecretValue({MASK})"

    __format__ = lambda self, spec="": MASK  # noqa: E731 - mask everywhere
    __bool__ = lambda self: True            # noqa: E731


@dataclass(frozen=True)
class Credentials:
    api_key: SecretValue
    api_secret: SecretValue
    algorithm: str          # "ed25519" (preferred) | "hmac_sha256"
    source: str             # "environment" | "file_outside_repo"

    def __repr__(self):     # dataclass repr would use SecretValue's
        return (f"Credentials(api_key={MASK}, api_secret={MASK}, "
                f"algorithm={self.algorithm!r}, source={self.source!r})")


@dataclass(frozen=True)
class CredentialPolicy:
    """The non-negotiables, in one place (runbook explains each)."""

    withdrawals_must_be_disabled: bool = True
    ip_allowlist_required: bool = True
    preferred_algorithm: str = "ed25519"
    rotation_max_days: int = 90
    sub_account_only: bool = True
    testnet_and_mainnet_keys_never_shared: bool = True


DEFAULT_POLICY = CredentialPolicy()


# --- Loading -------------------------------------------------------------

def _default_repo_root() -> Path:
    # src/simulador/credential_guard.py -> repository root in a
    # checkout. Callers in other layouts pass repo_root explicitly.
    return Path(__file__).resolve().parents[2]


def _algorithm(raw):
    if raw is not None and not isinstance(raw, str):
        raise CredentialError(
            "key_algorithm_invalid: algorithm must be one of "
            + ", ".join(ALGORITHMS))
    algorithm = (raw or "ed25519").strip().lower()
    if algorithm not in ALGORITHMS:
        raise CredentialError(
            "key_algorithm_invalid: algorithm must be one of "
            + ", ".join(ALGORITHMS))
    return algorithm


def _load_from_file(path, repo_root) -> Credentials:
    resolved = Path(path).expanduser().resolve()
    root = Path(repo_root).resolve()
    if resolved == root or root in resolved.parents:
        raise CredentialError(
            "credentials_inside_repository: a credential file inside "
            "the repository tree is refused, symlinks included — "
            "secrets live in a vault or outside the repo, never "
            "where a commit can pick them up")
    if not resolved.is_file():
        raise CredentialError(
            "credentials_file_missing: the named credential file "
            "does not exist (expected before gate P2)")
    if os.name == "posix":
        mode = stat.S_IMODE(resolved.stat().st_mode)
        if mode & 0o077:
            raise CredentialError(
                "credentials_file_permissions: the credential file "
                "must be owner-only (0600); group/other access is "
                "refused, not warned about")
    try:
        data = json.loads(resolved.read_text(encoding="utf-8"))
    except Exception:
        raise CredentialError(
            "credentials_file_unreadable: expected a JSON object; "
            "contents are never echoed in the error") from None
    if not isinstance(data, dict) \
            or set(data) - {"api_key", "api_secret", "algorithm"}:
        raise CredentialError(
            "credentials_file_shape: only api_key, api_secret and "
            "algorithm are accepted (a typo must not pass silently)")
    return Credentials(SecretValue(data.get("api_key")),
                       SecretValue(data.get("api_secret")),
                       _algorithm(data.get("algorithm")),
                       "file_outside_repo")


def load_credentials(environ=None, repo_root=None) -> Credentials:
    """Load testnet credentials from the vault-injected environment
    or a 0600 file outside the repo — or refuse, with a stable code.

    Absence is the normal, expected state before P2 and raises
    ``credentials_absent``; it is never papered over with a default,
    a demo key or a generated one.
    """
    env = os.environ if environ is None else environ
    root = _default_repo_root() if repo_root is None else repo_root
    has_pair = bool(env.get(ENV_API_KEY)) or bool(env.get(ENV_API_SECRET))
    has_file = bool(env.get(ENV_CREDENTIALS_FILE))
    if has_pair and has_file:
        raise CredentialError(
            "credentials_ambiguous: both environment pair and "
            "credential file are set; refusing to guess which key "
            "would trade")
    if has_file:
        return _load_from_file(env[ENV_CREDENTIALS_FILE], root)
    if has_pair:
        if not env.get(ENV_API_KEY) or not env.get(ENV_API_SECRET):
            raise CredentialError(
                "credentials_incomplete: key and secret must both be "
                "present or both absent")
        return Credentials(SecretValue(env[ENV_API_KEY]),
                           SecretValue(env[ENV_API_SECRET]),
                           _algorithm(env.get(ENV_ALGORITHM)),
                           "environment")
    raise CredentialError(
        "credentials_absent: no testnet credential is configured — "
        "the correct state until gate P1 passes and an express, "
        "recorded decision starts P2 (PORTAO.md)")


# --- Redaction -------------------------------------------------------------

_PATTERNS = [
    # signature=..., apiKey=..., secret=..., api_secret=... (query/form)
    re.compile(r"(?i)\b(signature|api[_-]?key|api[_-]?secret|secret|"
               r"password|token)\s*=\s*([^&\s\"']+)"),
    # "api_secret": "...", 'signature': '...'
    re.compile(r"(?i)([\"'](?:signature|api[_-]?key|api[_-]?secret|"
               r"secret|password|token)[\"']\s*:\s*[\"'])([^\"']+)([\"'])"),
    # Header shapes: X-Api-Key: ..., Authorization: Bearer ...
    re.compile(r"(?i)\b(x-[\w-]*api[_-]?key|authorization)(\s*:\s*)(\S+(?:\s+\S+)?)"),
    # Bare colon shapes: apiKey: ..., signature: ... (2026-12-18 hunt:
    # only =-shapes, quoted JSON and X-*-Api-Key were scrubbed).
    re.compile(r"(?i)\b(signature|api[_-]?key|api[_-]?secret|secret|"
               r"password|token)(\s*:\s*)(\S+)"),
]


def redact(text, secrets=()) -> str:
    """Scrub known secret values and credential-shaped fields.

    Defence in depth: ``SecretValue`` already refuses to print, but
    URLs, exception messages and third-party errors are built by
    other code. Known values go first (exact), shapes second.
    """
    out = str(text)
    for secret in secrets:
        value = (secret.reveal_for_signing()
                 if isinstance(secret, SecretValue) else secret)
        if isinstance(value, str) and value:
            # The URL-quoted spellings leak exactly as much.
            for spelling in {value, quote(value, safe=""),
                             quote_plus(value, safe="")}:
                out = out.replace(spelling, MASK)
    out = _PATTERNS[0].sub(lambda m: f"{m.group(1)}={MASK}", out)
    out = _PATTERNS[1].sub(lambda m: f"{m.group(1)}{MASK}{m.group(3)}", out)
    out = _PATTERNS[2].sub(lambda m: f"{m.group(1)}{m.group(2)}{MASK}", out)
    out = _PATTERNS[3].sub(lambda m: f"{m.group(1)}{m.group(2)}{MASK}", out)
    return out


class RedactingLogFilter(logging.Filter):
    """Logging filter: no record leaves with a secret in it."""

    def __init__(self, secrets=()):
        super().__init__()
        self._secrets = tuple(secrets)

    def filter(self, record):
        record.msg = redact(record.getMessage(), self._secrets)
        record.args = ()
        if record.exc_info:
            # The formatter appends the traceback AFTER filters run;
            # a secret in the exception message leaked verbatim
            # (2026-12-18 hunt). Pre-format it, scrubbed.
            record.exc_text = redact(
                "".join(traceback.format_exception(*record.exc_info)),
                self._secrets).rstrip("\n")
        return True


# --- Least privilege -------------------------------------------------------

@dataclass(frozen=True)
class PermissionVerdict:
    ok: bool
    reasons: tuple = ()

    @property
    def codes(self) -> tuple:
        return tuple(r.split(":", 1)[0] for r in self.reasons)


# The registered permission-field lists (2026-12-18, DATED_QUEUE
# item 4; generic names, mapped to the concrete exchange response
# at P2 in a dated change). Every reported field must be in exactly
# one list: required with its one allowed value, dangerous (must be
# explicitly False when reported), or benign if reported (grants no
# power beyond reading back what reconciliation must read; still
# must be a bool). A field in NO list is an unknown power and
# refuses -- extending a list is a dated registration with the
# exchange documentation in hand, never a runtime guess. The lists
# are disjoint by test.
# A mapping proxy, not a dict: the registered table was mutable by
# any caller, and one assignment turned it into
# ``withdrawals_enabled: True`` (2026-12-18 hidden clients).
PERMISSION_REQUIRED = MappingProxyType(
    {"withdrawals_enabled": False,
     "ip_allowlist_enabled": True,
     "trading_enabled": True})
PERMISSION_DANGEROUS_IF_TRUE = (
    "margin_borrow_enabled", "margin_trading_enabled",
    "options_enabled", "universal_transfer_enabled",
    "internal_transfer_enabled", "withdrawal_whitelist_bypass",
    "subaccount_management_enabled", "api_key_management_enabled")
PERMISSION_BENIGN_IF_REPORTED = ("read_enabled",)


def validate_key_permissions(permissions) -> PermissionVerdict:
    """Judge an exchange-reported key-permission record, fail closed.

    Generic field names (mapped to the concrete exchange response at
    P2, from its current documentation): ``withdrawals_enabled``
    must be explicitly False, ``ip_allowlist_enabled`` and
    ``trading_enabled`` explicitly True. Missing, non-bool or
    surprising powers refuse. This check runs at every start-up of a
    future live layer, not once at key creation: permissions drift.
    """
    if not isinstance(permissions, dict):
        return PermissionVerdict(False, (
            "permissions_not_a_record: permission record must be a dict",))
    reasons = []
    required = PERMISSION_REQUIRED
    for name, wanted in required.items():
        value = permissions.get(name)
        if not isinstance(value, bool):
            reasons.append(
                f"permission_{name}_unreported: must be reported as a "
                "bool; an unreported permission is not a safe one")
        elif value is not wanted:
            reasons.append(
                f"permission_{name}_refused: must be {wanted} for this "
                "project (trade-only key, withdrawals off, IP allowlist)")
    for name in PERMISSION_DANGEROUS_IF_TRUE:
        if name in permissions and permissions[name] is not False:
            # 1 / "true" / None are not "off" (2026-12-18 hunt: only
            # the literal True was refused).
            reasons.append(
                f"permission_{name}_refused: powers beyond plain "
                "trading must be explicitly False when reported")
    for name in PERMISSION_BENIGN_IF_REPORTED:
        if name in permissions and permissions[name] is not True:
            reasons.append(
                f"permission_{name}_refused: reading back orders "
                "and positions is reconciliation itself; a reported "
                "read flag must be True")
    unknown = (set(permissions) - set(required)
               - set(PERMISSION_DANGEROUS_IF_TRUE)
               - set(PERMISSION_BENIGN_IF_REPORTED))
    if unknown:
        reasons.append(
            "permission_unknown_fields: unmapped field(s) "
            + ", ".join(sorted(str(k) for k in unknown))
            + " (a surprising power is refused, never ignored; the "
            "P2 mapping extends this list in a dated change)")
    return PermissionVerdict(ok=not reasons, reasons=tuple(reasons))


def rotation_due(created_on: date, today: date,
                 policy: CredentialPolicy = DEFAULT_POLICY) -> bool:
    """Scheduled rotation; suspicion rotates immediately (runbook),
    never on this clock."""
    return (today - created_on).days >= policy.rotation_max_days


# --- Signing -----------------------------------------------------------------

class Signer(Protocol):
    """What the adapter needs from any signer, Ed25519 or HMAC.

    The signer owns the secret; callers hand it the exact string to
    sign and receive the signature. Secrets never travel through
    adapter/order code, payloads or logs.
    """

    algorithm: str

    def sign(self, message: str) -> str: ...


class HmacSha256Signer:
    """Fallback signer where asymmetric keys are not supported.

    Pure; tested against RFC 4231. Not wired to any transport in this
    repository — there is no network transport to wire it to.
    """

    algorithm = "hmac_sha256"

    def __init__(self, secret: SecretValue):
        if not isinstance(secret, SecretValue):
            raise CredentialError(
                "signer_secret_type: the signer takes a SecretValue, "
                "never a bare string that can leak through a repr")
        self._secret = secret

    def sign(self, message: str) -> str:
        return hmac.new(self._secret.reveal_for_signing().encode("utf-8"),
                        message.encode("utf-8"),
                        hashlib.sha256).hexdigest()

    def __repr__(self):
        return "HmacSha256Signer(***)"


def ed25519_signer(credentials):
    """Preferred algorithm, deliberately not implemented offline.

    Ed25519 needs a cryptography dependency and the exchange's exact
    current signing rules; both are P2 decisions with documentation
    in hand. Raising here — instead of shipping untested crypto — is
    the honest preparation.
    """
    raise NotImplementedError(
        "ed25519_not_wired: Ed25519 is the preferred key type where "
        "the exchange supports it, but it is implemented at P2 with "
        "a reviewed dependency and the exchange's current signing "
        "documentation, not improvised during preparation")
