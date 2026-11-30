#!/usr/bin/env bash

set -euo pipefail

cache_dir="${HOME}/.cache/tmux-agent-control"
mkdir -p "$cache_dir"

safe_session_name() {
    printf '%s' "$1" | tr '/:' '__'
}

session_arg="${2:-}"
if [ -z "$session_arg" ] && command -v tmux >/dev/null 2>&1; then
    session_arg="$(tmux display-message -p '#{session_name}' 2>/dev/null || true)"
fi

session_key="$(safe_session_name "${session_arg:-default}")"
pidfile="${cache_dir}/${session_key}.pid"
snapshot_file="${cache_dir}/${session_key}.snapshot.tsv"
events_file="${cache_dir}/${session_key}.events.log"
log_file="${cache_dir}/${session_key}.log"

strip_state_prefix() {
    printf '%s' "$1" | sed -E 's/^([·•⠿⠄]{3}[[:space:]]+)?((◐|◓|◑|◒|✓|✅|⏳|⌛|✔️|⚠️|✨|⚙️|💻|🤖|claude[·•]+|codex[·•]+|opencode[·•]+|open[·•]+|cl[·•]+|cx[·•]+|op[·•]+)[[:space:]]+)+//'
}

strip_braille_prefix() {
    printf '%s' "$1" | sed -E 's/^(✳|⠂|⠋|⠙|⠹|⠸|⠼|⠴|⠦|⠧|⠇|⠏)[[:space:]]+//'
}

resolve_base_title() {
    local pane_id="$1"
    local essence pane_title current_name pane_path fallback agent

    essence="$(tmux display-message -p -t "$pane_id" '#{@agent_essence}' 2>/dev/null || true)"
    essence="$(strip_state_prefix "$essence")"
    essence="$(strip_braille_prefix "$essence")"
    essence="${essence# }"
    if [ -n "$essence" ] && [ "$essence" != "/" ]; then
        printf '%s' "$essence"
        return
    fi

    pane_title="$(tmux display-message -p -t "$pane_id" '#{pane_title}' 2>/dev/null || true)"
    pane_title="$(strip_braille_prefix "$pane_title")"
    if [ -n "$pane_title" ] && [ "$pane_title" != "/" ]; then
        printf '%s' "$pane_title"
        return
    fi

    current_name="$(tmux display-message -p -t "$pane_id" '#W' 2>/dev/null || true)"
    current_name="$(strip_state_prefix "$current_name")"
    current_name="$(strip_braille_prefix "$current_name")"
    current_name="$(printf '%s' "$current_name" | sed -E 's/^(Bash|Edit|Read|Write|Grep|Glob|Agent|WebSearch|WebFetch)[[:space:]]+//')"
    current_name="${current_name# }"
    if [ -n "$current_name" ] && [ "$current_name" != "/" ]; then
        printf '%s' "$current_name"
        return
    fi

    agent="$(tmux display-message -p -t "$pane_id" '#{@agent_name}' 2>/dev/null || true)"
    case "$agent" in
        claude) printf 'Claude' ; return ;;
        codex) printf 'Codex' ; return ;;
        opencode) printf 'Opencode' ; return ;;
    esac

    pane_path="$(tmux display-message -p -t "$pane_id" '#{pane_current_path}' 2>/dev/null || true)"
    fallback="$(basename "${pane_path:-/}")"
    [ "$fallback" = "/" ] && fallback="agent"
    printf '%s' "$fallback"
}

build_running_title() {
    local agent="$1"
    local prefix="$2"
    local base="$3"
    local lowered_base
    local normalized_base
    local icon

    lowered_base="$(printf '%s' "$base" | tr '[:upper:]' '[:lower:]')"
    normalized_base="$(printf '%s' "$lowered_base" | sed -E 's/[·•]+$//')"

    case "$agent" in
        claude) icon='✨' ;;
        codex) icon='⚙️' ;;
        opencode) icon='💻' ;;
        *) icon='🤖' ;;
    esac

    case "$normalized_base" in
        ""|/|agent|claude|codex|opencode)
            printf '%s  %s %s' "$prefix" "$icon" "$agent"
            ;;
        *)
            printf '%s  %s %s' "$prefix" "$icon" "$base"
            ;;
    esac
}

pane_title_frame() {
    local pane_title="$1"
    local spinner

    spinner="$(printf '%s' "$pane_title" | sed -E 's/^([✳⠂⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏]).*/\1/')"
    case "$spinner" in
        ⠂|⠋|⠙|⠹) printf '0' ;;
        ⠸|⠼|⠴|⠦) printf '1' ;;
        ⠧|⠇|⠏|✳) printf '2' ;;
        *) printf '0' ;;
    esac
}

