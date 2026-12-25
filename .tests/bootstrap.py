#!/usr/bin/env python3
"""Exercise both chezmoi host profiles without a vault, package installs or live targets."""
import json
import os
import pty
import re
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

SOURCE = Path(__file__).resolve().parents[1]
CHEZMOI = shutil.which("chezmoi")


def check_profile(root, role):
    home = root / "home"
    home.mkdir()
    source = root / "src"
    origin = root / "origin"
    shutil.copytree(SOURCE, origin, ignore=shutil.ignore_patterns(".git", ".worktrees"))
    (origin / "dot_fixture.tmpl.bak-123").touch()
    (origin / "private_dot_config" / "private_fixture.tmpl.bak.123").touch()
    fake = root / "bin"
    fake.mkdir()
    for name, body in {
        "op": 'test "$1" = read && test "$2" = --no-newline && test -n "$3" && echo fixture-value',
        "brew": 'if [ "$1" = --version ]; then exit 0; fi; echo call >> "$PROBE_LOG"; test -f "$PROBE_READY"',
        "mise": "exit 0",
    }.items():
        program = fake / name
        program.write_text("#!/bin/sh\n" + body + "\n")
        program.chmod(0o755)
    lfs = shutil.which("git-lfs")
    assert lfs, "Install git-lfs to test the clean and smudge filters"
    (fake / "git-lfs").symlink_to(lfs)
    # Map the installer's standard Homebrew paths into the fixture.
    installer = origin / "run_once_before_10-install-homebrew.sh.tmpl"
    installer.write_text(installer.read_text().replace("/opt/homebrew/bin:/usr/local/bin",
                                                       str(root / "brew-prefix")))
    config = root / "config.toml"
    env = {"HOME": str(home), "USER": "fixture", "PATH": str(fake) + ":/usr/bin:/bin",
           "PROBE_LOG": str(root / "calls"),
           "PROBE_READY": str(root / "ready"), "XDG_CACHE_HOME": str(root / "cache"),
           "XDG_CONFIG_HOME": str(root / "xdg"), "XDG_DATA_HOME": str(root / "data")}
    def cm(*args, check=True):
        proc = subprocess.run([CHEZMOI, "-c", config, "-S", source, "-D", home,
                               "--persistent-state", root / "state", *args],
                              cwd=home, env=env, text=True, capture_output=True)
        if check and proc.returncode:
            raise RuntimeError(proc.stderr)
        return proc
    # The only substituted component is the vault CLI. Clone through real init --apply.
    launcher = origin / "dot_local/share/dotfiles/bin/executable_dotfiles-op"
    shutil.copyfile(fake / "op", launcher)
    for argv in (["init", "-q"], ["add", "."],
                 ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                  "commit", "-qm", "fixture"]):
        subprocess.run(["git", *argv], cwd=origin, env=env, capture_output=True, check=True)
    choices = ["--promptChoice", "Dotfiles host role=" + role] if role else []
    cm("init", "--apply", "--exclude", "externals,scripts", "--promptDefaults", *choices, origin.as_uri())
    assert (home / ".zshrc").is_file()
    expected_role = role or "macbook"
    assert f'hostRole = "{expected_role}"' in config.read_text()
    if not role:
        # Existing installations can predate hostRole.
        config.write_text("\n".join(line for line in config.read_text().splitlines()
                                    if not line.strip().startswith("hostRole =")))
    is_mini = role == "mini"
    private = cm("cat", home / ".env.private").stdout
    assert private.count("fixture-value") == 2
    # API tokens stay scoped to dotfiles-with rather than exported into every shell.
    for key in ("LINEAR_API_KEY", "PAGERDUTY_TOKEN"):
        assert key not in private, key
    names = set(cm("managed", "--exclude", "externals,scripts", "--path-style", "relative").stdout.splitlines())
    for fleet in [".codex/hooks.json", ".codex/hooks/tmux-bridge.sh", ".tmux-agent-art.sh", ".tmux-agent-control-mode.sh",
                  ".config/tmux/tmux.conf", "bin/tmux-agent-metadata", ".tmux-pane-log.sh",
                  "bin/agent-status", "bin/agent-sidebar"]:
        assert (fleet in names) == is_mini, fleet
    assert (".pi/agent/models.json" in names) != is_mini
    assert not any(".bak" in name for name in names)
    for meta in ("Makefile", ".gitignore", ".gitattributes", ".editorconfig", "README.md", "HANDBOOK.md", "TLDR.md"):
        assert meta not in names, meta
    selected = [home / p for p in (".zshenv", ".zshrc", ".zprofile", ".Brewfile",
                ".tmux.conf", ".config/ghostty/config", ".pi/agent/settings.json",
                ".config/mise/config.toml", ".config/cursor/settings.json")]
    for target in selected:
        target.parent.mkdir(parents=True, exist_ok=True)
    cm("apply", "--exclude", "externals,scripts", *selected)
    assert (home / ".zshenv").stat().st_mode & 0o777 == 0o600
    assert "fixture-value" not in (home / ".zshenv").read_text()
    assert 'source "$HOME/.env.private"' in (home / ".zshenv").read_text()
    assert "**/.claude/settings.local.json" in (home / ".gitignore.global").read_text()
    assert "REDACTED_INTERNAL_URL" not in (home / ".zsh/aliases.zsh").read_text()
    assert "hub alias" not in (home / ".zsh/aliases.zsh").read_text()
    # Cursor settings JSONC must preserve indentation on template branches.
    cursor_text = (home / ".config/cursor/settings.json").read_text()
    assert '\n        "editor.defaultFormatter":' in cursor_text
    assert '\n    "update.releaseTrack":' in cursor_text
    # Antigravity CLI settings modify script must preserve existing keys and be idempotent.
    ag_settings = home / ".gemini/antigravity-cli/settings.json"
    ag_settings.parent.mkdir(parents=True, exist_ok=True)
    ag_settings.write_text('{"colorScheme": "tokyo night", "trustedWorkspaces": ["/tmp"]}\n')
    cm("apply", ag_settings)
    ag_parsed = json.loads(ag_settings.read_text())
    assert ag_parsed["colorScheme"] == "tokyo night" and ag_parsed["trustedWorkspaces"] == ["/tmp"]
    assert ag_parsed["enableTerminalSandbox"] is False
    assert ag_settings.stat().st_mode & 0o777 == 0o600
    before = ag_settings.read_text()
    cm("apply", ag_settings)
    assert ag_settings.read_text() == before
    for name, target in [("private_config", ".config/ghostty/config"), ("settings.json", ".pi/agent/settings.json"),
                         ("dot_tmux.conf", ".tmux.conf")]:
        expected = source / ".chezmoitemplates" / (role or "macbook") / name
        assert expected.read_bytes() == (home / target).read_bytes(), target
    for shellfile in (".zshenv", ".zshrc", ".zprofile", ".gitconfig"):
        assert b"\r" not in (home / shellfile).read_bytes(), shellfile
    for shellfile in (".zshenv", ".zshrc", ".zprofile"):
        subprocess.run(["/bin/zsh", "-fn", str(home / shellfile)], env=env, check=True)
    # SOTA git defaults must be active on both host profiles.
    for key, expected_val in [("pull.rebase", "true"), ("merge.conflictstyle", "zdiff3"),
                              ("diff.algorithm", "histogram"), ("rerere.enabled", "true"),
                              ("fetch.prune", "true"), ("push.autosetupremote", "true"),
                              ("core.untrackedcache", "true"),
                              ("alias.pf", "push --force-with-lease --force-if-includes"),
                              ("alias.dft", "-c diff.external=difft diff")]:
        actual = subprocess.check_output(["git", "config", "--get", key], env=env, cwd=home, text=True).strip()
        assert actual == expected_val, f"{key}={actual!r}"
    if is_mini:
        helper = home / "bin/tmux-agent-metadata"
        helper.parent.mkdir(parents=True, exist_ok=True)
        cm("apply", helper)
        assert os.access(helper, os.X_OK)
        registry = home / ".codex/hooks.json"
        registry.parent.mkdir(parents=True, exist_ok=True)
        cm("apply", registry)
        assert registry.exists()
        registry.write_text('{"hooks":{"SessionStart":[]}}')
        cm("apply", registry)
        assert registry.read_text() == '{"hooks":{"SessionStart":[]}}'
    # Previously opened shells may still have exported the bootstrap token.
    # A pre-authenticated application must never inherit it through the launcher.
    launcher_dir = home / ".local/share/dotfiles/bin"
    launcher_dir.parent.mkdir(parents=True, exist_ok=True)
    refs = home / ".config/dotfiles/secrets"
    refs.parent.mkdir(parents=True, exist_ok=True)
    cm("apply", "--exclude", "externals,scripts", launcher_dir, refs)
    attached = dict(env, XDG_CONFIG_HOME=str(home / ".config"), DD_API_KEY="fixture",
                    DD_APP_KEY="fixture", OP_SERVICE_ACCOUNT_TOKEN="fixture", SAWMILLS_OP_SERVICE_ACCOUNT_TOKEN="fixture")
    subprocess.run([launcher_dir / "dotfiles-with", "datadog", "/bin/sh", "-c",
                    'test -n "$DD_API_KEY" && test -z "${OP_SERVICE_ACCOUNT_TOKEN:-}" && '
                    'test -z "${SAWMILLS_OP_SERVICE_ACCOUNT_TOKEN:-}"'], env=attached, check=True)
    check_research_preferences(cm, home, is_mini)
    check_cursor_links(cm, home)
    check_mini_ownership(cm, home, names, is_mini, env)
    helpers = home / "bin"
    expected_helpers = {"ccat", "docker-kill-all", "docker-remove-all-images",
                        "docker-remove-dangling-images", "docker-remove-stopped-images",
                        "git-checkout-pr", "git-delete-merged", "git-update", "glkvm", "orgid-hash"}
    if is_mini:
        expected_helpers |= {"agent-sidebar", "agent-status", "tmux-agent-metadata"}
    assert {p.name for p in helpers.iterdir()} == expected_helpers
    retired = helpers / "rotate-password"
    retired.touch()
    legacy_dir = home / "executable_bin"
    legacy_dir.mkdir(exist_ok=True)
    legacy_helper = legacy_dir / "git-update"
    legacy_helper.touch()
    cm("apply", "--exclude", "scripts,externals")
    assert not retired.exists()
    assert not legacy_helper.exists()
    bat = fake / "bat"
    bat.write_text('#!/bin/sh\ntest "$1" = --style=plain && test "$2" = --paging=never && test "$3" = -- && cat "$4"\n')
    bat.chmod(0o755)
    sample = home / "file with spaces"
    sample.write_text("fixture")
    assert subprocess.check_output([helpers / "ccat", sample], env=env) == b"fixture"
    # Docker helpers must be silent no-ops when no containers/images match.
    docker = fake / "docker"
    docker.write_text('#!/bin/sh\nexit 0\n')
    docker.chmod(0o755)
    for dhelper in ("docker-kill-all", "docker-remove-all-images",
                    "docker-remove-dangling-images", "docker-remove-stopped-images"):
        subprocess.run([helpers / dhelper], env=env, check=True)
    # glkvm safety rails & dry-run endpoints.
    glkvm_help = subprocess.run([helpers / "glkvm", "--help"], env=env, capture_output=True, text=True, check=True)
    assert "reboot-soft" in glkvm_help.stdout and "reboot-hard" in glkvm_help.stdout
    refuse = subprocess.run([helpers / "glkvm", "reboot-soft"], env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True)
    assert refuse.returncode != 0 and "--yes" in refuse.stderr
    soft_dry = subprocess.run([helpers / "glkvm", "--url", "https://glkvm.local", "reboot-soft", "--dry-run"],
                              env=env, capture_output=True, text=True, check=True)
    assert "/api/hid/events/send_shortcut?keys=ControlLeft,MetaLeft,Power" in soft_dry.stderr
    hard_dry = subprocess.run([helpers / "glkvm", "--url", "https://glkvm.local", "reboot-hard", "--dry-run"],
                              env=env, capture_output=True, text=True, check=True)
    assert "/api/fingerbot/click?press_time=8000&angle_enum=2" in hard_dry.stderr
    assert "/api/fingerbot/click?press_time=500&angle_enum=2" in hard_dry.stderr
    unlock_refuse = subprocess.run([helpers / "glkvm", "unlock"], env=env, stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True)
    assert unlock_refuse.returncode != 0 and "--yes" in unlock_refuse.stderr
    unlock_dry = subprocess.run([helpers / "glkvm", "--url", "https://glkvm.local", "unlock", "--dry-run"],
                                env=env, capture_output=True, text=True, check=True)
    assert "/api/hid/print?limit=0&keymap=en-us" in unlock_dry.stderr
    for name in expected_helpers:
        assert (helpers / name).stat().st_mode & 0o777 == 0o755, name
    assert ("zstyle ':completion:*:descriptions' format" in (home / ".zshrc").read_text()) != is_mini
    assert (home / "Code/.metadata_never_index").is_file()
    for cfg in (".config/atuin/config.toml", ".config/lazygit/config.yml",
                ".config/yazi/yazi.toml", ".config/bat/config",
                ".config/sesh/sesh.toml", ".config/btop/btop.conf",
                ".config/sheldon/plugins.toml"):
        assert (home / cfg).is_file(), cfg
    assert (".config/duti/extensions.txt" in names) != is_mini
    assert (home / ".agents/skills/last30days").is_symlink()
    bundle = (home / ".Brewfile").read_text()
    assert ('cask "ghostty"' in bundle) == is_mini
    assert ('brew "tfenv"' in bundle) == is_mini
    assert ('brew "duti"' in bundle) != is_mini
    assert 'brew "rust"' not in bundle and 'cask "arc"' not in bundle
    assert 'brew "git-lfs"' in bundle and 'cask "grok-build-app"' in bundle
    assert 'brew "stow"' not in bundle
    assert 'cask "cursor"' not in bundle
    for pkg in ("tmux", "sesh", "kubie", "shellcheck", "shfmt", "actionlint", "gitleaks",
                "yt-dlp", "worktrunk", "difftastic", "ast-grep", "btop", "mactop", "mole",
                "hyperfine", "duf", "dust", "just", "glow", "sheldon", "carapace"):
        assert f'brew "{pkg}"' in bundle, pkg
    check_homebrew_installer(cm, root, fake)
    check_macos_and_plugin_scripts(cm, home, root, fake, env, is_mini)
    check_credentials(launcher_dir, attached)
    check_shell_ui(home, env, is_mini)
    check_completion_refresh(home, root, fake, env)
    check_git_transport(home, env, is_mini)
    check_git_workflow(root, dict(env, PATH=str(helpers) + ":" + env["PATH"]))
    check_tmux_plugins(cm, home, root, env, is_mini)
    script_target = home / "10-brew-bundle.sh"
    first = cm("apply", script_target, check=False)
    assert first.returncode != 0 and (root / "calls").read_text() == "call\n", first.stderr
    (root / "ready").touch()
    cm("apply", script_target)
    cm("apply", script_target)
    assert (root / "calls").read_text() == "call\ncall\n"
    print((role or "default") + ": bootstrap, role ownership, credentials, completions, Git, tmux and Brew retries passed")


