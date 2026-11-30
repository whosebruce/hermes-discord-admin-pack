"""Exercise installer preflight and idempotence against real disposable Git repos."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PATCH_NAMES = (
    "hermes-discord-admin.patch",
    "discord-native-thread-auto-rename.patch",
)


@pytest.fixture
def installation(tmp_path):
    pack = tmp_path / "pack"
    repo = tmp_path / "repo"
    shutil.copytree(ROOT / "scripts", pack / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    (pack / "patches").mkdir()
    repo.mkdir()
    (repo / "hermes_cli").mkdir()
    (repo / "hermes_cli/config_defaults.py").write_text('DEFAULT_CONFIG = {"free_response_auto_thread": False}\n')
    (repo / "plugins/platforms/discord").mkdir(parents=True)
    (repo / "plugins/platforms/discord/adapter.py").write_text(
        'def _discord_free_response_auto_thread():\n    return "DISCORD_FREE_RESPONSE_AUTO_THREAD"\n'
    )
    (repo / "tools").mkdir()
    (repo / "tools/discord_tool.py").write_text("ACTIONS = ()\n")
    (repo / "upstream.txt").write_text("release 1\n")
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
    for index, name in enumerate(PATCH_NAMES):
        (repo / f"feature-{index}").write_text("old\n")
        (pack / "patches" / name).write_text(
            f"diff --git a/feature-{index} b/feature-{index}\n"
            f"--- a/feature-{index}\n+++ b/feature-{index}\n"
            "@@ -1 +1 @@\n-old\n+new\n"
        )
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "release 1")
    return pack, repo


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=test", "-c", "user.email=test", *args],
        check=True, capture_output=True, text=True,
    ).stdout


READY_CONFIG = (
    "# the operator's own note\n"
    "discord:\n"
    "  free_response_channels:\n"
    "  - CHANNEL_ALPHA  # command lane\n"
    "  free_response_auto_thread: true\n"
    "approvals:\n"
    "  mode: smart\n"
)

# Stands in for the real `hermes` so no test can touch a real Hermes install or config.
# `update` behaves like a release: it refuses a dirty tree, moves the code forward and
# resets a setting the operator had chosen.
HERMES_STUB = """#!/bin/sh
echo "$@" >> "{calls}"
case "$1 $2" in
  "update --help") echo "  --yes  --no-gateway-restart  --channel CHANNEL"; exit 0 ;;
  "config set") exit {config_set_exit} ;;
esac
if [ "$1" = update ]; then
  [ "{update_exit}" = 0 ] || exit {update_exit}
  cd "{repo}" || exit 9
  [ -z "$(git status --porcelain)" ] || {{ echo "dirty tree" >&2; exit 8; }}
  echo "release 2" > upstream.txt
  git -c user.name=test -c user.email=test commit -qam "release 2" || exit 7
  sed -i.bak 's/free_response_auto_thread: true/free_response_auto_thread: false/' "$HERMES_HOME/config.yaml"
  rm -f "$HERMES_HOME/config.yaml.bak"
