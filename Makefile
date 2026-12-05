.PHONY: lint test verify check outdated brew-drift touchid-sudo sync-mini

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
	@echo "==> Checking for accidental literal secret or private-host patterns"
	@! git grep -nE '(ops_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|lin_api_[A-Za-z0-9]{20,}|xox[bap]-[A-Za-z0-9-]{15,}|AIza[0-9A-Za-z_-]{30,}|AKIA[0-9A-Z]{16})' -- . ':!Makefile'
	@! git grep -nE '(tail[0-9a-f]{4,}\.ts\.net|100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\.[0-9]+\.[0-9]+|op://[a-z0-9]{26}/|/Users/[a-zA-Z0-9._-]+)' -- . ':!Makefile'
	@if command -v shellcheck >/dev/null 2>&1; then \
		echo "==> Running shellcheck"; \
		shellcheck -S warning $(BASH_SCRIPTS); \
	else \
		echo "==> shellcheck not installed; skipping"; \
	fi
	@if command -v actionlint >/dev/null 2>&1; then \
		echo "==> Running actionlint"; \
		actionlint; \
	else \
		echo "==> actionlint not installed; skipping"; \
	fi
	@if command -v gitleaks >/dev/null 2>&1; then \
		echo "==> Running gitleaks"; \
		gitleaks dir --no-banner --redact .; \
	else \
		echo "==> gitleaks not installed; skipping"; \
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

brew-drift:
	@echo "==> Formulae/casks installed locally but absent from ~/.Brewfile"
	@brew bundle cleanup --file="$$HOME/.Brewfile"

touchid-sudo:
	@if grep -q 'pam_tid.so' /etc/pam.d/sudo_local 2>/dev/null; then \
		echo "TouchID for sudo is already enabled in /etc/pam.d/sudo_local"; \
	else \
		echo "Enabling TouchID for sudo in /etc/pam.d/sudo_local (requires sudo password once)"; \
		sed 's/^#auth/auth/' /etc/pam.d/sudo_local.template | sudo tee /etc/pam.d/sudo_local >/dev/null; \
		echo "TouchID for sudo enabled."; \
	fi

sync-mini:
	@ssh macmini 'export PATH="/opt/homebrew/bin:$$PATH"; cd ~/.local/share/chezmoi && git pull --ff-only && chezmoi apply && make check'
