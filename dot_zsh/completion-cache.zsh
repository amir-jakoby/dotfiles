# Generate alongside the old cache so concurrent shells only source complete files.
__refresh_completion_cache() {
  local cmd=$1 force=$2 file="$ZSH_COMPLETIONS_DIR/_$1" executable tmp
  shift 2
  (( force )) || [[ ! -s $file ]] || return 0
  executable=${commands[$cmd]:-}
  if [[ $cmd == opencode && -x "$HOME/.opencode/bin/opencode" ]]; then
    executable="$HOME/.opencode/bin/opencode"
  fi
  [[ -n $executable ]] || return 0

  tmp=$(mktemp "$file.XXXXXXXX") || return 1
  if "$executable" "$@" >| "$tmp" 2>/dev/null && [[ -s $tmp ]] && command mv -f "$tmp" "$file"; then
    return 0
  fi
  command rm -f "$tmp"
  (( force )) && print -u2 "Could not refresh $cmd completions"
  return 1
}

__refresh_completions() {
  local cmd failed=0
  for cmd in kubectl atmos drata remote-operator; do
    __refresh_completion_cache "$cmd" "$1" completion zsh || failed=1
  done
  __refresh_completion_cache carapace "$1" _carapace zsh || failed=1
  __refresh_completion_cache opencode "$1" completion || failed=1
  __refresh_completion_cache clerk "$1" completions zsh || failed=1
  return $failed
}

zsh-refresh-completions() {
  __refresh_completions 1
}
