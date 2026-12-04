.PHONY: lint test verify check outdated

BASH_SCRIPTS := $(wildcard bin/executable_* executable_dot_tmux-*.sh dot_local/share/dotfiles/bin/executable_* private_dot_codex/private_hooks/executable_*)
ZSH_SCRIPTS := $(wildcard dot_zsh/*.zsh dot_zsh/lazy/*.zsh)

lint:
	@echo "==> Checking bash syntax"
	@for f in $(BASH_SCRIPTS); do bash -n "$$f"; done
	@echo "==> Checking zsh syntax"
	@for f in $(ZSH_SCRIPTS); do zsh -fn "$$f"; done
	@echo "==> Checking Python syntax"
	@python3 -m py_compile .tests/bootstrap.py
	@echo "==> Checking for CRLF line endings"
	@! git grep -I --files-with-matches $$'\r' -- .
	@echo "==> Checking for accidental literal secret patterns"
	@! git grep -nE '(ops_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|lin_api_[A-Za-z0-9]{20,}|xox[bap]-[A-Za-z0-9-]{15,})' -- .
	@if command -v shellcheck >/dev/null 2>&1; then \
		echo "==> Running shellcheck"; \
		shellcheck -S warning $(BASH_SCRIPTS); \
	else \
		echo "==> shellcheck not installed; skipping"; \
	fi

test:
	@echo "==> Running bootstrap verification suite"
	@python3 .tests/bootstrap.py

verify: lint test

check:
	@echo "==> chezmoi status"
	@status="$$(chezmoi status)"; if [ -n "$$status" ]; then printf '%s\n' "$$status"; exit 1; else echo "clean"; fi
	@echo "==> chezmoi doctor"
	@chezmoi doctor | grep -E '(source-dir|working-tree|secret-command|warning|error)' || true
	@echo "==> Brewfile check"
	@brew bundle check --no-upgrade --file="$$HOME/.Brewfile"
	@echo "==> mise current"
	@mise current

outdated:
	@brew bundle list --brews --file="$$HOME/.Brewfile" | xargs brew outdated --formula --verbose
