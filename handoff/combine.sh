#!/bin/bash
# Build the exact four-branch combination in a throwaway worktree. Merges nothing for real,
# pushes nothing. Usage, from the repository root:
#   bash handoff/combine.sh /tmp/combination            # from today's origin/main
#   MAIN=6e18e19 bash handoff/combine.sh /tmp/check     # tree cf6e07d2, the one tested 2026-12-23
# Remove it afterwards: git worktree remove --force /tmp/combination
set -e
OUT=${1:?where to build it}; HERE=$(cd "$(dirname "$0")" && pwd)
# A cloud session starts from a shallow copy of one branch: without the history these merges
# have no common ancestor, and without the names there is no origin/claude/...
[ "$(git rev-parse --is-shallow-repository)" = true ] && git fetch -q --unshallow origin
git fetch -q origin $(for b in main claude/price-availability claude/nfl-calibration-watch claude/price-transparency claude/price-checks; do echo "+refs/heads/$b:refs/remotes/origin/$b"; done)
git worktree add -q --detach "$OUT" "${MAIN:-origin/main}"; cd "$OUT"
G="git -c user.name=trial -c user.email=trial@example.invalid"
for b in price-availability nfl-calibration-watch price-transparency price-checks; do
  $G merge --no-edit -q "origin/claude/$b" >/dev/null 2>&1 || {
    python3 -B "$HERE/resolve.py" "$b" $(git diff --name-only --diff-filter=U)
    git add -A; $G commit -qm "trial merge claude/$b"; }
  echo "$b $(git rev-parse --short "origin/claude/$b") in"
done
if git grep -nE '^(<{7}|>{7}) ' -- . ; then echo "conflict marks left"; exit 1; fi
echo "tree $(git rev-parse HEAD^{tree})"