def check_shell_ui(home, env, is_mini):
    # fzf-tab supplies the shared styles even on an otherwise empty machine.
    plugin = home / ".zsh/plugins/fzf-tab/fzf-tab.plugin.zsh"
    plugin.parent.mkdir(parents=True, exist_ok=True)
    plugin.touch()
    shell_env = dict(env, ZDOTDIR=str(home), TERM="xterm-256color", TERM_PROGRAM="ghostty")
    def shell(command, **kw):
        return subprocess.run(["/bin/zsh", "-ic", command], cwd=home, env=shell_env,
                              stderr=subprocess.PIPE, timeout=15, check=True, **kw)
    piped = shell("print -r -- ready", stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
    assert piped.stdout == b"ready\n", piped.stdout
    assert b"can't change option: zle" not in piped.stderr
    dumb_env = dict(env, ZDOTDIR=str(home), TERM="dumb")
    dumb = subprocess.run(["/bin/zsh", "-ic", "exit"], cwd=home, env=dumb_env,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=15, check=True)
    assert b"compdef" not in dumb.stderr, dumb.stderr
    subprocess.run(["/bin/zsh", "-ic", "exit"], cwd=home, env=shell_env,
                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                   timeout=15, check=True)
    master, slave = pty.openpty()
    try:
        result = home / "effective-format"
        shell('zstyle -s ":completion:*:descriptions" format label && print -rn -- "$label" > effective-format',
              stdin=slave, stdout=slave)
        expected = b"-- %d --" if is_mini else b" \x1b[33m-- %d --\x1b[0m"
        assert result.read_bytes() == expected, result.read_bytes()
    finally:
        os.close(master)
        os.close(slave)


def check_research_preferences(cm, home, is_mini):
    dest = home / ".config/last30days/.env"
    fresh = dest.read_text()
    assert dest.stat().st_mode & 0o777 == 0o600
    assert "BROWSER_CONSENT=" not in fresh and "SETUP_COMPLETE=" not in fresh
    expected_mem = "Code/agent-scripts/research" if is_mini else "Documents/Last30Days"
    assert f"LAST30DAYS_MEMORY_DIR={home}/{expected_mem}" in fresh
    for consent in ("true", "false"):
        preferences = (f"# custom preferences\nBROWSER_CONSENT={consent}\n"
                       f"REDDIT_BROWSER_CONSENT={consent}\nMY_SETTING=custom")
        dest.write_text("OPENAI_API_KEY=stale\n" + preferences)
        dest.chmod(0o644)
        cm("--force", "apply", dest)
        updated = dest.read_text()
        assert preferences in updated and "stale" not in updated
        assert updated.count("fixture-value") == 6
        assert updated.count("OPENAI_API_KEY=") == 1
        assert updated.count("GEMINI_API_KEY=") == 1
        assert dest.stat().st_mode & 0o777 == 0o600
        cm("apply", dest)
        assert dest.read_text() == updated


def check_macos_and_plugin_scripts(cm, home, root, fake, env, is_mini):
    for script in ("25-sheldon.sh", "50-macos-defaults.sh", "60-last30days.sh"):
        rendered = cm("cat", home / script).stdout
        subprocess.run(["/bin/bash", "-n"], input=rendered, text=True, check=True)
    # Exercise macOS defaults script with mocked defaults/killall/duti.
    defaults_log = root / "defaults.log"
    for name, body in {
        "defaults": f'echo "$*" >> {str(defaults_log)!r}',
        "killall": "exit 0",
        "duti": f'echo "duti $*" >> {str(defaults_log)!r}',
        "mdfind": "echo /Applications/Visual Studio Code.app",
    }.items():
        prog = fake / name
        prog.write_text("#!/bin/sh\n" + body + "\n")
        prog.chmod(0o755)
    rendered_macos = cm("cat", home / "50-macos-defaults.sh").stdout
    subprocess.run(["/bin/bash", "-c", rendered_macos],
                   env=dict(env, PATH=str(fake) + ":/usr/bin:/bin"), check=True)
    logged = defaults_log.read_text()
    assert "NSGlobalDomain AppleShowAllExtensions -bool true" in logged
    assert ("com.apple.dock autohide -bool true" in logged) != is_mini
    assert ("duti -s " in logged) != is_mini


def check_cursor_links(cm, home):
    hook = home / "40-link-cursor-settings.sh"
    cursor = home / "Library/Application Support/Cursor/User"
    managed = home / ".config/cursor"
    # First apply before the app is installed.
    cm("apply", hook)
    settings = cursor / "settings.json"
    bindings = cursor / "keybindings.json"
    assert settings.samefile(managed / settings.name)
    assert bindings.samefile(managed / bindings.name)
    # An existing installation has its own regular file and external symlink.
    settings.unlink()
    bindings.unlink()
    settings.write_text('{"editor":"local"}')
    external = home / "existing-bindings.json"
    external.write_text("[]")
    bindings.symlink_to(external)
    cm("state", "delete-bucket", "--bucket=entryState")
    cm("apply", hook)
    assert not settings.is_symlink() and settings.read_text() == '{"editor":"local"}'
    assert bindings.samefile(external)
    # A missing link is repaired when the script runs again.
    bindings.unlink()
    cm("state", "delete-bucket", "--bucket=entryState")
    cm("apply", hook)
    assert bindings.samefile(managed / bindings.name)


def check_homebrew_installer(cm, root, fake):
    hook = root / "home/10-install-homebrew.sh"
    prefix = root / "brew-prefix"
    prefix.mkdir()
    brew = fake / "brew"
    brew.rename(prefix / "brew")
    curl = fake / "curl"
    curl.write_text('#!/bin/sh\necho attempt >> "$HOME/fetches"\nexit 22\n')
    curl.chmod(0o755)
    # An installation outside the initial PATH skips the fetch.
    rendered = cm("cat", hook).stdout
    subprocess.run(["/bin/bash", "-c", rendered], env={"PATH": str(fake) + ":/usr/bin:/bin",
                   "HOME": str(root / "home")}, check=True)
    assert not (root / "home/fetches").exists()
    (prefix / "brew").rename(root / "parked-brew")
    assert cm("apply", hook, check=False).returncode != 0
    curl.write_text('#!/bin/sh\nexit 0\n')
    assert cm("apply", hook, check=False).returncode != 0
    curl.write_text('#!/bin/sh\necho "exit 0"\n')
    assert cm("apply", hook, check=False).returncode != 0
    curl.write_text('#!/bin/sh\necho \'mv "$HOME/../parked-brew" "$HOME/../brew-prefix/brew"\'\n')
    cm("apply", hook)
    assert (prefix / "brew").is_file()
    (prefix / "brew").rename(brew)
    assert (root / "home/fetches").read_text() == "attempt\n"


def check_credentials(launcher_dir, attached):
    op = launcher_dir / "dotfiles-op"
    op_log = Path(attached["XDG_CACHE_HOME"]) / "op-calls.log"
    op_log.parent.mkdir(parents=True, exist_ok=True)
    op.write_text(f"""#!/bin/bash
set -eu
echo call >> {str(op_log)!r}
if [[ -n ${{FAKE_OP_FAIL:-}} ]]; then exit 1; fi
[[ $1 == run && $2 == --no-masking && $3 == -- ]]
shift 3
for key in DD_API_KEY DD_APP_KEY ELEVENLABS_API_KEY GLKVM_PASSWORD LANGFUSE_PUBLIC_KEY LANGFUSE_SECRET_KEY LINEAR_API_KEY MAC_MINI_PASSWORD PAGERDUTY_TOKEN; do
  if [[ ${{!key:-}} == op://* ]]; then export "$key=resolved"; fi
done
exec "$@"
""")
    env = {k: v for k, v in attached.items() if k not in ("DD_API_KEY", "DD_APP_KEY")}
    def launch(profile, keys, assertion):
        return subprocess.run([launcher_dir / "dotfiles-with", profile, "/bin/sh", "-c", assertion],
                              env=dict(env, **keys), capture_output=True, text=True)
    for key in ("DD_API_KEY", "DD_APP_KEY"):
        r = launch("datadog", {key: "caller"}, "exit 99")
        assert r.returncode == 2 and "Supply both" in r.stderr
    assert launch("datadog", {}, 'test "$DD_API_KEY/$DD_APP_KEY" = resolved/resolved').returncode == 0
    assert launch("glkvm", {}, 'test "$GLKVM_PASSWORD" = resolved && test -z "${MAC_MINI_PASSWORD:-}"').returncode == 0
    assert launch("mac-mini-unlock", {}, 'test "$GLKVM_PASSWORD/$MAC_MINI_PASSWORD" = resolved/resolved').returncode == 0
    assert launch("elevenlabs", {}, 'test "$ELEVENLABS_API_KEY" = resolved').returncode == 0
    sag_dir = Path(attached["XDG_CACHE_HOME"]) / "fake-sag"
    sag_dir.mkdir(parents=True, exist_ok=True)
    fake_sag = sag_dir / "sag"
    fake_sag.write_text('#!/bin/sh\ntest "$ELEVENLABS_API_KEY" = resolved && test -z "${OP_SERVICE_ACCOUNT_TOKEN:-}"\n')
    fake_sag.chmod(0o755)
    assert subprocess.run([launcher_dir / "sag", "voices"],
                          env=dict(env, PATH=f"{sag_dir}:{env['PATH']}"), capture_output=True, text=True).returncode == 0
    clean = 'test -z "${OP_SERVICE_ACCOUNT_TOKEN:-}${SAWMILLS_OP_SERVICE_ACCOUNT_TOKEN:-}${LANGFUSE_PUBLIC_KEY:-}${LANGFUSE_SECRET_KEY:-}"'
    assert launch("agents", {"LANGFUSE_MCP_AUTH": "caller"},
                  clean + ' && test "$LANGFUSE_MCP_AUTH/$LINEAR_API_KEY" = caller/resolved').returncode == 0
    assert launch("agents", {"LINEAR_API_KEY": "caller"},
                  clean + ' && test "$LINEAR_API_KEY" = caller && test "$LANGFUSE_MCP_AUTH" = "Basic cmVzb2x2ZWQ6cmVzb2x2ZWQ="').returncode == 0
    assert launch("agents", {"LANGFUSE_PUBLIC_KEY": "partial"}, "exit 99").returncode == 2
    # Opt-in TTL cache for high-frequency LaunchAgents: resolves once, reuses 0600 cache,
    # respects caller overrides, invalidates on profile update, and survives op outages.
    op_log.write_text("")
    cached_env = {"DOTFILES_WITH_CACHE_TTL": "3600"}
    r = launch("pagerduty", cached_env, clean + ' && test "$PAGERDUTY_TOKEN" = resolved')
    assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)
    cache_file = Path(attached["XDG_CACHE_HOME"]) / "dotfiles-with/pagerduty.env"
    assert cache_file.stat().st_mode & 0o777 == 0o600
    assert cache_file.parent.stat().st_mode & 0o777 == 0o700
    assert op_log.read_text().count("call") == 1
    assert launch("pagerduty", cached_env, clean + ' && test "$PAGERDUTY_TOKEN" = resolved').returncode == 0
    assert op_log.read_text().count("call") == 1
    assert launch("pagerduty", {**cached_env, "PAGERDUTY_TOKEN": "caller"},
                  clean + ' && test "$PAGERDUTY_TOKEN" = caller').returncode == 0
    assert op_log.read_text().count("call") == 1
    # Expired cache falls back to stale cache if 1Password is transiently unavailable.
    old = cache_file.stat().st_mtime - 7200
    os.utime(cache_file, (old, old))
    fallback = launch("pagerduty", {**cached_env, "FAKE_OP_FAIL": "1"},
                      clean + ' && test "$PAGERDUTY_TOKEN" = resolved')
    assert fallback.returncode == 0 and "using cached credentials" in fallback.stderr
    assert op_log.read_text().count("call") == 2
    # Profile file update invalidates fresh cache.
    assert launch("pagerduty", cached_env, 'test "$PAGERDUTY_TOKEN" = resolved').returncode == 0
    assert op_log.read_text().count("call") == 3
    refs_file = Path(attached["XDG_CONFIG_HOME"]) / "dotfiles/secrets/pagerduty.env"
    future = cache_file.stat().st_mtime + 10
    os.utime(refs_file, (future, future))
    assert launch("pagerduty", cached_env, 'test "$PAGERDUTY_TOKEN" = resolved').returncode == 0
    assert op_log.read_text().count("call") == 4


