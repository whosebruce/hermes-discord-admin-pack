#!/usr/bin/env bash
set -euo pipefail

HERMES_HOME_DIR="${HERMES_HOME:-$HOME/.hermes}"
HERMES_REPO="${HERMES_REPO:-$HERMES_HOME_DIR/hermes-agent}"
# The guard installs this script as a symlink in ~/.local/bin; follow it back to the pack.
SELF="${BASH_SOURCE[0]}"
while [[ -L "$SELF" ]]; do
  link="$(readlink "$SELF")"
  [[ "$link" == /* ]] && SELF="$link" || SELF="$(dirname "$SELF")/$link"
done
PACK_DIR="${HERMES_DISCORD_PACK_HOME:-$(cd "$(dirname "$SELF")/.." && pwd)}"
CONFIG_LOCK="${HERMES_DISCORD_CONFIG_LOCK:-$HERMES_HOME_DIR/local-overrides/discord-admin-config-lock.yaml}"
STAMP="$(date +%Y%m%d-%H%M%S)"
# shellcheck source=scripts/_pack_python.sh
source "$PACK_DIR/scripts/_pack_python.sh"
BACKUP_DIR="$HERMES_HOME_DIR/backups/discord-safe-update-$STAMP"

[[ -d "$HERMES_REPO/.git" ]] || { echo "error=hermes_repo_missing" >&2; exit 2; }
for required_patch in \
  hermes-discord-admin.patch \
  discord-native-thread-auto-rename.patch; do
  [[ -f "$PACK_DIR/patches/$required_patch" ]] \
    || { echo "error=persistent_pack_missing patch=$required_patch" >&2; exit 2; }
done
[[ -f "$CONFIG_LOCK" ]] || { echo "error=config_lock_missing" >&2; exit 2; }
command -v hermes >/dev/null 2>&1 || { echo "error=hermes_command_missing" >&2; exit 2; }
# Hermes's own updater does the update: it knows this install's release channel, installs
# from Hermes's lockfile and migrates the config. --no-gateway-restart keeps this wrapper's
# promise that nothing restarts until the checks below have been read.
update_help="$(hermes update --help 2>/dev/null || true)"
[[ "$update_help" == *"--no-gateway-restart"* ]] \
  || { echo "error=hermes_update_too_old" >&2; echo "This Hermes has no 'update --no-gateway-restart'; update it once by hand first." >&2; exit 2; }

mkdir -p "$BACKUP_DIR"
for file in config.yaml .env auth.json channel_directory.json webhook_subscriptions.json; do
  [[ -e "$HERMES_HOME_DIR/$file" ]] && cp -a "$HERMES_HOME_DIR/$file" "$BACKUP_DIR/$file"
done
if [[ -d "$HERMES_HOME_DIR/profiles" ]]; then
  mkdir -p "$BACKUP_DIR/profiles"
  while IFS= read -r -d '' file; do
    relative="${file#$HERMES_HOME_DIR/}"
    mkdir -p "$BACKUP_DIR/$(dirname "$relative")"
    cp -a "$file" "$BACKUP_DIR/$relative"
  done < <(find "$HERMES_HOME_DIR/profiles" -maxdepth 2 \
    \( -name config.yaml -o -name .env -o -name auth.json \) -print0)
fi

echo "backup_created=true"
cd "$HERMES_REPO"
git config rerere.enabled true
git config rerere.autoupdate true
git status -sb > "$BACKUP_DIR/git-status-before.txt"
git diff > "$BACKUP_DIR/worktree-before.patch" || true
git diff --staged > "$BACKUP_DIR/index-before.patch" || true

head_has_semantic_patch() {
  local patch_name="$1"
  local text=""
  case "$patch_name" in
    hermes-discord-admin.patch)
      text="$(git show HEAD:tools/discord_tool.py 2>/dev/null || true)"
      [[ "$text" == *"set_channel_permission"* && "$text" == *"move_channel"* ]]
      ;;
    discord-native-thread-auto-rename.patch)
      text="$(git show HEAD:tests/gateway/relay/test_relay_threads.py 2>/dev/null || true)"
      [[ "$text" == *"test_native_discord_title_rename_uses_native_adapter_signature"* ]]
      ;;
    *) return 1 ;;
  esac
}

for patch in "$PACK_DIR"/patches/*.patch "$PACK_DIR"/patches/compat/*.patch; do
  [[ -f "$patch" ]] || continue
  # compat/<name>.<hermes-release>.patch is a variant of <name>.patch
  patch_name="$(basename "$patch")"
  [[ "$patch" == */compat/* ]] && patch_name="${patch_name%%.v[0-9]*}.patch"
  if ! head_has_semantic_patch "$patch_name" \
    && git apply --reverse --check "$patch" >/dev/null 2>&1; then
    git apply --reverse "$patch"
    echo "temporarily_removed_patch=$(basename "$patch")"
  fi
done

stashed=0
if [[ -n "$(git status --porcelain)" ]]; then
  git branch "backup/pre-discord-safe-update-$STAMP" >/dev/null 2>&1 || true
  git stash push -u -m "pre-discord-safe-update-$STAMP"
  stashed=1
fi

restore_local_work() {
  if [[ "$stashed" == "1" ]]; then
    if ! git stash pop; then
      echo "error=stash_conflict" >&2
      echo "Resolve the preserved local changes before restarting the gateway." >&2
      echo "backup_available=true" >&2
      exit 3
    fi
  fi
}

# Runs with the pack's patches off and other local work stashed, so the tree is clean.
update_args=(update --yes --no-gateway-restart)
if [[ -n "${HERMES_DISCORD_UPDATE_CHANNEL:-}" ]]; then
  update_args+=(--channel "$HERMES_DISCORD_UPDATE_CHANNEL")
fi
before_sha="$(git rev-parse HEAD)"
if ! hermes "${update_args[@]}" </dev/null; then
  echo "error=hermes_update_failed" >&2
  # Put the admin actions and local work back so the running bot keeps what it had.
  restore_local_work
  HERMES_DISCORD_SKIP_GUARD=1 HERMES_DISCORD_SKIP_THREADING=1 HERMES_DISCORD_SKIP_APPROVALS=1 \
    bash "$PACK_DIR/scripts/apply-discord-admin-pack.sh" "$HERMES_REPO" \
    || echo "error=patches_not_restored" >&2
  echo "backup_available=true" >&2
  exit 4
fi
echo "hermes_before=$before_sha"
echo "hermes_after=$(git rev-parse HEAD)"

restore_local_work

# Patches only. The lock, applied next, is the authority on settings: it was captured when
# the guard was installed, and capturing again here would save whatever the update just did
# to the config instead of what the operator chose.
HERMES_DISCORD_SKIP_GUARD=1 HERMES_DISCORD_SKIP_THREADING=1 HERMES_DISCORD_SKIP_APPROVALS=1 \
  bash "$PACK_DIR/scripts/apply-discord-admin-pack.sh" "$HERMES_REPO"

PY="$(pack_python "$HERMES_REPO")"
"$PY" "$PACK_DIR/scripts/apply-config-lock.py" --lock "$CONFIG_LOCK"
"$PY" -m py_compile tools/discord_tool.py
echo "patched_tool_compiles=true"

# Hermes's test runner now builds its own test environment (about 1 GB), so the upstream
# tests are opt-in here. The pack's daily CI runs them against every Hermes release.
if [[ "${HERMES_DISCORD_RUN_UPSTREAM_TESTS:-0}" == "1" ]]; then
  bash scripts/run_tests.sh \
    tests/tools/test_discord_tool.py \
    tests/gateway/test_discord_channel_controls.py \
    tests/gateway/test_discord_free_response.py \
    tests/gateway/relay/test_relay_threads.py -q
  echo "upstream_tests=passed"
else
  echo "upstream_tests=skipped (set HERMES_DISCORD_RUN_UPSTREAM_TESTS=1 to run them)"
fi

doctor_args=(--hermes-repo "$HERMES_REPO" --hermes-home "$HERMES_HOME_DIR")
if [[ "${HERMES_DISCORD_REQUIRE_SMART_APPROVALS:-1}" != "0" ]]; then
  doctor_args+=(--require-smart-approvals)
fi
"$PY" "$PACK_DIR/scripts/discord-pack-doctor.py" "${doctor_args[@]}"

git status -sb > "$BACKUP_DIR/git-status-after.txt"
echo "safe_update_complete=true"
echo "gateway_restarted=false"
echo "Restart only after reviewing the successful checks above."
