from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def run_script(name: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / name), *args],
        text=True,
        capture_output=True,
        check=False,
    )


def load_script(name: str):
    path = ROOT / "scripts" / name
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), path)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_configure_command_lane_sets_smart_approvals_without_logging_identifier(tmp_path: Path):
    home = tmp_path / "profile"
    result = run_script(
        "configure-discord-threading.py",
        "--hermes-home",
        str(home),
        "--channel",
        "CHANNEL_ALPHA",
        "--restrict-to-configured-channels",
        "--approvals-mode",
        "smart",
        "--enable-output-redaction",
    )
    assert result.returncode == 0, result.stderr
    assert "CHANNEL_ALPHA" not in result.stdout
    config = yaml.safe_load((home / "config.yaml").read_text())
    assert config["discord"]["free_response_channels"] == ["CHANNEL_ALPHA"]
    assert config["discord"]["allowed_channels"] == ["CHANNEL_ALPHA"]
    assert config["discord"]["free_response_auto_thread"] is True
    assert config["approvals"]["mode"] == "smart"
    assert config["security"]["redact_secrets"] is True
    assert config["privacy"]["redact_pii"] is True


def test_config_lock_reapplies_values_without_printing_values(tmp_path: Path):
    home = tmp_path / "profile"
    home.mkdir()
    (home / "config.yaml").write_text("discord:\n  auto_thread: false\n")
    lock = tmp_path / "lock.yaml"
    lock.write_text(
        yaml.safe_dump(
            {
                "profiles": {
                    "default": {
                        "home": str(home),
                        "values": {
                            "discord.auto_thread": True,
                            "discord.free_response_channels": ["CHANNEL_ALPHA"],
                            "approvals.mode": "smart",
                        },
                    }
                }
            }
        )
    )
    result = run_script("apply-config-lock.py", "--lock", str(lock))
    assert result.returncode == 0, result.stderr
    assert "CHANNEL_ALPHA" not in result.stdout
    config = yaml.safe_load((home / "config.yaml").read_text())
    assert config["discord"]["auto_thread"] is True
    assert config["approvals"]["mode"] == "smart"


def test_capture_config_lock_keeps_values_out_of_stdout(tmp_path: Path):
    home = tmp_path / "profile"
    home.mkdir()
    (home / "config.yaml").write_text(
        yaml.safe_dump(
            {
                "discord": {
                    "require_mention": True,
                    "auto_thread": True,
                    "free_response_auto_thread": True,
                    "free_response_channels": ["CHANNEL_ALPHA"],
                    "allowed_channels": ["CHANNEL_ALPHA"],
                },
                "approvals": {"mode": "smart"},
                "security": {"redact_secrets": True},
                "privacy": {"redact_pii": True},
                "model": {"api_key": "DO_NOT_CAPTURE"},
            }
        )
    )
    output = tmp_path / "local-overrides" / "lock.yaml"
    result = run_script(
        "capture-discord-config-lock.py",
        "--profile",
        f"default={home}",
        "--output",
        str(output),
        "--require-smart-approvals",
    )
    assert result.returncode == 0, result.stderr
    assert "CHANNEL_ALPHA" not in result.stdout
    assert "DO_NOT_CAPTURE" not in result.stdout
    lock = yaml.safe_load(output.read_text())
    values = lock["profiles"]["default"]["values"]
    assert values["discord.free_response_channels"] == ["CHANNEL_ALPHA"]
    assert values["approvals.mode"] == "smart"
    assert values["security.redact_secrets"] is True
    assert values["privacy.redact_pii"] is True
    assert all("api_key" not in key for key in values)


def test_install_update_guard_creates_private_lock_and_wrapper(tmp_path: Path):
    home = tmp_path / "profile"
    home.mkdir()
    (home / "config.yaml").write_text(
        yaml.safe_dump(
            {
                "discord": {
                    "require_mention": True,
                    "auto_thread": True,
                    "free_response_auto_thread": True,
                    "free_response_channels": ["CHANNEL_ALPHA"],
                },
                "approvals": {"mode": "smart"},
            }
        )
    )
    lock = tmp_path / "private" / "lock.yaml"
    bin_dir = tmp_path / "bin"
    env = os.environ.copy()
    env.update(
        {
            "HERMES_HOME": str(home),
            "HERMES_DISCORD_CONFIG_LOCK": str(lock),
            "HERMES_DISCORD_BIN_DIR": str(bin_dir),
            "HERMES_DISCORD_ALLOW_TEMP_PACK": "1",
        }
    )
    result = subprocess.run(
        ["bash", str(ROOT / "scripts" / "install-update-guard.sh"), f"default={home}"],
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )
    assert result.returncode == 0, result.stderr
    assert "CHANNEL_ALPHA" not in result.stdout
    assert lock.exists()
    wrapper = bin_dir / "hermes-discord-safe-update"
    assert wrapper.is_symlink()
    assert wrapper.resolve() == ROOT / "scripts" / "hermes-discord-safe-update.sh"