def check_completion_refresh(home, root, fake, env):
    cache = root / "completions"
    cache.mkdir()
    kubectl = fake / "kubectl"
    kubectl.write_text("#!/bin/sh\necho broken; exit 3\n")
    kubectl.chmod(0o755)
    opencode = fake / "opencode"
    opencode.write_text('#!/bin/sh\ntest "$1" = completion && echo usable\n')
    opencode.chmod(0o755)
    (cache / "_kubectl").write_text("known good\n")
    def refresh():
        return subprocess.run(["/bin/zsh", "-fc", 'source "$HOME/.zsh/completion-cache.zsh"; zsh-refresh-completions'],
                              env=dict(env, ZSH_COMPLETIONS_DIR=str(cache)), capture_output=True)
    assert refresh().returncode != 0
    assert (cache / "_kubectl").read_text() == "known good\n"
    assert (cache / "_opencode").read_text() == "usable\n"
    kubectl.write_text("#!/bin/sh\nexit 0\n")
    assert refresh().returncode != 0 and (cache / "_kubectl").read_text() == "known good\n"
    kubectl.write_text('#!/bin/sh\ntest "$*" = "completion zsh" && echo updated\n')
    assert refresh().returncode == 0 and (cache / "_kubectl").read_text() == "updated\n"
    assert sorted(p.name for p in cache.iterdir()) == ["_kubectl", "_opencode"]


