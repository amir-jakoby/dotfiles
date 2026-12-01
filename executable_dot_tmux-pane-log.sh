#!/usr/bin/env bash
set -euo pipefail
pane_ref="${1:-unknown}"
while IFS= read -r line; do
  clean="$(printf '%s' "$line" | sed -E $'s/\x1B\[[0-9;?]*[ -/]*[@-~]//g')"
  printf '%s pane=%s %s\n' "$(date +%Y-%m-%dT%H:%M:%S%z)" "$pane_ref" "$clean" >> "$HOME/.tmux-agent-output.log"
done
