# Load direnv if installed
if (( $+commands[direnv] )); then
  __cached_eval direnv "" direnv hook zsh
fi