def check_git_transport(home, env, is_mini):
    https = "https://github.com/sorin-ionescu/prezto.git"
    git = ["/usr/bin/git", "-C", str(home.parent / "origin"), "remote"]
    subprocess.run(git + ["add", "probe", https], env=env, check=True)
    def remote(*args):
        return subprocess.check_output(git + ["get-url", *args], env=env, text=True).strip()
    assert remote("probe") == https
    assert remote("--push", "probe") == "git@github.com:sorin-ionescu/prezto.git"
    private = "https://github.com/Sawmills/fixture.git"
    subprocess.run(git + ["set-url", "probe", private], env=env, check=True)
    assert remote("probe") == "git@github.com:sawmills/fixture.git"
    if is_mini:
        local = home / ".config/git/dotfiles-local.inc"
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text("[commit]\n  gpgsign = false\n")
        assert subprocess.check_output(["git", "config", "--get", "commit.gpgsign"], env=env,
                                       cwd=home, text=True).strip() == "false"


def check_git_workflow(root, env):
    repo = root / "working"
    subprocess.run(["git", "init", "-q", "-b", "main", repo], env=env, check=True)
    def git(*args, check=True):
        return subprocess.run(["git", *args], cwd=repo, env=env, check=check,
                              text=True, capture_output=True)
    git("config", "commit.gpgsign", "false")
    (repo / ".gitattributes").write_text("*.asset filter=lfs diff=lfs merge=lfs -text\n")
    (repo / "one.asset").write_text("sample asset\n")
    git("add", ".gitattributes", "one.asset")
    pointer = git("show", ":one.asset").stdout
    assert pointer.startswith("version https://git-lfs.github.com/spec/v1\noid sha256:")
    git("commit", "-qm", "original")
    git("amend", "-qm", "revised")
    assert git("log", "-1", "--format=%s").stdout.strip() == "revised"
    remote = root / "remote.git"
    git("init", "-q", "--bare", "-b", "main", remote)
    git("remote", "add", "origin", remote)
    git("push", "-qu", "origin", "main")
    git("up")
    clone = root / "clone"
    git("clone", "-q", remote, clone)
    assert (clone / "one.asset").read_text() == "sample asset\n"
    # These commands are usually invoked with an unrelated feature checked out.
    git("branch", "integrated")
    git("switch", "-qc", "feature")
    git("commit", "-qm", "work in progress", "--allow-empty")
    git("branch", "pending")
    git("delete-merged")
    git("delete-merged")
    assert set(git("branch", "--format=%(refname:short)").stdout.split()) == {"main", "feature", "pending"}
    git("push", "origin", "HEAD:refs/pull/42/head")
    git("checkout-pr", "42")
    assert git("branch", "--show-current").stdout.strip() == "pr/42"
    git("switch", "main")
    git("commit", "-qm", "rewritten review", "--allow-empty")
    git("push", "--force", "origin", "HEAD:refs/pull/42/head")
    assert git("checkout-pr", "42", check=False).returncode != 0
    assert git("branch", "--show-current").stdout.strip() == "main"
    git("checkout-pr", "42", "fresh-review")
    assert git("rev-parse", "HEAD").stdout == git("rev-parse", "main").stdout
    assert git("checkout-pr", "43", check=False).returncode != 0
    git("remote", "set-url", "origin", root / "absent")
    assert git("up", check=False).returncode != 0


