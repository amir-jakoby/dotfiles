# -*- mode: sh -*-

#
# Modern CLI tools integration
#

# zoxide - smarter cd (https://github.com/ajeetdsouza/zoxide)
if (( $+commands[zoxide] )); then
  __cached_eval zoxide "" zoxide init zsh
fi

# atuin - shell history sync (https://github.com/atuinsh/atuin)
if (( $+commands[atuin] )); then
  __cached_eval atuin "" atuin init zsh --disable-up-arrow
fi

# eza - modern ls (https://github.com/eza-community/eza)
if (( $+commands[eza] )); then
  alias l='eza'
  alias ls='eza'
  alias ll='eza -l --git --icons'
  alias la='eza -la --git --icons'
  alias lt='eza --tree --level=2 --icons'
  alias lta='eza --tree --level=2 -a --icons'
else
  alias l='ls -alh'
  alias ll='ls -lh'
  alias lll='ls -ah'
fi

# lazygit - terminal git UI (https://github.com/jesseduffield/lazygit)
if (( $+commands[lazygit] )); then
  alias lg='lazygit'
fi

# worktrunk - git worktrees for parallel AI agents (https://worktrunk.dev)
if (( $+commands[wt] )); then
  __cached_eval worktrunk "" wt config shell init zsh
fi

# btop / duf / dust conveniences
if (( $+commands[btop] )); then
  alias top='btop'
fi

# yazi - terminal file manager (https://github.com/sxyazi/yazi)
# Wrapper to cd to directory on exit:
if (( $+commands[yazi] )); then
  function y() {
    local tmp cwd
    tmp="$(mktemp -t "yazi-cwd.XXXXXX")"
    yazi "$@" --cwd-file="$tmp"
    if cwd="$(cat -- "$tmp")" && [ -n "$cwd" ] && [ "$cwd" != "$PWD" ]; then
      cd -- "$cwd"
    fi
    rm -f -- "$tmp"
  }
fi
