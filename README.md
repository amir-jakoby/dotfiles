# dotfiles

Personal macOS environment managed with [chezmoi](https://chezmoi.io) and [1Password](https://1password.com).

## Quick Start (New Machine)

Install [Homebrew](https://brew.sh/) and follow its shell setup instructions before running these commands.

```bash
# With Homebrew installed and available on PATH
brew install chezmoi 1password-cli

# Store the service-account bootstrap on this Mac. Run in zsh.
mkdir -p ~/.config/chezmoi
(umask 077; read -rs 'token?1Password service-account token: ' && printf '%s' "$token" > ~/.config/chezmoi/op-service-token)

# Choose macbook for a regular workstation, mini for the fleet host.
chezmoi init --apply amir-jakoby
```

`hostRole` defaults to `macbook`. The mini profile enables its fleet-specific tmux and Codex files. Chezmoi seeds the mini’s Codex hook registry on first install. Later applies preserve the active registry maintained by Herdr and other hook installers. Each role has its own Ghostty and Pi settings. The two roles can share the same `machine = "personal"` value.

## What's Included

| Component | Description |
|-----------|-------------|
| **Shell** | Zsh + Prezto + Starship prompt |
| **Terminal** | Ghostty config |
| **Git** | Config with GPG signing |
| **Packages** | Brewfile with core tools |
| **Secrets** | 1Password integration |

## Daily Usage

| Command | Description |
|---------|-------------|
| `chezmoi apply` | Apply latest dotfiles |
| `chezmoi update` | Pull & apply from repo |
| `chezmoi edit ~/.zshrc` | Edit managed file |
| `chezmoi add ~/.newfile` | Track a new file |
| `chezmoi diff` | Preview pending changes |
| `chezmoi cd` | Open source directory |

## Structure

```
.
├── .chezmoi.toml.tmpl              # Config template (prompts on init)
├── .chezmoiexternal.toml           # External repos (Prezto)
├── .chezmoiignore                  # Files to skip
├── dot_Brewfile.tmpl                    # Homebrew packages
├── dot_gitconfig.tmpl              # Git config (secrets from 1Password)
├── private_dot_zshenv.tmpl                 # Shell environment and runtime paths
├── dot_zshrc.tmpl                       # Zsh config
├── dot_zpreztorc                   # Prezto modules
├── dot_zsh/                        # Custom zsh scripts
├── private_dot_config/
│   ├── starship.toml               # Starship prompt
│   └── ghostty/config              # Ghostty terminal
├── run_once_before_*.sh.tmpl       # One-time setup scripts
└── run_onchange_*.sh.tmpl          # Scripts triggered by file changes
```

## Application credentials

The bootstrap credential lives on each host in `~/.config/chezmoi/op-service-token` with mode `0600`. Chezmoi and the managed `op` command read it when needed. Application profiles in `~/.config/dotfiles/secrets/` contain 1Password references. The launcher resolves one profile for one process and removes the service-account token from the application environment.

Caller-provided credentials take precedence. Supply both Datadog keys together. The same rule applies to the two raw Langfuse keys and to the token aliases in named GitHub profiles. An explicit Langfuse authorization header can be combined with a separately resolved Linear key.

Most tools keep their usual command names. For scripts or alternate accounts, use `dotfiles-with datadog COMMAND`, `dotfiles-with clerk-staging COMMAND`, or `dotfiles-with github-amir gh ...`. To add a consumer, add an env file containing references and run the command with its profile. Rotate the value in 1Password.

Last30days owns its browser consent, setup choices, and custom settings in `~/.config/last30days/.env`. Chezmoi refreshes five credential fields from 1Password and sets mode `0600`. On a fresh Mac, run last30days setup to choose browser access.

## Mini host configuration

The mini reads its private SSH fleet policy from `~/.ssh/config.d/mini-fleet.conf` before the common SSH settings. Restore that file and its fleet scripts when rebuilding the mini. Test the effective route with `ssh -G HOST`.

On the mini, OpenCode owns the installed plugin list in `opencode.json`. Chezmoi seeds it on first install and refreshes the other declared settings on later applies. The mini uses agent-scripts for OpenCode instructions and skills. Its plugin installer owns the optional oh-my-opencode settings file. The config includes local auth plugins once their files exist under the current home. Install the Anthropic pool with `opencode-anthropic-pool-install`. On the mini, the Codex pool installer also registers its own module. Both installers can register their plugins after first apply.

## Grok Build (Cursor) and Prezto

Homebrew installs `grok-build-app`. The editor still provides the `cursor` command and uses the Cursor settings directory. On macOS, apply provisions Cursor’s settings and keybinding links before the editor’s first launch. An existing regular file or custom link in `~/Library/Application Support/Cursor/User` takes precedence. To adopt the managed configuration later, reconcile the contents with `~/.config/cursor`, move the old file to a backup, and apply again.

The MacBook’s completion colors are set in the managed `.zshrc` after Prezto and fzf load. The mini uses the shared fzf format. Verify both profiles in fresh interactive terminals when updating the recursive Prezto checkout.

## Terminal plugins

Both Brewfiles install tmux and sesh. On first apply and after a tmux profile changes, chezmoi clones missing plugins listed in the host’s tmux config. Changes to pinned theme tags update clean checkouts. TPM manages the unpinned plugins. The mini also provisions its separate Catppuccin theme, pane logger, agent dashboard, and sidebar. Public GitHub repositories fetch over HTTPS and push via SSH. The mini reads optional Git overrides from `~/.config/git/dotfiles-local.inc` after its managed defaults.

## Project runtimes

Mise provides the default Node, Python, Go and Rust runtimes. Existing project pins in `.nvmrc`, `.node-version`, `.python-version`, `go.mod`, `rust-toolchain.toml` and mise configs take precedence as supported by the backend. Run `mise install` in a checkout to install its tools and `mise current` to inspect the selection. The Rust backend uses rustup to install the chosen compiler and components. Use `mise exec -- COMMAND` in CI. Keep Terraform and application package ownership in the per-host Brewfile.

## Shared helpers

`git delete-merged [integration-branch]` uses the remote default or the repository’s unambiguous main/master branch. It skips checked-out branches. `git checkout-pr NUMBER [branch]` fast-forwards an existing review branch. Choose a new branch name after a PR rewrite to preserve earlier review work. `ccat` uses the bundled bat executable. Change the macOS login password in System Settings.

## Verify a change

With tmux and Git LFS installed, run `python3 .tests/bootstrap.py` in the source tree. It clones a fixture repository through `chezmoi init --apply` in temporary homes with synthetic credentials. CI runs it on the version in `.chezmoiversion` and the latest stable release. On each Mac, check the full Brewfile with `brew bundle check --no-upgrade --file="$HOME/.Brewfile"`. A changed Brewfile installs missing packages and propagates failures for retry. To report available updates to the directly managed formulas alongside the presence check, run:

```sh
brew bundle list --brews --file="$HOME/.Brewfile" | xargs brew outdated --formula --verbose
```

Use `brew upgrade --formula` for all installed formulas and their dependencies.

## Prerequisites

- macOS
- [1Password CLI](https://developer.1password.com/docs/cli) (`op`)
- Sawmills 1Password service account token (for `OP_SERVICE_ACCOUNT_TOKEN`)
- Access to `Dotfiles` vault (ID: `twc5qlrgqquiaworifv5eczvhy`)

## Documentation

See [HANDBOOK.md](HANDBOOK.md) for detailed setup, configuration, and troubleshooting.

## License

MIT