fi
exit 0
"""


def sandbox_env(pack, repo, hermes="ok", update_exit=0, **extra):
    """An environment whose HOME, Hermes home, lock and bin folder all live in tmp_path.

    hermes: "ok" works, "fail" fails `config set`, "missing" is not on PATH.
    """
    root = pack.parent
    bin_dir = root / "bin"
    bin_dir.mkdir(exist_ok=True)
    stub = bin_dir / "hermes"
    stub.unlink(missing_ok=True)
    if hermes != "missing":
        stub.write_text(HERMES_STUB.format(
            calls=root / "hermes-calls.txt", repo=repo, update_exit=update_exit,
            config_set_exit=0 if hermes == "ok" else 1,
        ))
        stub.chmod(0o755)
    # A PATH with only the stub, git and this Python: the real interpreter's folder may hold
    # a real `hermes` (it does in the compatibility check's venv).
    for name in ("python", "python3"):
        launcher = bin_dir / name
        launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
        launcher.chmod(0o755)
    git_dir = str(Path(shutil.which("git")).parent)
    home = root / "home"
    home.mkdir(exist_ok=True)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{git_dir}:/usr/bin:/bin",
        "HOME": str(root / "account"),
        "HERMES_HOME": str(home),
        "HERMES_REPO": str(repo),
        "HERMES_DISCORD_BIN_DIR": str(root / "user-bin"),
        "HERMES_DISCORD_ALLOW_TEMP_PACK": "1",
        **extra,
    }
    for name in ("HERMES_DISCORD_SKIP_THREADING", "HERMES_DISCORD_SKIP_APPROVALS",
                 "HERMES_DISCORD_CONFIG_LOCK",
                 "HERMES_DISCORD_PACK_HOME", "HERMES_DISCORD_REQUIRE_SMART_APPROVALS",
                 "HERMES_DISCORD_UPDATE_CHANNEL", "HERMES_DISCORD_RUN_UPSTREAM_TESTS"):
        if name not in extra:
            env.pop(name, None)
    return env


def install(pack, repo, hermes="ok", guard=False):
    """Run the installer in the sandbox. The update guard is off unless a test asks for it."""
    extra = {} if guard else {"HERMES_DISCORD_SKIP_GUARD": "1"}
    return subprocess.run(
        ["bash", str(pack / "scripts/apply-discord-admin-pack.sh"), str(repo)],
        text=True, capture_output=True, env=sandbox_env(pack, repo, hermes=hermes, **extra),
    )


def hermes_calls(pack):
    log = pack.parent / "hermes-calls.txt"
    return log.read_text().splitlines() if log.exists() else []


def test_installer_turns_free_response_threading_on(installation):
    pack, repo = installation
    result = install(pack, repo)
    assert result.returncode == 0, result.stderr
    assert "threading_enabled=true" in result.stdout
    assert "smart_approvals_enabled=true" in result.stdout
    assert hermes_calls(pack) == [
        "config set discord.free_response_auto_thread true",
        "config set approvals.mode smart",
    ]


@pytest.mark.parametrize("hermes", ["missing", "fail"])
def test_installer_warns_loudly_when_it_cannot_turn_threading_on(installation, hermes):
    pack, repo = installation
    result = install(pack, repo, hermes=hermes)
    assert result.returncode == 0, result.stderr  # the patches are still applied
    assert "threading is NOT on" in result.stderr
    assert "smart approvals are NOT on" in result.stderr
    assert "threading_enabled=true" not in result.stdout
    assert (repo / "feature-0").read_text() == "new\n"


def test_incompatible_patch_leaves_threading_config_alone(installation):
    pack, repo = installation
    (repo / "feature-1").write_text("incompatible\n")
    assert install(pack, repo).returncode != 0
    assert hermes_calls(pack) == []


def test_installer_applies_once_then_is_noop(installation):
    pack, repo = installation
    first = install(pack, repo)
    assert first.returncode == 0, first.stderr
    second = install(pack, repo)
    assert second.returncode == 0, second.stderr
    assert second.stdout.count("already applied:") == len(PATCH_NAMES)
    assert all((repo / f"feature-{i}").read_text() == "new\n" for i in range(len(PATCH_NAMES)))


@pytest.mark.parametrize("legacy", [False, True])
def test_installer_refuses_missing_native_or_retired_patch(installation, legacy):
    pack, repo = installation
    adapter = repo / "plugins/platforms/discord/adapter.py"
    adapter.write_text(adapter.read_text() + '\nDISCORD_AUTO_THREAD_FREE_RESPONSE = True\n' if legacy else '')
    result = install(pack, repo)
    assert result.returncode != 0
    assert all((repo / f"feature-{i}").read_text() == "old\n" for i in range(len(PATCH_NAMES)))


def add_compat_variant(pack, repo):
    """An older Hermes release: the current admin patch no longer fits, a compat variant does."""
    (repo / "feature-0").write_text("older\n")
    (pack / "patches/compat").mkdir(exist_ok=True)
    (pack / "patches/compat/hermes-discord-admin.v2026.9.24.patch").write_text(
        "diff --git a/feature-0 b/feature-0\n--- a/feature-0\n+++ b/feature-0\n"
        "@@ -1 +1 @@\n-older\n+newer\n"
    )


def test_installer_falls_back_to_compat_variant_once(installation):
    pack, repo = installation
    add_compat_variant(pack, repo)
    first = install(pack, repo)
    assert first.returncode == 0, first.stderr
    assert "pending: hermes-discord-admin.patch (hermes-discord-admin.v2026.9.24.patch)" in first.stdout
    assert (repo / "feature-0").read_text() == "newer\n"
    assert (repo / "feature-1").read_text() == "new\n"
    second = install(pack, repo)
    assert second.returncode == 0, second.stderr
    assert "already applied: hermes-discord-admin.patch (hermes-discord-admin.v2026.9.24.patch)" in second.stdout
    assert second.stdout.count("already applied:") == len(PATCH_NAMES)


def test_installer_prefers_current_patch_over_compat_variant(installation):
    pack, repo = installation
    add_compat_variant(pack, repo)
    (repo / "feature-0").write_text("old\n")  # current Hermes: the main patch fits
    result = install(pack, repo)
    assert result.returncode == 0, result.stderr
    assert "pending: hermes-discord-admin.patch (hermes-discord-admin.patch)" in result.stdout
    assert (repo / "feature-0").read_text() == "new\n"


def test_no_fitting_variant_applies_nothing(installation):
    pack, repo = installation
    add_compat_variant(pack, repo)
    (repo / "feature-0").write_text("unrelated\n")
    result = install(pack, repo)
    assert result.returncode != 0
    assert "No patches were applied" in result.stderr
    assert (repo / "feature-1").read_text() == "old\n"


def test_late_incompatible_patch_does_not_partially_apply(installation):
    pack, repo = installation
    (repo / "feature-1").write_text("incompatible\n")
    result = install(pack, repo)
    assert result.returncode != 0
    assert "No patches were applied" in result.stderr
    assert (repo / "feature-0").read_text() == "old\n"
    assert (repo / "feature-1").read_text() == "incompatible\n"


def lock_path(pack):
    return pack.parent / "home/local-overrides/discord-admin-config-lock.yaml"


def test_installer_sets_up_the_update_guard(installation):
    pack, repo = installation
    (pack.parent / "home").mkdir()
    (pack.parent / "home/config.yaml").write_text(READY_CONFIG)
    result = install(pack, repo, guard=True)
    assert result.returncode == 0, result.stderr
    assert "update_guard=installed" in result.stdout
    assert "CHANNEL_ALPHA" not in result.stdout + result.stderr
    values = yaml.safe_load(lock_path(pack).read_text())["profiles"]["default"]["values"]
    assert values["discord.free_response_channels"] == ["CHANNEL_ALPHA"]
    assert values["discord.free_response_auto_thread"] is True
    # Hermes's defaults are written down, so a later change of default cannot change behavior.
    assert values["discord.require_mention"] is True
    assert values["discord.auto_thread"] is True
    wrapper = pack.parent / "user-bin/hermes-discord-safe-update"
    assert wrapper.resolve() == (pack / "scripts/hermes-discord-safe-update.sh").resolve()


def test_installer_keeps_an_existing_lock(installation):
    pack, repo = installation
    (pack.parent / "home").mkdir()
    (pack.parent / "home/config.yaml").write_text(READY_CONFIG)
    lock_path(pack).parent.mkdir(parents=True)
    lock_path(pack).write_text("profiles: {}\n")
    result = install(pack, repo, guard=True)
    assert result.returncode == 0, result.stderr
    assert "update_guard=already_installed" in result.stdout
    assert lock_path(pack).read_text() == "profiles: {}\n"


def test_installer_warns_loudly_when_the_guard_cannot_be_installed(installation):
    pack, repo = installation  # no config.yaml in the Hermes home
    result = install(pack, repo, guard=True)
    assert result.returncode == 0, result.stderr  # the patches are still applied
    assert "update guard is NOT installed" in result.stderr
    assert not lock_path(pack).exists()
    assert (repo / "feature-0").read_text() == "new\n"


def test_guard_refuses_a_profile_without_smart_approvals(installation):
    pack, repo = installation
    (pack.parent / "home").mkdir()
    (pack.parent / "home/config.yaml").write_text(READY_CONFIG.replace("mode: smart", "mode: manual"))
    result = install(pack, repo, guard=True)
    assert result.returncode == 0, result.stderr  # the patches are still applied
    assert "update guard is NOT installed" in result.stderr
    assert "hermes config set approvals.mode smart" in result.stderr
    assert not lock_path(pack).exists()


def test_guard_approvals_rule_can_be_lifted(installation):
    pack, repo = installation
    (pack.parent / "home").mkdir()
    (pack.parent / "home/config.yaml").write_text(READY_CONFIG.replace("mode: smart", "mode: manual"))
    result = subprocess.run(
        ["bash", str(pack / "scripts/apply-discord-admin-pack.sh"), str(repo)],
        text=True, capture_output=True,
        env=sandbox_env(pack, repo, HERMES_DISCORD_REQUIRE_SMART_APPROVALS="0"),
    )
    assert result.returncode == 0, result.stderr
    assert "update_guard=installed" in result.stdout


def safe_update(pack, repo, **env):
    """Run the wrapper the way an operator does: through the symlink the guard installs."""
    return subprocess.run(
        [str(pack.parent / "user-bin/hermes-discord-safe-update")],
        text=True, capture_output=True, env=sandbox_env(pack, repo, **env),
    )


@pytest.fixture
def guarded(installation):
    pack, repo = installation
    home = pack.parent / "home"
    home.mkdir()
    (home / "config.yaml").write_text(READY_CONFIG)
    (repo / "local-note.txt").write_text("the operator's own untracked file\n")
    result = install(pack, repo, guard=True)
    assert result.returncode == 0, result.stderr
    return pack, repo, home


def test_safe_update_moves_hermes_forward_and_puts_everything_back(guarded):
    pack, repo, home = guarded
    result = safe_update(pack, repo)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "safe_update_complete=true" in result.stdout
    assert "gateway_restarted=false" in result.stdout
    assert "CHANNEL_ALPHA" not in result.stdout + result.stderr
    # Hermes's own updater ran, on a clean tree, without restarting anything.
    assert "update --yes --no-gateway-restart" in hermes_calls(pack)
    assert (repo / "upstream.txt").read_text() == "release 2\n"
    # The pack's patches and the operator's own file are back on the new code.
    assert all((repo / f"feature-{i}").read_text() == "new\n" for i in range(len(PATCH_NAMES)))
    assert (repo / "local-note.txt").exists()
    # The setting the update reset is restored from the lock.
    config = yaml.safe_load((home / "config.yaml").read_text())
    assert config["discord"]["free_response_auto_thread"] is True
    assert config["discord"]["free_response_channels"] == ["CHANNEL_ALPHA"]
    assert list((home / "backups").glob("discord-safe-update-*/config.yaml"))


def test_safe_update_keeps_config_comments_when_ruamel_is_there(guarded):
    pytest.importorskip("ruamel.yaml")
    pack, repo, home = guarded
    assert safe_update(pack, repo).returncode == 0
    text = (home / "config.yaml").read_text()
    assert "# the operator's own note" in text
    assert "# command lane" in text


def test_safe_update_passes_a_chosen_channel_to_hermes(guarded):
    pack, repo, _ = guarded
    result = safe_update(pack, repo, HERMES_DISCORD_UPDATE_CHANNEL="stable")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "update --yes --no-gateway-restart --channel stable" in hermes_calls(pack)


def test_failed_hermes_update_leaves_the_patches_and_local_work_in_place(guarded):
    pack, repo, home = guarded
    before = (home / "config.yaml").read_text()
    result = safe_update(pack, repo, update_exit=5)
    assert result.returncode == 4
    assert "error=hermes_update_failed" in result.stderr
    assert "safe_update_complete" not in result.stdout
    assert (repo / "upstream.txt").read_text() == "release 1\n"
    assert all((repo / f"feature-{i}").read_text() == "new\n" for i in range(len(PATCH_NAMES)))
    assert (repo / "local-note.txt").exists()
    assert (home / "config.yaml").read_text() == before


def test_helpers_find_the_python_current_hermes_keeps_outside_the_checkout(installation):
    """A real install has no system Python and no venv in the checkout."""
    pack, repo = installation
    venv_bin = repo.parent / "installs/abc123/environments/def456/venv/bin"
    venv_bin.mkdir(parents=True)
    (venv_bin / "python").write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    (venv_bin / "python").chmod(0o755)
    env = sandbox_env(pack, repo)
    for name in ("python", "python3"):
        (pack.parent / "bin" / name).unlink()
    env["PATH"] = f"{pack.parent / 'bin'}:{Path(shutil.which('git')).parent}"  # no system Python either
    found = subprocess.run(
        ["/bin/bash", "-c", f'source "{pack}/scripts/_pack_python.sh"; pack_python "{repo}"'],
        text=True, capture_output=True, env=env,
    )
    assert found.returncode == 0, found.stderr
    assert found.stdout.strip() == str(venv_bin / "python")
