#!/usr/bin/env bash

set -euo pipefail

pane_id="${1:-}"
window_id="${2:-}"

[ -n "$pane_id" ] || exit 0
[ -n "$window_id" ] || exit 0

plugin_script="${HOME}/.tmux/plugins/tmux-agent-indicator/scripts/pane-focus-in.sh"

strip_state_prefix() {
    printf '%s' "$1" | sed -E 's/^(◐|◓|◑|◒|✓|✅|⏳|⌛|✔️|⚠️)[[:space:]]+//'
}

strip_title_prefix() {
    printf '%s' "$1" | sed -E 's/^(✳|⠋|⠙|⠹|⠸|⠼|⠴|⠦|⠧|⠇|⠏)[[:space:]]+//'
}

normalize_idle_window_title() {
    local live_agent live_state current_name cleaned_name pane_title cleaned_title pane_cmd pane_path fallback_name desired_prefix desired_name

    live_agent="$(tmux show-option -pvt "$pane_id" @agent_name 2>/dev/null | sed 's/^[^ ]* //' || true)"
    live_state="$(tmux show-option -pvt "$pane_id" @agent_state 2>/dev/null | sed 's/^[^ ]* //' || true)"
    [ -z "$live_agent" ] || return 0
    [ -z "$live_state" ] || return 0

    current_name="$(tmux display-message -p -t "$window_id" '#W' 2>/dev/null || true)"
    case "$current_name" in
        ◐\ *|◓\ *|◑\ *|◒\ *|✓\ *|✅\ *|⏳\ *|⌛\ *|✔️\ *|⚠️\ *) ;;
        *) return 0 ;;
    esac

    cleaned_name="$(strip_state_prefix "$current_name")"
    pane_title="$(tmux display-message -p -t "$pane_id" '#{pane_title}' 2>/dev/null || true)"
    cleaned_title="$(strip_title_prefix "$pane_title")"
    pane_cmd="$(tmux display-message -p -t "$pane_id" '#{pane_current_command}' 2>/dev/null || true)"
    pane_path="$(tmux display-message -p -t "$pane_id" '#{pane_current_path}' 2>/dev/null || true)"
    fallback_name="$(basename "${pane_path:-/}")"

    desired_prefix=""
    case "$pane_title" in
        "✳ Claude Code"|✳\ Claude\ Code*|✳\ Review\ *|✳\ Scan\ *|✳\ *)
            desired_prefix="✨ "
            ;;
    esac
    case "$pane_cmd" in
        codex|codex-aarch64-a)
            [ -n "$desired_prefix" ] || desired_prefix="⚙️ "
            ;;
        opencode)
            [ -n "$desired_prefix" ] || desired_prefix="💻 "
            ;;
    esac

    desired_name=""
    case "$pane_title" in
        ✳\ *|⠋\ *|⠙\ *|⠹\ *|⠸\ *|⠼\ *|⠴\ *|⠦\ *|⠧\ *|⠇\ *|⠏\ *)
            desired_name="$cleaned_title"
            ;;
    esac
    desired_name="${desired_name:-$cleaned_name}"
    if [ "$desired_name" = "Claude Code" ] && [ -n "$desired_prefix" ]; then
        desired_name="Claude Code"
    fi
    desired_name="${desired_name:-$fallback_name}"
    desired_name="$(printf '%s' "$desired_name" | sed -E 's/^(Bash|Edit|Read|Write|Grep|Glob|Agent|WebSearch|WebFetch)[[:space:]]+//')"
    desired_name="${desired_name# }"
    [ -n "$desired_name" ] || return 0

    tmux rename-window -t "$window_id" "${desired_prefix}${desired_name}" 2>/dev/null || true
}

if [ -x "$plugin_script" ]; then
    "$plugin_script" "$pane_id" "$window_id" >/dev/null 2>&1 || true
fi

normalize_idle_window_title