def check_mini_ownership(cm, home, names, is_mini, env):
    for name in ("AGENTS.md", "oh-my-opencode.json"):
        assert (".config/opencode/" + name in names) != is_mini
    assert not any(p.startswith(".config/opencode/skills/") for p in names)
    config = home / ".config/opencode/opencode.json"
    settings = json.loads(config.read_text())
    assert "opencode-antigravity-auth@2.1.2" in settings["plugin"]
    assert not any(entry.startswith("file:") for entry in settings["plugin"])
    plugin_dir = home / ".local/share/opencode"
    plugin_dir.mkdir(parents=True, exist_ok=True)
    auth = plugin_dir / "anthropic-multi-auth-plugin.mjs"
    codex = plugin_dir / "openai-codex-multi-auth-plugin.mjs"
    auth.touch()
    codex.touch()
    config.unlink()  # Exercise a fresh seed after the external installer ran.
    cm("apply", config)
    settings = json.loads(config.read_text())
    assert auth.as_uri() in settings["plugin"]
    assert (codex.as_uri() in settings["plugin"]) == is_mini
    assert config.stat().st_mode & 0o777 == 0o600
    if is_mini:
        settings["plugin"] = ["locally-installed"]
        settings["model"] = "outdated"
        settings["localOnly"] = True
        config.write_text(json.dumps(settings))
        cm("apply", config)
        merged = json.loads(config.read_text())
        assert merged["plugin"] == settings["plugin"] and merged["localOnly"]
        assert merged["model"] != "outdated"
        del merged["plugin"]
        config.write_text(json.dumps(merged))
        cm("apply", config)
        assert "plugin" not in json.loads(config.read_text())

    config = home / ".ssh/config"
    include = "~/.ssh/config.d/mini-fleet.conf"
    assert (include in config.read_text()) == is_mini
    assert "Include ~/.ssh/config.d/local.conf" in config.read_text()
    # Verify both Apple SSH and any Homebrew/OpenSSH binary accept the rendered config.
    ssh_probe = home / ".ssh/test-probe-config"
    ssh_probe.write_text(config.read_text().replace("~/", str(home) + "/"))
    for ssh_bin in {p for p in ("/usr/bin/ssh", shutil.which("ssh")) if p and Path(p).is_file()}:
        subprocess.run([ssh_bin, "-G", "-F", ssh_probe, "github.com"],
                       env=env, check=True, stdout=subprocess.DEVNULL)
    if is_mini:
        snippet = home / ".ssh/config.d/mini-fleet.conf"
        snippet.parent.mkdir(parents=True, exist_ok=True)
        snippet.write_text("Match host guarded.invalid\n  ProxyCommand /usr/bin/false\n")
        # OpenSSH expands ~ using the passwd database, even in a fixture HOME.
        isolated = home / ".ssh/test-config"
        isolated.write_text(config.read_text().replace("~/", str(home) + "/"))
        for host in ("guarded.invalid", "other.invalid"):
            result = subprocess.check_output(["/usr/bin/ssh", "-G", "-F", isolated, host],
                                             env=env, text=True, stderr=subprocess.DEVNULL)
            assert ("proxycommand /usr/bin/false" in result) == (host == "guarded.invalid")


