# Dotfiles Handbook

Complete guide to managing this dotfiles setup.

## Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   1Password     │────▶│    chezmoi      │────▶│   ~/.*files     │
│ (Dotfiles vault)│     │  (templates)    │     │  (your home)    │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

**Flow:**
1. chezmoi reads templates from `~/.local/share/chezmoi`
2. Templates pull secrets from 1Password at apply time
3. chezmoi writes final files to your home directory

## Installation

### Fresh Machine

Follow the role selection and credential bootstrap in [the quick start](README.md).

### Existing Machine (Update)

```bash
chezmoi update  # Pull latest and apply
```

## Configuration

### chezmoi.toml

Located at `~/.config/chezmoi/chezmoi.toml`:

```toml
[secret]
  # init sets the absolute path to the source checkout’s dotfiles-op launcher.
  command = "/path/to/dotfiles/dot_local/share/dotfiles/bin/executable_dotfiles-op"
  args = ["read", "--no-newline"]

[data]
  hostRole = "macbook"  # mini enables fleet-specific targets
  machine = "personal"  # or "work"
  email = "amirjak@gmail.com"
  name = "Amir Jakoby"
```

### Machine-Specific Config

Templates can branch on `.machine`:

```
{{ if eq .machine "work" }}
export CORP_PROXY=http://proxy.corp:8080
{{ end }}
```

## Managing Secrets

Application credentials use the per-command reference files and launcher described in [the README](README.md#application-credentials). Keep package and project runtime ownership in [the managed manifests](README.md#project-runtimes).

## Managing Files

### Add a New Dotfile

```bash
chezmoi add ~/.newconfig
```

### Convert to Template

```bash
chezmoi cd
mv dot_newconfig dot_newconfig.tmpl
# Edit to add template syntax
```

### Edit a Managed File

```bash
chezmoi edit ~/.zshrc  # Opens in $EDITOR
chezmoi apply          # Apply changes
```

### Remove a File from Management

```bash
chezmoi forget ~/.oldconfig
```

### Make a File Private (mode 0600)

Rename with `private_` prefix:
```bash
mv dot_config private_dot_config
```

## Templating Reference

| Syntax | Description |
|--------|-------------|
| `{{ .name }}` | Variable from chezmoi.toml |
| `{{ .chezmoi.os }}` | OS (`darwin`, `linux`) |
| `{{ .chezmoi.hostname }}` | Machine hostname |
| `{{ .chezmoi.username }}` | Current username |
| `{{ secret "op://..." }}` | 1Password secret |
| `{{ secret "..." \| quote }}` | Secret with shell quoting |
| `{{ if eq .machine "work" }}...{{ end }}` | Conditional block |

## Common Tasks

### Preview Changes

```bash
chezmoi diff
```

### Dry Run

```bash
chezmoi apply -n
```

### Force Apply (Overwrite Local Changes)

```bash
chezmoi apply --force
```

### View Source Directory

```bash
chezmoi cd
# or
ls ~/.local/share/chezmoi
```

### Check State

```bash
chezmoi status
chezmoi verify
```

## Troubleshooting

### 1Password bootstrap

Check the private bootstrap file from the README and run `op whoami` to verify access. Use `python3 .tests/bootstrap.py` to test source templates without credentials.

### Diff Shows Unexpected Changes

```bash
chezmoi diff ~/.problematic-file
chezmoi merge ~/.problematic-file
```

### Reset to Repo State

```bash
chezmoi apply --force
```

### Debug Mode

```bash
chezmoi apply --verbose --debug
```

## Rollback to GNU Stow

If you need to revert to the pre-chezmoi setup:

```bash
# Remove chezmoi-managed files
chezmoi purge

# Restore Stow setup
cd ~/dotfiles
git checkout pre-chezmoi-backup
stow bin git zsh macos

# Clean up chezmoi
rm -rf ~/.config/chezmoi ~/.local/share/chezmoi
brew uninstall chezmoi
```

## Maintenance

### Update chezmoi

```bash
brew upgrade chezmoi
```

### Sync from Remote

```bash
chezmoi update
# equivalent to: git pull + chezmoi apply
```

### Push Local Changes

```bash
chezmoi cd
git add -A && git commit -m "chore: update dotfiles"
git push
```

## Files Reference

| Source | Target | Description |
|--------|--------|-------------|
| `dot_gitconfig.tmpl` | `~/.gitconfig` | Git config (GPG key, email from 1Password) |
| `private_dot_zshenv.tmpl` | `~/.zshenv` | Shell environment and runtime paths |
| `dot_zshrc.tmpl` | `~/.zshrc` | Zsh interactive shell config |
| `dot_zpreztorc` | `~/.zpreztorc` | Prezto module configuration |
| `private_dot_config/starship.toml` | `~/.config/starship.toml` | Starship prompt theme |
| `private_dot_config/ghostty/config` | `~/.config/ghostty/config` | Ghostty terminal settings |

## Adding More Zsh Components

To add `.zsh/` directory with custom scripts:

```bash
chezmoi add ~/.zsh
```

This creates `dot_zsh/` in the source directory.

## CI/CD Considerations

For automated environments without 1Password:

1. Create a separate non-template config, or
2. Use environment variables as fallback:
   ```
   {{ if env "CI" }}
   export TOKEN=$GITHUB_TOKEN
   {{ else }}
   export TOKEN={{ secret "op://twc5qlrgqquiaworifv5eczvhy/..." }}
   {{ end }}
   ```
