# Agent Handoff: Hermes Discord Admin + Command-Channel Threading

This file is for the AI agent installing or maintaining this pack on a Hermes host.

## Non-negotiable configuration rule

**Behavior settings belong in the target agent's local Hermes config, not in the Hermes Agent source checkout and not in this public repository.**

- Default profile: `~/.hermes/config.yaml`
- Named profile: that profile's own `HERMES_HOME/config.yaml`, commonly `~/.hermes/profiles/<name>/config.yaml`
- Secrets such as `DISCORD_BOT_TOKEN`: the matching local `.env`
- Source patches: the local Hermes checkout, with a preservation/reapply workflow

A Hermes source update replaces or rebases files under `~/.hermes/hermes-agent`. Values edited only in source examples/defaults are not durable operator configuration. Never commit private channel IDs, bot tokens, or a real `config.yaml` to this repo.

## Desired command-channel behavior

A trusted Discord command channel should:

1. accept messages without requiring `@bot`;
2. create a fresh thread for each new top-level request; and
3. continue context when the user replies inside that thread.

The required local config is:

```yaml
discord:
  require_mention: true
  auto_thread: true
  free_response_auto_thread: true
  free_response_channels:
    - 'YOUR_TRUSTED_CHANNEL_ID'

  # Optional hardening for a dedicated command bot.
  allowed_channels:
    - 'YOUR_TRUSTED_CHANNEL_ID'
  bots_require_inline_mention: true

approvals:
  mode: smart

security:
  redact_secrets: true
privacy:
  redact_pii: true
```

Keep IDs quoted so YAML does not coerce Discord snowflakes into numbers.

`approvals.mode: smart` means low-risk actions may be approved automatically
while genuinely risky operations remain owner-gated. It does not grant
Discord permissions and must not be treated as authorization for destructive
work.

Hermes upstream keeps free-response channels inline by default and now supplies the native `free_response_auto_thread` opt-in. The pack no longer ships a threading source patch. Current Hermes is required; old or mixed threading implementations are rejected by the installer. See README migration notes for old configs and installed patches.

The pack also applies `discord-native-thread-auto-rename.patch`, now a test-only
patch: current upstream already supports the native adapter's guarded rename
signature. The regression test verifies that behavior without rewriting it.

## Installation workflow

```bash
PACK="$HOME/.hermes/local-packs/hermes-discord-admin-pack"
HERMES_REPO="$HOME/.hermes/hermes-agent"

# 1. Inspect and preserve local work.
git -C "$HERMES_REPO" status -sb
stamp=$(date +%Y%m%d-%H%M%S)
git -C "$HERMES_REPO" branch "backup/pre-discord-admin-pack-$stamp"

# 2. Apply all source patches. The script preflights every patch first.
#    It then turns on discord.free_response_auto_thread in the local config with
#    `hermes config set` (HERMES_HOME picks the profile; HERMES_DISCORD_SKIP_THREADING=1 skips it)
#    sets approvals.mode to smart the same way (HERMES_DISCORD_SKIP_APPROVALS=1 skips it),
#    and installs the update guard for that profile (HERMES_DISCORD_SKIP_GUARD=1 skips it).
bash "$PACK/scripts/apply-discord-admin-pack.sh" "$HERMES_REPO"

# 3. Write behavior to LOCAL config, not the source tree.
python "$PACK/scripts/configure-discord-threading.py" \
  --hermes-home "$HOME/.hermes" \
  --channel 'YOUR_TRUSTED_CHANNEL_ID' \
  --restrict-to-configured-channels \
  --approvals-mode smart \
  --enable-output-redaction

# Repeat step 3 for every named profile that owns a separate gateway/config.

# 3b. Step 2 already installed the update guard for this profile. Run it again after
# changing the command channels, or for more profiles: it captures only the protected
# Discord/approval values to a private local lock and installs the safe-update wrapper.
bash "$PACK/scripts/install-update-guard.sh" "default=$HOME/.hermes"

# 4. Reinstall and test.
source "$HERMES_REPO/venv/bin/activate"
python -m pip install -e "$HERMES_REPO[dev]"
bash "$HERMES_REPO/scripts/run_tests.sh" \
  "$HERMES_REPO/tests/tools/test_discord_tool.py" \
  "$HERMES_REPO/tests/gateway/test_discord_channel_controls.py" \
  "$HERMES_REPO/tests/gateway/test_discord_free_response.py" \
  "$HERMES_REPO/tests/gateway/relay/test_relay_threads.py" -q

python -m pytest -q "$PACK/tests"

python "$PACK/scripts/discord-pack-doctor.py" \
  --hermes-repo "$HERMES_REPO" \
  --hermes-home "$HOME/.hermes" \
  --require-smart-approvals

# 5. Restart and verify live behavior.
hermes gateway restart
```

## Update rule for every agent

Threading depends on local config and native Hermes support. Admin actions still
depend on this pack's source patch. The config normally survives an update; the
admin patch may not. Do not claim a blind
`hermes update`, raw `git pull`, or replacement checkout is protected.

After installing the guard, use:

```bash
git -C "$PACK" pull --ff-only
hermes-discord-safe-update
```

The wrapper backs up local state, removes pack-owned worktree changes, preserves
unrelated work, runs Hermes's own updater (`hermes update --yes --no-gateway-restart`,
which follows the install's release channel), reapplies the source patches and private
config lock, and verifies. It does not restart the gateway. Never run a plain
`hermes update` on a patched install; the wrapper is the update command.

Before a Hermes update:

1. back up each profile's `config.yaml`, `.env`, and auth files without printing secrets;
2. preserve local source patches or changes;
3. update/reinstall Hermes;
4. reapply this pack's patches if upstream still lacks the features;
5. verify each profile's local `discord` values;
6. restart each affected gateway; and
7. perform a real Discord test from a configured top-level command channel.

The installer captures the currently effective approved fields into
`~/.hermes/local-overrides/discord-admin-config-lock.yaml` by default. It
captures only allowlisted Discord behavior, approval policy, Discord streaming,
and redaction settings; it does not copy model keys, tokens, credentials,
personal paths, or unrelated config. Never commit the
populated lock.

If the source patch is already upstream, `git apply --reverse --check` will identify it as already applied. Do not force a stale patch through conflicts; inspect upstream behavior and update the patch/tests.

## Verification contract

Report only evidence:

- local config path(s) updated (never their secret contents);
- patch status for both remaining patch files;
- focused pytest result;
- gateway restart result; and
- real behavior: one top-level message created a new thread, then one reply continued in that same thread.

Do not report success from configuration inspection alone.

## Bot-loop rule

Keep bot-authored Discord messages disabled by default. Do not use replies or
mentions between auto-replying Hermes profiles as the authoritative handoff
mechanism; Discord reply mentions can create acknowledgement loops. Use a
durable queue, ledger, or task database, with Discord only as a human-visible
notification surface. See `docs/PROTECTED_COMMAND_LANES.md`.

## Public release gate

Before publishing, run `python scripts/privacy_scan.py --surface all` plus an
ignored operator-pattern file. After pushing, fresh-clone the public HTTPS
repository and rerun pack tests, current-upstream compatibility tests, and the
all-surface privacy scan. The scanner must not print matched values.
