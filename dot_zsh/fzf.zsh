# -*- mode: sh -*-

#
# fzf (https://github.com/junegunn/fzf) configuration.
#

# Homebrew fzf installation (prefer modern `fzf --zsh` with legacy fallback)
if [[ -o zle && -t 0 && -t 1 ]]; then
  if (( $+commands[fzf] )) && __cached_eval fzf "" fzf --zsh; then
    :
  elif [[ -d /opt/homebrew/opt/fzf/shell ]]; then
    source /opt/homebrew/opt/fzf/shell/key-bindings.zsh
    source /opt/homebrew/opt/fzf/shell/completion.zsh
  fi
fi

# fzf options
export FZF_DEFAULT_OPTS='--height 45% --layout=reverse --border'

# Use fd if available (faster than find)
if (( $+commands[fd] )); then
  export FZF_DEFAULT_COMMAND='fd --type f --hidden --follow --exclude .git'
  export FZF_CTRL_T_COMMAND="$FZF_DEFAULT_COMMAND"
  export FZF_ALT_C_COMMAND='fd --type d --hidden --follow --exclude .git'
fi

# File and directory previews
if (( $+commands[bat] )); then
  export FZF_CTRL_T_OPTS="--preview 'bat -n --color=always --line-range :300 {}'"
fi
if (( $+commands[eza] )); then
  export FZF_ALT_C_OPTS="--preview 'eza --tree --level=2 --color=always {}'"
fi

# fzf-tab: Replace zsh's default completion menu with fzf
if [[ -o zle && -t 0 && -t 1 ]]; then
  # Only source standalone fallback if sheldon has not already loaded fzf-tab.
  if (( ! $+functions[_fzf_tab_complete] )) && [[ -f ~/.zsh/plugins/fzf-tab/fzf-tab.plugin.zsh ]]; then
    source ~/.zsh/plugins/fzf-tab/fzf-tab.plugin.zsh
  fi

  if (( $+functions[_fzf_tab_complete] )) || [[ -f ~/.zsh/plugins/fzf-tab/fzf-tab.plugin.zsh ]]; then
    # Basic settings
    zstyle ':fzf-tab:*' fzf-flags --height=50% --layout=reverse
    zstyle ':fzf-tab:*' prefix ''  # Remove · prefix

    if (( $+commands[eza] )); then
      zstyle ':fzf-tab:complete:cd:*' fzf-preview 'eza -1 --color=always $realpath'
      zstyle ':fzf-tab:complete:__zoxide_z:*' fzf-preview 'eza -1 --color=always $realpath'
    fi

    # Override default %F{yellow} format with plain text (fzf doesn't render zsh prompt codes)
    zstyle ':completion:*:descriptions' format '-- %d --'
    zstyle ':completion:*:messages' format '-- %d --'
    zstyle ':completion:*:warnings' format '-- no matches --'

    # Sawmills palette for sm completions
    zstyle ':fzf-tab:complete:sm:*' fzf-flags --height=50% --layout=reverse --border --ansi \
      '--color=fg:#EDEDED,bg:#0B0E14,hl:#E879F9,fg+:#FFFFFF,bg+:#1B2230,hl+:#E879F9' \
      '--color=info:#7C5CFF,border:#7C5CFF,prompt:#7C5CFF,pointer:#22C55E,marker:#E879F9,spinner:#7C5CFF,header:#7C5CFF'

    zstyle ':completion:*:sm:*:descriptions' format '%F{#7C5CFF}» %d%f'
    zstyle ':completion:*:sm:*:messages' format '%F{#E879F9}%d%f'
    zstyle ':completion:*:sm:*:warnings' format '%F{#FF6E66}%d%f'
    zstyle ':completion:*:sm:*:corrections' format '%F{#E879F9}%d%f'
  fi
fi
