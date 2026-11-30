#!/usr/bin/env bash

set -euo pipefail

metadata_cmd="${HOME}/bin/tmux-agent-metadata"

running_rows="$("$metadata_cmd" list --agents-only 2>/dev/null | awk -F '\t' '$11 == "running" {print}')"

if [ -z "$running_rows" ]; then
    printf 'No running agents.\n\n'
    printf 'Open this popup when a coding agent is active.\n'
    printf 'Press any key to close.'
    IFS= read -rsn1 _
    exit 0
fi

summary="$(
    printf '%s\n' "$running_rows" |
    awk -F '\t' '{printf "%s:%s.%s %s %s\n", $1, $2, $3, $10, $14}' |
    head -3
)"

printf 'Running agents:\n%s\n\nPress any key to exit the animation.\n' "$summary"
sleep 1

exec /opt/homebrew/bin/pipes.sh -p 2 -t 1 -t 9 -c 6 -c 7 -f 40 -s 13 -r 1200 -R -B -K
