"""Item 13 guard: no moving action tag, no unpinned install (2026-12-18).

The scheduled cycle runs with a write token, so what executes there
must be exactly what was verified: actions pinned to full commit
SHAs (resolved from the official actions/* repositories two ways and
proved in read-only CI before landing -- the update path is written
in each workflow), and Python dependencies hash-locked in
.github/workflows/requirements-locked.txt. Plain text parsing on
purpose: no YAML dependency for a guard this small, and a line this
parser cannot recognise as pinned fails instead of passing quietly.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
LOCK = WORKFLOWS / "requirements-locked.txt"

USES = re.compile(r"^\s*-?\s*uses:\s*(\S+)\s*(?:#\s*(.*))?$")
PINNED = re.compile(r"^([\w.-]+/[\w.-]+(?:/[\w./-]+)?)@([0-9a-f]{40})$")
VERSION = re.compile(r"^v\d+\.\d+\.\d+$")


def _workflows():
    files = sorted(WORKFLOWS.glob("*.yml"))
    assert files, "no workflows found; the guard would pass on nothing"
    return files


def test_every_action_is_pinned_to_a_full_sha_with_its_exact_version():
    seen = {}
    for path in _workflows():
        for number, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), 1):
            match = USES.match(line)
            if not match:
                continue
            reference, comment = match.group(1), (match.group(2) or "")
            pinned = PINNED.match(reference)
            assert pinned, (
                f"{path.name}:{number} uses {reference!r}, not a full "
                "40-character commit SHA; moving tags execute whatever "
                "the tag points at that hour (see the update path in "
                "the workflow header)")
            assert VERSION.match(comment.strip()), (
                f"{path.name}:{number} pins a SHA without the exact "
                f"release version in the trailing comment: {line!r}")
            action, sha = pinned.groups()
            previous = seen.setdefault(action, (sha, comment.strip()))
            assert previous == (sha, comment.strip()), (
                f"{action} is pinned differently across workflows "
                f"({previous} vs {(sha, comment.strip())}); update "
                "every workflow together")
    assert seen, "no uses: line found; the guard would pass on nothing"


def test_no_workflow_installs_anything_unpinned():
    installing = []
    for path in _workflows():
        text = path.read_text(encoding="utf-8")
        assert "--upgrade pip" not in text, (
            f"{path.name} upgrades pip unpinned again")
        assert ".[dev]" not in text, (
            f"{path.name} installs the open [dev] ranges again; the "
            "hash lock is the workflow dependency set")
        for line in text.splitlines():
            stripped = line.strip()
            if "pip install" not in stripped or stripped.startswith("#"):
                continue
            installing.append(path.name)
            assert ("--require-hashes" in stripped
                    and "requirements-locked.txt" in stripped) or (
                        "install -e . --no-deps --no-build-isolation"
                        in stripped), (
                f"{path.name} has an install line that is neither the "
                f"hash lock nor the no-deps editable install: {line!r}")
    assert installing, "no install line found; the guard checks nothing"


def test_the_lock_pins_every_dependency_to_one_version_and_hash():
    text = LOCK.read_text(encoding="utf-8")
    entries = re.findall(
        r"^([A-Za-z0-9_.-]+)==([^\s\\]+) \\\n\s+--hash=sha256:([0-9a-f]{64})$",
        text, re.MULTILINE)
    names = [name.lower() for name, _, _ in entries]
    # The cycle's runtime dependency, its test gate, and the build
    # backend the editable install uses without build isolation.
    for needed in ("requests", "pytest", "setuptools"):
        assert needed in names, f"the lock lost {needed}"
    assert len(names) == len(set(names)), "a dependency is locked twice"
    # Nothing may hide beside the recognised entries: every non-comment,
    # non-blank line belongs to one entry or its hash.
    body = [line for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    assert len(body) == 2 * len(entries), (
        "the lock has lines that are not a pinned version plus its "
        f"SHA-256: {body!r}")
