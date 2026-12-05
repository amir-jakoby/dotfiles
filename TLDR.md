# CLI & Dotfiles Cheat Sheet

Quick reference for the shell tools, Git helpers, and credential wrappers configured in this repo.

## Navigation & History

| Tool | Commands | Notes |
|---|---|---|
| **zoxide** | `z foo`, `z foo bar`, `zi`, `z -` | Smart `cd` replacement with `fzf` interactive jump |
| **atuin** | `Ctrl+R`, `atuin search <q>`, `atuin stats`, `atuin sync` | SQLite shell history search (`--disable-up-arrow` preserves native Up) |
| **fzf / fzf-tab** | `Ctrl+T` (files w/ `bat` preview), `Alt+C` (dirs w/ `eza` preview), `<Tab>` (completion menu) | Backed by `fd` + `carapace` completions |
| **sheldon** | `sheldon lock` | Fast TOML Zsh plugin loader (`~/.config/sheldon/plugins.toml`) |
| **yazi** | `y` | Terminal file manager (`~/.config/yazi/yazi.toml`); auto-`cd`s on exit |

## Files & Viewing

| Tool | Commands | Notes |
|---|---|---|
| **eza** | `l`, `ls`, `ll` (git + icons), `la`, `lt`, `lta` | Modern `ls` replacement |
| **bat** | `cat <file>`, `ccat <file>` | `cat` uses `bat --paging=never`; `ccat` uses plain unstyled `bat` |
| **ripgrep / fd / ast-grep** | `rg <pattern>`, `fd <name>`, `sg -p '<ast>'` | Fast gitignore-aware text, file, and Tree-sitter AST search |
| **glow** | `glow README.md` | Terminal Markdown renderer |
| **btop / mactop / duf / dust / mole** | `top` (`btop`), `mactop`, `duf`, `dust`, `mo` | Resource/Apple-Silicon monitors, disk viewers, macOS & AI dev-cache cleaner |
| **just / hyperfine** | `just`, `hyperfine '<cmd>'` | Task runner and statistical CLI benchmarker |

## Git & Diffs

| Command | Behavior |
|---|---|
| `git diff` / `git dft` / `git dlog` | Syntax-highlighted diffs via **delta**; AST structural diffs via **difftastic** (`git dft`) |
| `wt switch` / `wt list` / `wt merge` | **worktrunk** Git worktrees for parallel AI agents (auto-`cd` shell wrapper) |
| `lg` | Opens **lazygit** TUI (`Space` stage, `c` commit, `p`/`P` push/pull, `Ctrl+P` safe force-push, `?` help) |
| `git pf` | Safe force-push (`git push --force-with-lease --force-if-includes`) |
| `git up` | `git pull --rebase` with a formatted stat + commit summary (`~/bin/git-update`) |
| `git checkout-pr <num> [branch]` | Fetches PR ref and creates or fast-forwards `pr/<num>` (`~/bin/git-checkout-pr`) |
| `git delete-merged [base]` | Deletes local branches merged into default branch, skipping checked-out worktrees |
| `git amend` | `git commit --amend` (GPG-signed, verbose diff) |

## Runtimes & Containers

| Tool | Commands | Notes |
|---|---|---|
| **mise** | `mise current`, `mise install`, `mise use node@26`, `mise prune` | Manages `go`, `node`, `python`, `rust`; respects `.nvmrc`, `go.mod`, `.python-version`, `rust-toolchain.toml` |
| **Docker helpers** | `docker-kill-all`, `docker-remove-stopped-images`, `docker-remove-dangling-images`, `docker-remove-all-images` | Safe no-ops when nothing matches |
| **Kubernetes** | `k` (`kubectl`), `kb` (`kubie`), `k9s`, `stern` | Shell-local kube context isolation via `kubie` |
| **AWS** | `assume` (`granted`), `aws-sso-profile <profile>`, `aws-sso-clear` | Role assumption & SSO switching |

## Secrets (`dotfiles-with`)

Most tools (`claude`, `codex`, `clerk`, `linear`, `pd`, `dd-pup`, `ldcli`, `drata`, `goreleaser`, `brew`) inject their 1Password credentials automatically via `~/.local/share/dotfiles/bin/`.

```zsh
dotfiles-with <profile> <command> [args...]   # Run any command with a specific secret profile
dotfiles-with clerk-staging clerk orgs list   # Alternate Clerk environment
dotfiles-with github-amir gh pr list          # Named GitHub token profile
dotfiles-with gemini <cmd>                    # Inject GEMINI_API_KEY
```

## Shell Utilities

| Command | Behavior |
|---|---|
| `goroot` | `cd` to current Git repo root |
| `http-serve [port]` | Static HTTP server (`http-server` or `python3 -m http.server`, default `8080`) |
| `always <cmd>` | Respawns `<cmd>` on non-zero exit |
| `orgid-hash <org_id>` | FNV-1a uint32 tenant hash |
| `clerk-refresh-orgs` | Refreshes cached Clerk org ID env vars |
| `zsh-refresh-completions` | Atomically rebuilds cached CLI completions |
| `zprof-startup` / `zstartup-benchmark` | Profiles interactive Zsh startup |
