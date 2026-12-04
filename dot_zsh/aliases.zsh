# vi:syntax=zsh
# -*- mode: sh -*-

#
# Shell aliases.
#

# more is always less
if (( $+commands[less] )); then
  alias more="less"
fi

# Make sure stuff piped through less retains color
alias less="less -R"

# Shortcuts for fixing dumb repls that don't know about arrow keys
if (( $+commands[rlwrap] )); then
  alias clj="rlwrap clj"
  alias clojure="rlwrap clj"
  alias racket="rlwrap racket"
  alias sml="rlwrap sml"
fi

# Docker aliases
alias dc="docker-compose"

# Granted (AWS SSO profile switcher)
alias assume=". assume"
