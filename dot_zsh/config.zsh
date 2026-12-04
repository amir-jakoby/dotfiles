#
# Shell configuration
#

# History configuration (Zsh)
export HISTFILE=~/.zsh_history
export HISTSIZE=50000
export SAVEHIST=50000
setopt HIST_IGNORE_SPACE
setopt HIST_IGNORE_ALL_DUPS

# Prevent Ctrl-D from exiting shell
set -o ignoreeof

# Notify when background jobs terminate
set -o notify
