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
    shutil.copytree(SOURCE, source, ignore=shutil.ignore_patterns(".git", ".worktrees"))
    (source / "dot_fixture.tmpl.bak-123").touch()
    (source / "private_dot_config" / "private_fixture.tmpl.bak.123").touch()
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
    cfg = '[data]\nmachine="personal"\nname="Tester"\nemail="fixture@example.invalid"\n'
    config.write_text(cfg + (f'hostRole="{role}"\n' if role else ""))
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
    # Exercise the production secret configuration with no token in chezmoi's environment.
    rendered = cm("execute-template", "--init", "--promptChoice", "hostRole=" + (role or "macbook"), "--file",
                  source / ".chezmoi.toml.tmpl").stdout
    launcher = str(source / "dot_local/share/dotfiles/bin/executable_dotfiles-op")
    assert launcher in rendered
    if not role:
        rendered = "\n".join(line for line in rendered.splitlines() if not line.strip().startswith("hostRole ="))
    config.write_text(rendered.replace(launcher, str(fake / "op")))
    is_mini = role == "mini"
    private = cm("cat", home / ".env.private").stdout
    assert private.count("fixture-value") == (4 if is_mini else 2)
    # The mini fleet tools and launchd watchers need these keys in every shell.
    for key in ("LINEAR_API_KEY", "PAGERDUTY_TOKEN"):
        assert (f'export {key}="fixture-value"' in private) == is_mini, key
    names = set(cm("managed", "--exclude", "externals,scripts", "--path-style", "relative").stdout.splitlines())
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
    assert 'source "$HOME/.env.private"' in (home / ".zshenv").read_text()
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
        registry.parent.mkdir(parents=True)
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
    print((role or "default") + ": targets, secret mode, settings, shell syntax and Brew retry passed")


if __name__ == "__main__":
    for profile in ("", "macbook", "mini"):
        with TemporaryDirectory() as tmp:
            check_profile(Path(tmp), profile)
