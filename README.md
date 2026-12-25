# dotfiles

[![Dotfiles bootstrap](https://github.com/amir-jakoby/dotfiles/actions/workflows/bootstrap.yml/badge.svg)](https://github.com/amir-jakoby/dotfiles/actions/workflows/bootstrap.yml)

Declarative, dual-Mac macOS workstations managed with [chezmoi](https://www.chezmoi.io/), [1Password CLI](https://developer.1password.com/docs/cli), [Homebrew](https://brew.sh/), and [mise](https://mise.jdx.dev/).

Designed for **zero-secret-leakage** (per-process credential injection via `dotfiles-with`), **fast interactive & headless shells** (`~150–240 ms` startup, zero errors under `TERM=dumb`), **clean dual-host parity** (`macbook` workstation + `mini` always-on fleet host), and **automated CI verification** across `minimum` and `stable` chezmoi releases.

---

## Architecture

```text
┌──────────────────────┐      ┌─────────────────────────────────────┐
│   1Password Vault    │      │         chezmoi (~/.local/share)    │
│  (Dotfiles vault)    │─────▶│  • Templates (.tmpl)                │
│  via op-service-token│      │  • Idempotent merges (modify_*)     │
│  (mode 0600 on host) │      │  • Host profiles: macbook | mini    │
└──────────┬───────────┘      └──────────────────┬──────────────────┘
           │                                     │
           │ on-demand per process               │ chezmoi apply
           ▼                                     ▼
┌──────────────────────┐      ┌─────────────────────────────────────┐
│    dotfiles-with     │      │           Home Directory            │
│  ~/.local/share/     │      │  • Zsh + Prezto + Starship + fzf    │
│    dotfiles/bin/*    │      │  • Git (delta, zdiff3, GPG) + SSH   │
│  Resolves 1 profile, │      │  • Ghostty + tmux + sesh + Cursor   │
│  strips bootstrap    │      │  • mise runtimes + Brewfile casks   │
│  token before exec   │      │  • Claude / Codex / OpenCode / Pi   │
└──────────────────────┘      └─────────────────────────────────────┘
```

---

## Host Profiles (`hostRole`)

Both Macs share the same repository and `machine = "personal"` config while branching cleanly on `hostRole`:

| Capability | `macbook` (Primary Workstation) | `mini` (Always-On Fleet Host) |
|---|---|---|
| **SSH routing** | Includes `~/.ssh/config.d/local.conf` for private hosts | Includes `~/.ssh/config.d/mini-fleet.conf` + `local.conf` |
| **Terraform** | `hashicorp/tap/terraform` | `tfenv` |
| **Shell extras** | `direnv`, `aws-sso`, Antigravity IDE path, ANSI fzf-tab colors | Autonomous `claude`/`codex` flags, Herdr `HC_TERMINAL_ID` + `lane-bin` guards, `brew()` via `gh auth token` |
| **Tmux & Agents** | Clean tmux + sesh + Catppuccin Mocha + Floax + Thumbs | Fleet tmux + `tmux-agent-indicator`, dashboard, sidebar, picker, pane logger, Codex hooks seed |
| **Ghostty** | FiraCode Nerd Font Mono 15, custom dark palette, `alt+arrow` bindings | Hack Nerd Font 14, adaptive Catppuccin Mocha/Latte |
| **Pi / OpenCode** | Pearl (`DeepSeek-V4-Pro`), managed `AGENTS.md` + `oh-my-opencode.json` | OpenAI Codex (`gpt-5.5`), app-owned OpenCode plugin list + `agent-scripts` instructions |
| **Host secrets (`~/.env.private`)** | `GOPRIVATE`, `CHAMBER_KMS_KEY_ALIAS` (zero global API tokens) | `GOPRIVATE`, `CHAMBER_KMS_KEY_ALIAS` (zero global API tokens; LaunchAgents use `dotfiles-with`) |

---

## Quick Start (Fresh Mac)

Install [Homebrew](https://brew.sh/) first, then bootstrap in `zsh`:

```zsh
# 1. Install core bootstrap CLIs
brew install chezmoi 1password-cli

# 2. Store the host's 1Password service-account token (mode 0600)
mkdir -p ~/.config/chezmoi
(umask 077; read -rs 'token?1Password service-account token: ' && printf '%s' "$token" > ~/.config/chezmoi/op-service-token)

# 3. Initialize and apply (select macbook or mini when prompted)
chezmoi init --apply amir-jakoby

# 4. Verify live host health
cd ~/.local/share/chezmoi && make check
```

---

## What's Managed

| Layer | Tools & Highlights |
|---|---|
| **Shell** | Zsh + [Prezto](https://github.com/sorin-ionescu/prezto) (fast-boot deferred modules), [Starship](https://starship.rs/), [fzf](https://github.com/junegunn/fzf) + pinned [fzf-tab](https://github.com/Aloxaf/fzf-tab), cached atomic completions, guarded `compdef` for `TERM=dumb` shells |
| **Modern CLI** | `zoxide`, `atuin`, `eza`, `bat` (`ccat`), `ripgrep`, `fd`, `delta`, `lazygit`, `yazi`, `jq`, `yq`, `k9s`, `kubectx`, `stern`, `granted`, `atmos` |
| **Runtimes** | [mise](https://mise.jdx.dev/) owns `go`, `node`, `python`, `rust` (with `go.set_gobin = false` and idiomatic version files); per-host `Brewfile` owns Terraform and system packages |
| **Git & SSH** | GPG commit/tag signing, `delta`, `diff.algorithm = histogram`, `merge.conflictStyle = zdiff3`, `rerere`, `pull.rebase`, `push.autoSetupRemote`, `fetch.prune`, `fsckObjects`, `git-lfs`, optional `~/.config/git/dotfiles-local.inc`; SSH `IgnoreUnknown UseKeychain` + `UseKeychain yes` + `id_ed25519` preference + `~/.ssh/config.d/local.conf` |
| **Terminal & Editor** | Ghostty (role-specific config), tmux + `sesh` + pinned plugin installer, Grok Build (Cursor) settings & keybindings auto-symlinked on macOS |
| **AI & Agent Tooling** | Per-process credential wrappers (`claude`, `codex`, `pi`, `linear`, `pd`, `clerk`, `dd-pup`, `ldcli`, `drata`), idempotent `modify_*` configs for Antigravity CLI (`~/.gemini/antigravity-cli/settings.json`), OpenCode (`opencode.json`), and `last30days` (`.env`), plus `herdr-core` shell bootstrap |
| **Shared Helpers (`~/bin`)** | `ccat`, `git-update` (`git up`), `git-delete-merged`, `git-checkout-pr`, `orgid-hash`, hardened `docker-*` cleanup helpers, plus mini-only `agent-status`, `agent-sidebar`, `tmux-agent-metadata` |

---

## Secrets Model (`dotfiles-with`)

Instead of exporting API keys globally into every shell environment:

1. Each host holds one bootstrap token at `~/.config/chezmoi/op-service-token` (`0600`).
2. Secret reference profiles live in `~/.config/dotfiles/secrets/*.env` (`0700` dir) containing only `op://` pointers — never plaintext values.
3. Wrapper symlinks in `~/.local/share/dotfiles/bin/` invoke `dotfiles-with`, which:
   - Bypasses 1Password on `--help`, `--version`, and `completion` probes so shell startup stays instant.
   - Resolves **only** the target tool's profile via `op run --no-masking`.
   - Respects caller-provided env overrides and enforces paired-key invariants (`DD_API_KEY`+`DD_APP_KEY`, `LANGFUSE_PUBLIC_KEY`+`LANGFUSE_SECRET_KEY`, named GitHub token pairs).
   - Derives `LANGFUSE_MCP_AUTH` for agents and unsets the raw Langfuse keys.
   - Strips `OP_SERVICE_ACCOUNT_TOKEN` and `SAWMILLS_OP_SERVICE_ACCOUNT_TOKEN` before `exec`.
   - Supports opt-in `DOTFILES_WITH_CACHE_TTL=<seconds>` (e.g., `3600` in high-frequency LaunchAgents) to cache resolved values in `0600` mode under `~/.cache/dotfiles-with/` with stale-cache fallback during transient 1Password outages.

Invoke alternate accounts or ad-hoc profiles explicitly:

```zsh
dotfiles-with datadog dd-pup ...
dotfiles-with clerk-staging clerk orgs list
dotfiles-with github-amir gh pr list
dotfiles-with gemini python3 script.py
dotfiles-with elevenlabs python3 script.py
```

---

## Daily Workflows

```zsh
chezmoi diff                 # Preview pending changes
chezmoi apply                # Apply local repo state
chezmoi update               # Pull latest origin/main and apply
ssh macmini 'chezmoi update' # Sync Mac mini from MacBook

# Inside ~/.local/share/chezmoi
make lint                    # bash -n, zsh -fn, py_compile, CRLF, secret scan, shellcheck
make test                    # Full isolated bootstrap test suite (default, macbook, mini)
make verify                  # lint + test
make check                   # Live host audit (chezmoi status/doctor, Brewfile, mise)
make outdated                # Check outdated Brewfile formulas
```

---

## Repository Layout

```text
.
├── .chezmoi.toml.tmpl               # Host role + secret-command config template
├── .chezmoiexternal.toml            # External repos/archives (Prezto, pinned fzf-tab)
├── .chezmoiignore                   # Role-based ignores & repo metadata exclusions
├── .chezmoiremove                   # Retired legacy paths removed on apply
├── .chezmoitemplates/               # Per-role templates (macbook/, mini/, opencode.json)
├── .github/workflows/bootstrap.yml  # CI: lint (shellcheck/syntax/secrets) + chezmoi matrix
├── .tests/bootstrap.py              # End-to-end isolated profile bootstrap harness
├── Makefile                         # lint, test, verify, check, outdated targets
├── bin/                             # Managed user helpers deployed to ~/bin (on PATH)
├── dot_Brewfile.tmpl                # Role-aware Homebrew formulas & casks
├── dot_gemini/antigravity-cli/      # Idempotent Antigravity CLI settings merge
├── dot_gitconfig.tmpl               # Modern Git config + GPG + delta + LFS
├── dot_gitignore.global             # Global gitignore
├── dot_local/share/dotfiles/bin/    # dotfiles-op, dotfiles-with, and CLI wrapper symlinks
├── dot_tmux.conf.tmpl               # Role-dispatched tmux config
├── dot_zpreztorc                    # Prezto module configuration
├── dot_zprofile.tmpl                # Login PATH & OrbStack setup
├── dot_zsh/                         # Modular zsh configs & lazy loaders
├── dot_zshrc.tmpl                   # Interactive zsh entrypoint
├── private_dot_codex/               # Mini-only Codex hook seed & tmux bridge
├── private_dot_config/
│   ├── cursor/                      # Cursor settings.json.tmpl & keybindings.json
│   ├── ghostty/                     # Role-dispatched Ghostty config & themes
│   ├── herdr-core/                  # Herdr login shell bootstrap
│   ├── opencode/                    # OpenCode modify script, plugins, themes, commands
│   ├── private_dotfiles/secrets/    # Per-command 1Password op:// reference profiles
│   ├── private_last30days/          # Idempotent credential refresh preserving user prefs
│   ├── private_mise/                # Global Go/Node/Python/Rust runtime versions
│   ├── starship.toml                # Starship prompt theme
│   └── tmux/                        # Mini fleet tmux helpers
├── private_dot_env.private.tmpl     # Host-level private env vars from 1Password
├── private_dot_pi/                  # Role-dispatched Pi agent settings
├── private_dot_ssh/                 # SSH config (UseKeychain, ed25519, macmini/fleet)
├── private_dot_zshenv.tmpl          # Non-interactive env & PATH baseline
└── run_*_*.sh.tmpl                  # Homebrew, brew bundle, mise, tmux plugin & Cursor hooks
```

---

## Verification & CI

Every push and PR runs two GitHub Actions jobs in [.github/workflows/bootstrap.yml](.github/workflows/bootstrap.yml):

1. **`lint`** — runs `make lint` (`bash -n`, `zsh -fn`, `shellcheck -S warning`, `py_compile`, CRLF guard, and literal secret-pattern scan).
2. **`profiles`** — runs `.tests/bootstrap.py` on macOS against both the minimum supported chezmoi version (`.chezmoiversion`) and the latest stable release. It exercises `default`, `macbook`, and `mini` profiles in isolated temporary homes with synthetic credentials, verifying shell startup (`xterm-256color` + `TERM=dumb`), credential scoping, Git transport/LFS/workflow helpers, dual-SSH config parsing (`Apple ssh` + `Homebrew ssh`), Cursor symlinks, tmux config syntax on a headless server, and Brew retry semantics.

---

## Further Reading

- **[HANDBOOK.md](HANDBOOK.md)** — Day-2 operations, templating reference, `modify_*` patterns, two-Mac sync runbook, and troubleshooting.
- **[TLDR.md](TLDR.md)** — Quick cheat sheet for modern CLI tools, git helpers, and `dotfiles-with`.

## License

MIT
