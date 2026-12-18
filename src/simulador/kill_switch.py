"""Operational emergency stop (kill switch), offline preparation.

Gate P2 preparation, 2026-12-17. The offline guard in ``testnet.py``
already *validates* a ``kill_switch_active`` flag; this module is the
switch itself: one explicit action engages it, every opening order
must consult it, and releasing it is a deliberate, recorded act —
never a timeout, never automatic.

Rules, by construction:

- Engaging requires a written reason. So does releasing: "who turned
  it back on, and why" must always have an answer.
- With a ``path``, the flag is a file, so it survives a restart and
  can be engaged from outside the process (touching the file is
  enough — a present but unreadable/corrupt flag counts as ACTIVE,
  fail closed). Writes are atomic (temporary file + replace).
- The switch blocks *opening* risk only. It never blocks querying,
  cancelling or reduce-only (closing) orders: a safety switch must
  never trap an open position (same rule as the guard).
- Cancelling an order is NOT closing a position. Engaging this
  switch cancels nothing and closes nothing by itself; the runbook
  (RUNBOOK_TESTNET.md) says what the operator does next, in order.

Nothing here connects to an exchange, holds a key or moves money —
fictitious or otherwise. Today it is exercised only against the
in-memory mock transport; testnet itself stays behind gate P1 plus
an express, recorded decision (PORTAO.md).
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path


def _now_ms() -> int:
    return int(time.time() * 1000)


@dataclass(frozen=True)
class KillSwitchStatus:
    active: bool
    reason: str | None = None
    engaged_at_ms: int | None = None
    source: str = "memory"  # "memory" | "file" | "file_unreadable"


class KillSwitch:
    """Emergency stop, in memory and optionally as a flag file.

    ``clock_ms`` is injectable so tests are deterministic. The flag
    file, when given, is the source of truth: a second process (or a
    human with ``touch``) can stop this one, and a restart does not
    silently re-arm trading.
    """

    def __init__(self, path=None, clock_ms=_now_ms):
        self._path = Path(path) if path is not None else None
        self._clock_ms = clock_ms
        self._memory = KillSwitchStatus(active=False)
        self._history: list[dict] = []

    # -- reading -------------------------------------------------------

    def status(self) -> KillSwitchStatus:
        if self._path is None:
            return self._memory
        try:
            self._path.lstat()
        except FileNotFoundError:
            return KillSwitchStatus(active=False, source="file")
        except OSError:
            # Cannot even stat the flag: unknown is stopped.
            return KillSwitchStatus(
                active=True,
                reason="flag file cannot be inspected (fail closed)",
                source="file_unreadable")
        # lstat, not exists(): a dangling symlink flag (target cleaned
        # up, link left) read as "off" (2026-12-18 hunt). Anything
        # present at the path is a stop until deliberately released.
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            reason = data["reason"]
            engaged = data["engaged_at_ms"]
            if not isinstance(reason, str) or not reason.strip() \
                    or isinstance(engaged, bool) \
                    or not isinstance(engaged, int):
                raise ValueError("malformed flag")
        except Exception:
            # Present but unreadable = somebody stopped the machine,
            # or the disk is lying. Both mean: stay stopped.
            return KillSwitchStatus(
                active=True,
                reason="flag file present but unreadable (fail closed)",
                source="file_unreadable")
        return KillSwitchStatus(active=True, reason=reason,
                                engaged_at_ms=engaged, source="file")

    def is_active(self) -> bool:
        return self.status().active

    @property
    def history(self) -> tuple:
        """Engage/release acts performed through this instance."""
        return tuple(self._history)

    # -- acting --------------------------------------------------------

    @staticmethod
    def _require_reason(reason, action):
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError(
                f"kill_switch_reason_required: {action} the kill "
                "switch requires a written reason; an unexplained "
                "stop (or restart) is an incident, not an operation")
        return reason.strip()

    def engage(self, reason) -> KillSwitchStatus:
        """Stop all opening orders now. Idempotent: engaging an
        already-engaged switch keeps the FIRST reason (the original
        incident must not be overwritten by later noise)."""
        reason = self._require_reason(reason, "engaging")
        current = self.status()
        if current.active:
            return current
        engaged = int(self._clock_ms())
        if self._path is not None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(self._path.suffix + ".tmp")
            tmp.write_text(json.dumps(
                {"reason": reason, "engaged_at_ms": engaged}),
                encoding="utf-8")
            os.replace(tmp, self._path)
        else:
            self._memory = KillSwitchStatus(
                active=True, reason=reason, engaged_at_ms=engaged)
        self._history.append({"action": "engage", "reason": reason,
                              "at_ms": engaged})
        return self.status()

    def release(self, reason) -> KillSwitchStatus:
        """Re-arm, deliberately. There is no automatic release and no
        timer: the operator states what was understood/fixed. The
        runbook requires reconciliation (local state x exchange)
        before this is called."""
        reason = self._require_reason(reason, "releasing")
        if not self.status().active:
            return self.status()
        if self._path is not None:
            self._path.unlink(missing_ok=True)
        else:
            self._memory = KillSwitchStatus(active=False)
        self._history.append({"action": "release", "reason": reason,
                              "at_ms": int(self._clock_ms())})
        return self.status()
