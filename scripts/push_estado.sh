#!/usr/bin/env bash
# Commit state/ and push it safely (slice S20, SAFE_PUSH.md).
#
# The live workflow used a bare `git push`: any code push landing while
# a cycle ran rejected the cycle's state commit. This script instead
# fetches and MERGES the remote branch and retries, a bounded number of
# times. It never forces, never rebases published history, and on a
# real merge conflict it aborts the merge and exits non-zero -- the run
# turns red and the next hourly cycle starts from the remote state,
# which is strictly better than guessing which state is true. A
# same-file state conflict cannot come from two hosted cycles (the
# workflow's concurrency group serialises them); it can only be a
# human/integrator push that touched state/, and silently picking a
# side (-X ours/theirs) would discard the other side's record without
# a trace. Red, plus the failed cycle's state/ uploaded as a run
# artifact, loses at most one hour and hides nothing.
#
# Adversarial round 2026-12-18 fixed three demonstrated defects
# (tests/test_push_estado.py, each red before the fix):
#   1. the old loop merged after its LAST failed push and exited 1
#      without ever pushing the merged result -- retries are now
#      merge-and-push rounds, so every merge gets its push;
#   2. it merged origin/<branch>, which only moves if the clone's
#      fetch refspec maps it; without that refspec every retry merged
#      a stale ref and failed -- it now merges FETCH_HEAD, the ref
#      the fetch just wrote;
#   3. a failed fetch (transient network) killed the script at once
#      under `set -e`, so the bounded retries never happened for the
#      most likely failure -- fetch failure is now retryable, with a
#      small linear backoff (PUSH_ESTADO_ESPERA seconds x round,
#      default 3; tests set 0).
#
# Usage: scripts/push_estado.sh [branch]   (default: current branch)
# Identity must already be configured (the workflow sets the agent's
# noreply identity). Only state/ is ever added: a dirty or untracked
# file anywhere else (a local proposal, a report) cannot ride along.
set -euo pipefail

branch="${1:-$(git rev-parse --abbrev-ref HEAD)}"
tentativas="${PUSH_ESTADO_TENTATIVAS:-5}"
espera="${PUSH_ESTADO_ESPERA:-3}"

git add state/
if git diff --cached --quiet; then
  echo "push_estado: no state change to commit"
else
  git commit -m "Agent: hourly cycle (paper trading)"
fi

if git push origin "HEAD:$branch"; then
  echo "push_estado: pushed on attempt 1"
  exit 0
fi

for i in $(seq 1 "$tentativas"); do
  echo "push_estado: push rejected; retry $i/$tentativas: fetching and merging origin/$branch"
  if ! git fetch origin "$branch"; then
    echo "push_estado: fetch failed (transient?); backing off" >&2
    sleep $((espera * i))
    continue
  fi
  # Both sides touched the SAME state/ file since the base?  Red
  # BEFORE merging
  # (2026-12-18 hunt): git only conflicts on the same lines, so an
  # integrator push changing caixa_usd and a cycle changing ciclos
  # auto-merged into a Franken-state neither side wrote -- and
  # pushed it, exit 0, without a word.  The header's promise was
  # red rather than guessing which state is true; a textual merge
  # of two states is exactly that guess.  Code-only remote work,
  # the normal race, merges exactly as before.
  # Different state files still merge clean (tested policy); the
  # same file never does, conflict markers or not.
  base="$(git merge-base HEAD FETCH_HEAD || true)"
  comuns=""
  if [ -n "$base" ]; then
    comuns="$(comm -12 \
      <(git diff --name-only "$base" HEAD -- state/ | sort) \
      <(git diff --name-only "$base" FETCH_HEAD -- state/ | sort))"
  fi
  if [ -n "$comuns" ]; then
    echo "push_estado: MERGE CONFLICT with origin/$branch -- both sides changed state/ file(s) since the base ($(echo $comuns)); refusing a textual merge of two states, nothing forced; next cycle starts from the remote state" >&2
    exit 1
  fi
  if ! git merge --no-edit FETCH_HEAD; then
    git merge --abort || true
    echo "push_estado: MERGE CONFLICT with origin/$branch -- aborted, nothing forced; next cycle starts from the remote state" >&2
    exit 1
  fi
  if git push origin "HEAD:$branch"; then
    echo "push_estado: pushed on retry $i (after merging origin/$branch)"
    exit 0
  fi
  sleep $((espera * i))
done

echo "push_estado: still rejected after $tentativas retries -- giving up without forcing" >&2
exit 1
