#!/usr/bin/env bash
# Append a dated entry to docs/progress-log.md, commit it, and push.
# Usage: scripts/log_progress.sh "what I did today" ["second thing" ...]
set -euo pipefail
[ $# -ge 1 ] || { echo "usage: $0 \"what I did\" [...]" >&2; exit 1; }
cd "$(git rev-parse --show-toplevel)"
LOG=docs/progress-log.md
TODAY=$(date +%F)
grep -q "^## $TODAY\$" "$LOG" || printf '\n## %s\n' "$TODAY" >> "$LOG"
for item in "$@"; do printf -- '- %s\n' "$item" >> "$LOG"; done
git config user.name >/dev/null || git config user.name "Grace Wanja"
git config user.email >/dev/null || git config user.email "gwanja256@gmail.com"
git add -A
git commit -m "Daily progress $TODAY: $1"
git push -u origin HEAD
