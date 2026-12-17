#!/usr/bin/env bash
# Commit state/ and push it safely (slice S20, OPERACAO.md).
#
# The live workflow used a bare `git push`: any code push landing while
# a cycle ran rejected the cycle's state commit. This script instead
# fetches and MERGES the remote branch and retries, a bounded number of
# times. It never forces, never rebases published history, and on a
# real merge conflict it aborts the merge and exits non-zero -- the run
# turns red and the next hourly cycle starts from the remote state,
# which is strictly better than guessing which state is true.
#
# Usage: scripts/push_estado.sh [branch]   (default: current branch)
# Identity must already be configured (the workflow sets the agent's
# noreply identity). Tested by tests/test_push_estado.py against
# throwaway repositories, including a concurrent push and a conflict.
set -euo pipefail

branch="${1:-$(git rev-parse --abbrev-ref HEAD)}"
tentativas="${PUSH_ESTADO_TENTATIVAS:-5}"

git add state/
if git diff --cached --quiet; then
  echo "push_estado: no state change to commit"
else
  git commit -m "Agent: hourly cycle (paper trading)"
fi

for i in $(seq 1 "$tentativas"); do
  if git push origin "HEAD:$branch"; then
    echo "push_estado: pushed on attempt $i"
    exit 0
  fi
  echo "push_estado: push rejected (attempt $i/$tentativas); fetching and merging origin/$branch"
  git fetch origin "$branch"
  if ! git merge --no-edit "origin/$branch"; then
    git merge --abort || true
    echo "push_estado: MERGE CONFLICT with origin/$branch -- aborted, nothing forced; next cycle starts from the remote state" >&2
    exit 1
  fi
done

echo "push_estado: still rejected after $tentativas attempts -- giving up without forcing" >&2
exit 1