running_prefix() {
    local agent="$1"
    local frame="$2"

    case "$agent" in
        claude)
            case "$frame" in
                0) printf '⠿⠄⠄' ;;
                1) printf '⠄⠿⠄' ;;
                *) printf '⠄⠄⠿' ;;
            esac
            ;;
        codex)
            case "$frame" in
                0) printf '⠿⠄⠄' ;;
                1) printf '⠄⠿⠄' ;;
                *) printf '⠄⠄⠿' ;;
            esac
            ;;
        opencode)
            case "$frame" in
                0) printf '⠿⠄⠄' ;;
                1) printf '⠄⠿⠄' ;;
                *) printf '⠄⠄⠿' ;;
            esac
            ;;
        *)
            case "$frame" in
                0) printf '⠿⠄⠄' ;;
                1) printf '⠄⠿⠄' ;;
                *) printf '⠄⠄⠿' ;;
            esac
            ;;
    esac
}

refresh_running_titles() {
    local session_name="$1"
    local tick="${2:-0}"
    local pane_id state agent window_id pane_title base frame prefix title

    while IFS=$'\t' read -r pane_id state agent window_id pane_title; do
        [ "$state" = "running" ] || continue
        [ -n "$agent" ] || continue
        base="$(resolve_base_title "$pane_id")"
        frame="$(( tick % 3 ))"
        prefix="$(running_prefix "$agent" "$frame")"
        title="$(build_running_title "$agent" "$prefix" "$base")"
        tmux rename-window -t "$window_id" "$title" 2>/dev/null || true
    done < <(tmux list-panes -s -t "$session_name" -F '#{pane_id}	#{@agent_state}	#{@agent_name}	#{window_id}	#{pane_title}' 2>/dev/null || true)

    return 0
}

is_running() {
    pgrep -f "/Users/amirjakoby/.tmux-agent-control-mode.sh run ${session_arg:-default}" >/dev/null 2>&1
}

write_snapshot() {
    local session_name="$1"
    tmux list-panes -s -t "$session_name" -F '#{session_name}	#{window_index}	#{pane_index}	#{pane_id}	#{pane_current_command}	#{pane_current_path}	#{pane_title}	#{@agent_name}	#{@agent_state}	#{@agent_display}	#{@agent_updated_at}' > "$snapshot_file" 2>/dev/null || true
}

start_sidecar() {
    local session_name="$1"
    tmux has-session -t "$session_name" >/dev/null 2>&1 || exit 0
    if is_running; then
        exit 0
    fi
    nohup "$0" run "$session_name" >>"$log_file" 2>&1 &
}

stop_sidecar() {
    pkill -f "/Users/amirjakoby/.tmux-agent-control-mode.sh run ${session_arg:-default}" >/dev/null 2>&1 || true
}

summary() {
    local session_name="$1"
    if is_running; then
        printf 'control: on (%s)' "$session_name"
    else
        printf 'control: off'
    fi
}

status_view() {
    local session_name="$1"
    while true; do
        clear
        printf 'tmux control-mode sidecar  session=%s  %s  %s\n\n' "$session_name" "$(summary "$session_name")" "$(date '+%Y-%m-%d %H:%M:%S')"
        if [ -s "$snapshot_file" ]; then
            printf '%-10s %-16s %-8s %-20s %-26s %-20s\n' "pane" "cmd" "state" "path" "display" "updated"
            printf '%-10s %-16s %-8s %-20s %-26s %-20s\n' "----------" "----------------" "--------" "--------------------" "--------------------------" "--------------------"
            while IFS=$'\t' read -r session win pane pane_id pane_cmd pane_path pane_title agent state display updated_at; do
                printf '%-10s %-16s %-8s %-20s %-26s %-20s\n' \
                    "${session}:${win}.${pane}" \
                    "${pane_cmd:0:16}" \
                    "${state:--}" \
                    "${pane_path:0:20}" \
                    "${display:0:26}" \
                    "${updated_at:0:20}"
            done < "$snapshot_file"
        else
            printf 'No snapshot yet.\n'
        fi
        printf '\nq quit  s start  x stop  r refresh\n'
        if ! IFS= read -rsn1 -t 1 key; then
            continue
        fi
        case "$key" in
            q|Q) exit 0 ;;
            s|S) start_sidecar "$session_name" ;;
            x|X) stop_sidecar ;;
            r|R) write_snapshot "$session_name" ;;
        esac
    done
}

run_sidecar() {
    local session_name="$1"
    local tick=0

    while tmux has-session -t "$session_name" >/dev/null 2>&1; do
        write_snapshot "$session_name"
        refresh_running_titles "$session_name" "$tick"
        printf '%s poll %s\n' "$(date '+%Y-%m-%dT%H:%M:%S%z')" "$session_name" >> "$events_file"
        tick=$((tick + 1))
        sleep 0.23
    done
}

command_name="${1:-status}"

case "$command_name" in
    start|ensure) start_sidecar "$session_arg" ;;
    stop) stop_sidecar ;;
    run) run_sidecar "$session_arg" ;;
    tick) write_snapshot "$session_arg"; refresh_running_titles "$session_arg" "0" ;;
    summary) summary "$session_arg" ;;
    status) status_view "$session_arg" ;;
    refresh) write_snapshot "$session_arg" ;;
    *) exit 1 ;;
esac