def test_doctor_config_inspection_reports_counts_not_identifiers(tmp_path: Path):
    module = load_script("discord-pack-doctor.py")
    home = tmp_path / "profile"
    home.mkdir()
    (home / "config.yaml").write_text(
        yaml.safe_dump(
            {
                "discord": {
                    "require_mention": True,
                    "auto_thread": True,
                    "free_response_auto_thread": True,
                    "free_response_channels": ["CHANNEL_ALPHA"],
                },
                "approvals": {"mode": "smart"},
            }
        )
    )
    issues, summary = module.inspect_config(home, require_smart=True)
    assert issues == []
    assert summary["free_response_channel_count"] == 1
    assert "CHANNEL_ALPHA" not in repr(summary)


def test_doctor_recognizes_semantically_applied_patches(tmp_path: Path):
    module = load_script("discord-pack-doctor.py")
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "discord_tool.py").write_text(
        "create_channel edit_channel move_channel set_channel_permission "
        "delete_channel_permission delete_channel\n"
    )
    assert module.semantic_patch_present(tmp_path, Path("hermes-discord-admin.patch"))


def test_doctor_recognizes_native_thread_rename_patch(tmp_path: Path):
    module = load_script("discord-pack-doctor.py")
    (tmp_path / "gateway").mkdir()
    (tmp_path / "tests" / "gateway" / "relay").mkdir(parents=True)
    (tmp_path / "gateway" / "run_topics.py").write_text(
        'rename_kwargs = {"only_if_current_name": initial_name}\n'
    )
    (tmp_path / "tests" / "gateway" / "relay" / "test_relay_threads.py").write_text(
        "def test_native_discord_title_rename_uses_native_adapter_signature(): pass\n"
    )
    assert module.semantic_patch_present(
        tmp_path, Path("discord-native-thread-auto-rename.patch")
    )


def test_privacy_scanner_passes_working_tree():
    result = run_script("privacy_scan.py", "--repo", str(ROOT), "--surface", "working")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "findings=0" in result.stdout


def test_capture_records_a_profile_that_leans_on_hermes_defaults(tmp_path: Path):
    home = tmp_path / "profile"
    home.mkdir()
    (home / "config.yaml").write_text(
        "discord:\n  free_response_auto_thread: true\n  free_response_channels: CHANNEL_ALPHA\n"
    )
    output = tmp_path / "lock.yaml"
    result = run_script(
        "capture-discord-config-lock.py", "--profile", f"default={home}", "--output", str(output),
        "--require-ready",
    )
    assert result.returncode == 0, result.stderr
    values = yaml.safe_load(output.read_text())["profiles"]["default"]["values"]
    assert values["discord.require_mention"] is True
    assert values["discord.auto_thread"] is True


def test_capture_takes_an_unfinished_profile_unless_told_to_require_ready(tmp_path: Path):
    home = tmp_path / "profile"
    home.mkdir()
    (home / "config.yaml").write_text("discord:\n  server_actions: create_channel\n")
    output = tmp_path / "lock.yaml"
    args = ("capture-discord-config-lock.py", "--profile", f"default={home}", "--output", str(output))
    strict = run_script(*args, "--require-ready")
    assert strict.returncode != 0
    assert "free_response_auto_thread" in strict.stderr and "free_response_channels" in strict.stderr
    assert not output.exists()
    relaxed = run_script(*args)
    assert relaxed.returncode == 0, relaxed.stderr
    assert "threading_not_ready_fields=free_response_auto_thread,free_response_channels" in relaxed.stdout
    values = yaml.safe_load(output.read_text())["profiles"]["default"]["values"]
    assert values["discord.free_response_auto_thread"] is False


def test_doctor_accepts_hermes_defaults_for_mention_and_thread(tmp_path: Path):
    module = load_script("discord-pack-doctor.py")
    home = tmp_path / "profile"
    home.mkdir()
    (home / "config.yaml").write_text(
        "discord:\n  free_response_auto_thread: true\n  free_response_channels: CHANNEL_ALPHA\n"
    )
    issues, _ = module.inspect_config(home)
    assert issues == []
    (home / "config.yaml").write_text("discord:\n  free_response_channels: CHANNEL_ALPHA\n")
    issues, _ = module.inspect_config(home)
    assert issues == ["free_response_auto_thread"]
