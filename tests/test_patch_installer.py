"""Exercise installer preflight and idempotence against real disposable Git repos."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
PATCH_NAMES = (
    "hermes-discord-admin.patch",
    "discord-native-thread-auto-rename.patch",
)


@pytest.fixture
def installation(tmp_path):
    pack = tmp_path / "pack"
    repo = tmp_path / "repo"
    (pack / "scripts").mkdir(parents=True)
    (pack / "patches").mkdir()
    repo.mkdir()
    shutil.copy2(ROOT / "scripts/apply-discord-admin-pack.sh", pack / "scripts")
    shutil.copy2(ROOT / "scripts/check-native-threading.py", pack / "scripts")
    (repo / "hermes_cli").mkdir()
    (repo / "hermes_cli/config_defaults.py").write_text('DEFAULT_CONFIG = {"free_response_auto_thread": False}\n')
    (repo / "plugins/platforms/discord").mkdir(parents=True)
    (repo / "plugins/platforms/discord/adapter.py").write_text(
        'def _discord_free_response_auto_thread():\n    return "DISCORD_FREE_RESPONSE_AUTO_THREAD"\n'
    )
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
    for index, name in enumerate(PATCH_NAMES):
        (repo / f"feature-{index}").write_text("old\n")
        (pack / "patches" / name).write_text(
            f"diff --git a/feature-{index} b/feature-{index}\n"
            f"--- a/feature-{index}\n+++ b/feature-{index}\n"
            "@@ -1 +1 @@\n-old\n+new\n"
        )
    return pack, repo


def install(pack, repo, hermes="ok"):
    """Run the installer with a stand-in `hermes` CLI so no real Hermes config is touched.

    hermes: "ok" records its arguments, "fail" exits non-zero, "missing" is not on PATH.
    """
    bin_dir = pack.parent / "bin"
    bin_dir.mkdir(exist_ok=True)
    stub = bin_dir / "hermes"
    stub.unlink(missing_ok=True)
    if hermes != "missing":
        stub.write_text(
            "#!/bin/sh\n"
            f'echo "$@" >> "{pack.parent}/hermes-calls.txt"\n'
            f'exit {0 if hermes == "ok" else 1}\n'
        )
        stub.chmod(0o755)
    # A PATH with only the stub, git and this Python: the real interpreter's folder may hold
    # a real `hermes` (it does in the compatibility check's venv).
    python_link = bin_dir / "python"
    if not python_link.exists():
        python_link.symlink_to(sys.executable)
    git_dir = str(Path(shutil.which("git")).parent)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{git_dir}:/usr/bin:/bin",
        "HERMES_HOME": str(pack.parent / "home"),
    }
    env.pop("HERMES_DISCORD_SKIP_THREADING", None)
    return subprocess.run(
        ["bash", str(pack / "scripts/apply-discord-admin-pack.sh"), str(repo)],
        text=True, capture_output=True, env=env,
    )


def hermes_calls(pack):
    log = pack.parent / "hermes-calls.txt"
    return log.read_text().splitlines() if log.exists() else []


def test_installer_turns_free_response_threading_on(installation):
    pack, repo = installation
    result = install(pack, repo)
    assert result.returncode == 0, result.stderr
    assert "threading_enabled=true" in result.stdout
    assert hermes_calls(pack) == ["config set discord.free_response_auto_thread true"]


@pytest.mark.parametrize("hermes", ["missing", "fail"])
def test_installer_warns_loudly_when_it_cannot_turn_threading_on(installation, hermes):
    pack, repo = installation
    result = install(pack, repo, hermes=hermes)
    assert result.returncode == 0, result.stderr  # the patches are still applied
    assert "threading is NOT on" in result.stderr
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
