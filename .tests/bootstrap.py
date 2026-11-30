#!/usr/bin/env python3
"""Exercise both chezmoi host profiles without a vault, package installs or live targets."""
import os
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
        "brew": 'echo call >> "$PROBE_LOG"; test -f "$PROBE_READY"',
        "mise": "exit 0",
    }.items():
        program = fake / name
        program.write_text("#!/bin/sh\n" + body + "\n")
        program.chmod(0o755)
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
    assert cm("cat", home / ".env.private").stdout.count("fixture-value") == 2
    names = set(cm("managed", "--exclude", "externals,scripts", "--path-style", "relative").stdout.splitlines())
    is_mini = role == "mini"
    for fleet in [".codex/hooks.json", ".codex/hooks/tmux-bridge.sh", ".tmux-agent-art.sh", ".tmux-agent-control-mode.sh",
                  ".config/tmux/tmux.conf", "bin/tmux-agent-metadata"]:
        assert (fleet in names) == is_mini, fleet
    assert (".pi/agent/models.json" in names) != is_mini
    assert not any(".bak" in name for name in names)
    selected = [home / p for p in (".zshenv", ".zshrc", ".zprofile", ".Brewfile",
                ".tmux.conf", ".config/ghostty/config", ".pi/agent/settings.json",
                ".config/mise/config.toml", ".config/cursor/settings.json")]
    for target in selected:
        target.parent.mkdir(parents=True, exist_ok=True)
    cm("apply", "--exclude", "externals,scripts", *selected)
    assert (home / ".zshenv").stat().st_mode & 0o777 == 0o600
    assert "fixture-value" not in (home / ".zshenv").read_text()
    for name, target in [("private_config", ".config/ghostty/config"), ("settings.json", ".pi/agent/settings.json"),
                         ("dot_tmux.conf", ".tmux.conf")]:
        expected = source / ".chezmoitemplates" / (role or "macbook") / name
        assert expected.read_bytes() == (home / target).read_bytes(), target
    for shellfile in (".zshenv", ".zshrc", ".zprofile"):
        subprocess.run(["/bin/zsh", "-fn", str(home / shellfile)], env=env, check=True)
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
    helpers = home / "executable_bin"
    expected_helpers = {"ccat", "docker-kill-all", "docker-remove-all-images",
                        "docker-remove-dangling-images", "docker-remove-stopped-images",
                        "git-checkout-pr", "git-delete-merged", "git-update", "orgid-hash",
                        "rotate-password"}
    assert {p.name for p in helpers.iterdir()} == expected_helpers
    for name in expected_helpers:
        assert (helpers / name).stat().st_mode & 0o777 == 0o755, name
    assert ("zstyle ':completion:*:descriptions' format" in (home / ".zshrc").read_text()) != is_mini
    bundle = (home / ".Brewfile").read_text()
    assert ('cask "ghostty"' in bundle) == is_mini
    assert ('brew "tfenv"' in bundle) == is_mini
    assert 'brew "rust"' not in bundle
    script_target = home / "10-brew-bundle.sh"
    first = cm("apply", script_target, check=False)
    assert first.returncode != 0 and (root / "calls").read_text() == "call\n", first.stderr
    (root / "ready").touch()
    cm("apply", script_target)
    cm("apply", script_target)
    assert (root / "calls").read_text() == "call\ncall\n"
    print((role or "default") + ": init --apply, ownership, modes, shell syntax and Brew retry passed")


def check_research_preferences(cm, home, is_mini):
    dest = home / ".config/last30days/.env"
    fresh = dest.read_text()
    assert dest.stat().st_mode & 0o777 == 0o600
    assert "BROWSER_CONSENT=" not in fresh and "SETUP_COMPLETE=" not in fresh
    assert ("LAST30DAYS_MEMORY_DIR=" in fresh) == is_mini
    for consent in ("true", "false"):
        preferences = (f"# custom preferences\nBROWSER_CONSENT={consent}\n"
                       f"REDDIT_BROWSER_CONSENT={consent}\nMY_SETTING=custom")
        dest.write_text("OPENAI_API_KEY=stale\n" + preferences)
        dest.chmod(0o644)
        cm("--force", "apply", dest)
        updated = dest.read_text()
        assert preferences in updated and "stale" not in updated
        assert updated.count("fixture-value") == 5
        assert updated.count("OPENAI_API_KEY=") == 1
        assert dest.stat().st_mode & 0o777 == 0o600
        cm("apply", dest)
        assert dest.read_text() == updated


def check_cursor_links(cm, home):
    hook = home / "link-cursor-settings.sh"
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
    cm("apply", hook)
    assert not settings.is_symlink() and settings.read_text() == '{"editor":"local"}'
    assert bindings.samefile(external)
    # A missing link is repaired on a later apply.
    bindings.unlink()
    cm("apply", hook)
    assert bindings.samefile(managed / bindings.name)


if __name__ == "__main__":
    for profile in ("", "macbook", "mini"):
        with TemporaryDirectory() as tmp:
            check_profile(Path(tmp), profile)