def check_tmux_plugins(cm, home, root, env, is_mini):
    # Exercise the real clone/retry path against local Git repos, including versioned plugins.
    origin = root / "origin"
    subprocess.run(["git", "-c", "tag.gpgsign=false", "tag", "v2.3.2"], cwd=origin, env=env, check=True)
    config = home / ".tmux.conf"
    plugins = re.findall(r"^set -g @plugin '([^']+)'", config.read_text(), re.M)
    assert "tmux-plugins/tpm" in plugins and ("accessd/tmux-agent-indicator" in plugins) == is_mini
    mirrors = root / "mirrors"
    last_repo = plugins[-1].split("#")[0]
    urls = {item.split("#")[0] for item in plugins} | {"catppuccin/tmux"}
    def mirror(repo):
        link = mirrors / (repo + ".git")
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(origin)
    for repo in urls - {last_repo}:
        mirror(repo)
    env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="url." + mirrors.as_uri() + "/.insteadOf",
               GIT_CONFIG_VALUE_0="https://github.com/")
    hook = home / "30-tmux-plugins.sh"
    assert cm("apply", hook, check=False).returncode != 0
    mirror(last_repo)
    cm("apply", hook)
    for plugin in plugins:
        assert (home / ".tmux/plugins" / plugin.split("#")[0].split("/")[-1] / ".git").is_dir()
    assert (home / ".config/tmux/plugins/catppuccin/tmux/.git").is_dir() == is_mini
    tmux = shutil.which("tmux")
    assert tmux, "tmux is required for checking profile syntax"
    server = [tmux, "-S", str(root / "test.sock"), "-f", "/dev/null"]
    subprocess.run(server + ["new-session", "-d", "sleep 60"], env=env, check=True)
    try:
        subprocess.run(server + ["source-file", "-n", str(config)], env=env, check=True)
        if is_mini:
            for script in (".tmux-pane-log.sh", "bin/agent-status", "bin/agent-sidebar"):
                assert os.access(home / script, os.X_OK)
                subprocess.run(["/bin/bash", "-n", home / script], check=True)
            subprocess.run([home / ".tmux-pane-log.sh", "fixture"], input="sample line\n",
                           text=True, env=env, check=True)
            assert "pane=fixture sample line" in (home / ".tmux-agent-output.log").read_text()
            helpers_env = dict(env, TMUX=str(root / "test.sock") + ",0,0",
                               PATH=env["PATH"] + ":" + str(Path(tmux).parent), AGENT_STATUS_WAIT="0")
            session = subprocess.check_output(server + ["display-message", "-p", "#{session_name}"],
                                              env=env, text=True).strip()
            output = subprocess.check_output([home / "bin/agent-status", session], env=helpers_env)
            assert b"Agent Dashboard" in output
    finally:
        subprocess.run(server + ["kill-server"], env=env, check=True)


if __name__ == "__main__":
    for profile in ("", "macbook", "mini"):
        with TemporaryDirectory() as tmp:
            check_profile(Path(tmp), profile)
