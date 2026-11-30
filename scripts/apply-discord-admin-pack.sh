#!/usr/bin/env bash
set -euo pipefail

TARGET_REPO="${1:-$HOME/.hermes/hermes-agent}"
PACK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PATCH_FILES=(
  "$PACK_DIR/patches/hermes-discord-admin.patch"
  "$PACK_DIR/patches/discord-native-thread-auto-rename.patch"
)

if [[ ! -d "$TARGET_REPO/.git" ]]; then
  echo "Target is not a git repo: $TARGET_REPO" >&2
  exit 1
fi

for patch_file in "${PATCH_FILES[@]}"; do
  if [[ ! -f "$patch_file" ]]; then
    echo "Patch not found: $patch_file" >&2
    exit 1
  fi
done

TARGET_REPO="$(cd "$TARGET_REPO" && pwd)"
cd "$TARGET_REPO"

echo "Target: $TARGET_REPO"
echo "Current status:"
git status -sb

# shellcheck source=scripts/_pack_python.sh
source "$PACK_DIR/scripts/_pack_python.sh"
PY="$(pack_python "$TARGET_REPO")"
"$PY" "$PACK_DIR/scripts/check-native-threading.py" "$TARGET_REPO"

# Each patch may have older variants in patches/compat/<name>.<hermes-release>.patch for
# Hermes releases that predate the current patch. The current patch is tried first.
patch_candidates() {
  local patch_file="$1" stem
  stem="$(basename "$patch_file" .patch)"
  printf '%s\n' "$patch_file"
  for variant in "$PACK_DIR/patches/compat/$stem".*.patch; do
    [[ -f "$variant" ]] && printf '%s\n' "$variant"
  done
  return 0
}

declare -a pending=()
echo
echo "Preflighting patches..."
for patch_file in "${PATCH_FILES[@]}"; do
  patch_name="$(basename "$patch_file")"
  chosen=""
  applied=""
  while IFS= read -r candidate; do
    if git apply --reverse --check "$candidate" 2>/dev/null; then
      applied="$candidate"
      break
    fi
    if [[ -z "$chosen" ]] && git apply --check "$candidate" 2>/dev/null; then
      chosen="$candidate"
    fi
  done < <(patch_candidates "$patch_file")
  if [[ -n "$applied" ]]; then
    echo "  already applied: $patch_name ($(basename "$applied"))"
  elif [[ -n "$chosen" ]]; then
    echo "  pending: $patch_name ($(basename "$chosen"))"
    pending+=("$chosen")
  else
    echo "  incompatible: $patch_name" >&2
    echo "No patches were applied. Update the patch for this Hermes revision; do not force it." >&2
    exit 1
  fi
done

# ${arr[@]+...}: macOS bash 3.2 treats an empty array as unset under set -u.
for patch_file in ${pending[@]+"${pending[@]}"}; do
  echo "Applying $(basename "$patch_file")..."
  git apply "$patch_file"
done

# Hermes answers free-response channels inline unless discord.free_response_auto_thread is
# on, and it ships off. Turn it on in the LOCAL config with Hermes's own "config set", which
# keeps the file's comments. It follows HERMES_HOME, so repeat per profile.
# HERMES_DISCORD_SKIP_THREADING=1 leaves the config alone.
echo
if [[ "${HERMES_DISCORD_SKIP_THREADING:-0}" == "1" ]]; then
  echo "threading_enabled=skipped"
elif command -v hermes >/dev/null 2>&1 \
  && hermes config set discord.free_response_auto_thread true >/dev/null; then
  echo "threading_enabled=true"
  echo "Free-response channels now open a thread per request. Restart the gateway to load it."
else
  echo "threading_enabled=false" >&2
  echo "WARNING: threading is NOT on. Free-response channels will answer inline until you run:" >&2
  echo "  hermes config set discord.free_response_auto_thread true" >&2
fi

# With approvals.mode manual, the owner has to click Allow on every flagged command. Smart
# lets Hermes pass the low-risk ones by itself and still stops to ask on the risky ones.
# The update guard below requires it. HERMES_DISCORD_SKIP_APPROVALS=1 leaves the mode alone.
echo
if [[ "${HERMES_DISCORD_SKIP_APPROVALS:-0}" == "1" ]]; then
  echo "smart_approvals_enabled=skipped"
elif command -v hermes >/dev/null 2>&1 \
  && hermes config set approvals.mode smart >/dev/null; then
  echo "smart_approvals_enabled=true"
  echo "Low-risk commands no longer wait for a click; risky ones still ask. Restart the gateway to load it."
else
  echo "smart_approvals_enabled=false" >&2
  echo "WARNING: smart approvals are NOT on. Every flagged command will wait for a click until you run:" >&2
  echo "  hermes config set approvals.mode smart" >&2
fi

# A plain `hermes update` drops the admin patch. The update guard saves this profile's
# Discord settings to a private lock and installs `hermes-discord-safe-update`, which
# updates Hermes and puts the patch and those settings back. An existing lock is kept:
# it holds what the operator chose. HERMES_DISCORD_SKIP_GUARD=1 skips this.
GUARD_HOME="${HERMES_HOME:-$HOME/.hermes}"
GUARD_LOCK="${HERMES_DISCORD_CONFIG_LOCK:-$GUARD_HOME/local-overrides/discord-admin-config-lock.yaml}"
echo
if [[ "${HERMES_DISCORD_SKIP_GUARD:-0}" == "1" ]]; then
  echo "update_guard=skipped"
elif [[ -f "$GUARD_LOCK" ]]; then
  echo "update_guard=already_installed"
elif HERMES_REPO="$TARGET_REPO" bash "$PACK_DIR/scripts/install-update-guard.sh" "default=$GUARD_HOME"; then
  echo "update_guard=installed"
  echo "Update Hermes with hermes-discord-safe-update from now on, not a plain 'hermes update'."
else
  echo "update_guard=not_installed" >&2
  echo "WARNING: the update guard is NOT installed. A plain 'hermes update' will drop the admin actions." >&2
  echo "  Fix what it reported above, then run: bash '$PACK_DIR/scripts/install-update-guard.sh' 'default=$GUARD_HOME'" >&2
fi

echo
echo "Patch state ready. Configure command channels in the LOCAL HERMES_HOME/config.yaml:"
echo "  '$PY' '$PACK_DIR/scripts/configure-discord-threading.py' --channel 'YOUR_CHANNEL_ID' --restrict-to-configured-channels --approvals-mode smart --enable-output-redaction"
echo "Then run tests with:"
echo "  bash scripts/run_tests.sh tests/tools/test_discord_tool.py tests/gateway/test_discord_channel_controls.py tests/gateway/test_discord_free_response.py tests/gateway/relay/test_relay_threads.py -q"
echo "Then run the identifier-safe readiness doctor:"
echo "  '$PY' '$PACK_DIR/scripts/discord-pack-doctor.py' --hermes-repo '$TARGET_REPO' --require-smart-approvals"
