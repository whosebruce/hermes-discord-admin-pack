# Hermes Discord Admin Pack

[![Compatibility and privacy](https://github.com/whosebruce/hermes-discord-admin-pack/actions/workflows/compatibility.yml/badge.svg)](https://github.com/whosebruce/hermes-discord-admin-pack/actions/workflows/compatibility.yml)

A sanitized patch and setup pack that adds Discord server-management actions to Hermes Agent, with a safe-update wrapper that reapplies them after Hermes updates.

Current release: **1.4.0**. Command-channel threading now uses native Hermes support, and the old threading source patch has been removed. See [`CHANGELOG.md`](CHANGELOG.md), [`SECURITY.md`](SECURITY.md), and the [MIT license](LICENSE).

This repo contains **no tokens, API keys, Discord IDs, or private config files**. It ships only:

- a patch against Hermes Agent's `tools/discord_tool.py` and its tests
- local configuration helpers for native free-response auto-threading
- a regression-test patch for native Discord thread-title renaming, now supported by upstream
- an install script that confirms native threading support, then preflights and applies both patches to a local Hermes checkout
- an operator guide and local-config helper for configuring another Hermes agent safely
- a non-mutating doctor, generic config-lock helper, and daily current-upstream compatibility CI
- an all-surface privacy scanner that checks the working tree, exact index, and reachable history

> **Agent/operator rule:** Discord behavior settings must live in each target
> agent's local `HERMES_HOME/config.yaml`; editing Hermes source defaults is not
> durable across updates. See [`AGENT_README.md`](AGENT_README.md).

## Everything this pack does, and why

The short version: Hermes can chat in Discord but cannot run a Discord server. This pack
lets it, then puts guardrails around that power and keeps it all working through Hermes
updates.

| # | What | Why | Who does it |
| --- | --- | --- | --- |
| 1 | Admin actions | So Hermes can build and change channels, not only look at them | Installer |
| 2 | A thread per request | So one busy channel doesn't turn into a single tangled stream | Installer |
| 3 | Smart approvals | So you stop clicking Allow on harmless commands | Installer |
| 4 | Update guard | So a Hermes update doesn't quietly undo 1 to 3 | Installer |
| 5 | Command channel | So Hermes knows which channel is your control room | You, one command |
| 6 | Channel lock | So a bot with admin powers only works where you say | You, same command |
| 7 | Key masking | So passwords and keys don't get pasted into chat | You, same command |
| 8 | Health check | So you can tell in one command whether it is all in place | You, any time |
| 9 | Safety net | Backups, a private settings lock, and patches that never half-apply | Built in |

The pictures below are drawn before-and-afters with made-up names, not screenshots of a
real server.

### What the installer does for you

#### 1. Admin actions: Hermes can manage your Discord server

Stock Hermes can look at a server: list channels and roles, read messages, add or remove a
role, open a thread. It cannot build or change channels. The pack patches Hermes's Discord
tool so it can create, edit, move and delete channels and set who can see them.

**Why:** setting up or reorganising a server by hand is slow. Now you ask for it in a
sentence.

<img src="docs/images/admin-actions.png" alt="Before: Hermes says it cannot create channels. After: Hermes creates a private billing channel for the Finance role." width="640">

#### 2. A thread per request

In a free-response channel, Hermes answers right in the channel, so every request and
answer piles into one stream. The installer turns on
`discord.free_response_auto_thread`, so each new request opens its own thread.

**Why:** two people, or two jobs at once, no longer talk over each other, and each job
keeps its own history.

<img src="docs/images/threads.png" alt="Before: two people's requests and the bot's answers mixed in one channel. After: each request has its own thread." width="640">

#### 3. Smart approvals

Hermes flags commands that could do damage on the machine it runs on and waits for you to
click Allow. With approvals on `manual`, that happens for every flagged command, even a
harmless one. The installer sets `approvals.mode` to `smart`: Hermes passes the low-risk
ones itself and still stops to ask on the risky ones.

**Why:** if you have to click Allow all day, you stop reading what you approve. Fewer
prompts means the ones you do see get your attention. Smart is not "off": it gives Hermes
no extra Discord permissions, and never set approvals to `off` on a shared bot.

<img src="docs/images/smart-approvals.png" alt="Before: two approval prompts, one for a harmless command. After: only the risky command asks for approval." width="640">

#### 4. Update guard

A plain `hermes update` replaces the patched file, so the admin actions disappear. The
installer sets up `hermes-discord-safe-update`. It backs up your settings, runs Hermes's
own updater, then puts the admin actions and your Discord settings back. It refuses to
guard a bot whose approvals are not `smart`.

**Why:** without it, the pack works until the next update and then silently stops.

<img src="docs/images/safe-update.png" alt="Before: after a plain update Hermes can no longer create channels. After: the safe update puts the admin actions and settings back." width="640">

### What you set with one command

The installer cannot know your channel, so this part is yours. One command,
`scripts/configure-discord-threading.py`, does all three (the full command is under
[Install](#install-on-another-hermes-agent)).

#### 5. Command channel

`--channel YOUR_CHANNEL_ID` names the channel where Hermes takes requests without being
mentioned. Threads (number 2) happen in this channel.

**Why:** a control room should not need an @mention on every line. Everywhere else,
Hermes still waits to be mentioned.

#### 6. Channel lock

`--restrict-to-configured-channels` makes Hermes answer only in the channels you named.

**Why:** a bot that can delete channels should not take orders from any channel it
happens to sit in.

<img src="docs/images/channel-lock.png" alt="Before: Hermes answers a mention in the lobby channel. After: Hermes does not answer outside the command channel." width="640">

#### 7. Key masking

`--enable-output-redaction` makes sure Hermes masks passwords and keys before they reach
the chat, and hides user IDs and phone numbers from what the model sees.

**Why:** Discord keeps messages. A key pasted into a channel is a key you have to replace.

<img src="docs/images/secret-masking.png" alt="Before: an API key from a file is shown in chat. After: the key is masked." width="640">

### What comes with it

#### 8. Health check

`scripts/discord-pack-doctor.py` tells you whether the patches are on and the settings are
right. It prints counts and states, never your channel IDs, so you can paste its output
when asking for help.

<img src="docs/images/doctor.png" alt="The health check prints that the patch is applied, approvals are smart and the status is ready." width="640">

#### 9. Safety net

| Piece | What it does | Why |
| --- | --- | --- |
| Check before patching | The installer tests every patch first and applies all or none | A half-patched Hermes is worse than an unpatched one |
| Older-version patches | If the current patch does not fit your Hermes, it tries the one made for the release before | The pack keeps working on both the current Hermes and the next |
| Backups | The safe update copies your settings and sign-in files before it touches anything | You can always get back to where you were |
| Private settings lock | Your Discord settings are saved to a file only you can read, and put back after each update | An update cannot quietly change how your bot behaves |
| No restart on its own | Neither script restarts the bot | You look at the result first, then restart |
| No secrets in this repo | No tokens, keys or Discord IDs ship here, and a scanner checks every commit | The repo is public; your details stay on your machine |
| Daily check | An automatic run tests the pack against the newest Hermes every day | You find out the pack needs a refresh before your update does |

Two smaller things, so nothing here is a surprise:

- **Thread names.** Hermes already names threads after the request by itself. The pack
  only adds a test that makes sure it keeps doing so.
- **Optional extra, not installed.** [`extras/camofox-vault-fill/`](extras/camofox-vault-fill/README.md)
  fixes password autofill on the Camofox browser. It has nothing to do with Discord and
  the installer never applies it.

### The exact commands

What each step runs, so you can do or undo any of it by hand:

| Step | What it runs | Skip it with |
| --- | --- | --- |
| Admin actions | `git apply` of the pack's patches on your Hermes checkout | (this is the pack) |
| Threads | `hermes config set discord.free_response_auto_thread true` | `HERMES_DISCORD_SKIP_THREADING=1` |
| Smart approvals | `hermes config set approvals.mode smart` | `HERMES_DISCORD_SKIP_APPROVALS=1` |
| Update guard | `scripts/install-update-guard.sh` | `HERMES_DISCORD_SKIP_GUARD=1` |
| Channel, lock, masking | `scripts/configure-discord-threading.py` | (you run it) |

Restart the gateway afterwards so Hermes loads the changes. The pictures are built from
[`docs/images/src`](docs/images/src).

## What this adds

Native `discord_admin` actions for Hermes:

- `create_channel`: create text, voice, category, announcement/news, forum, stage, or media channels
- `edit_channel`: rename/edit topic/category/slowmode/voice limits/common channel fields
- `move_channel`: reorder/move channels, optionally into a category
- `set_channel_permission`: create/update role/member channel permission overwrites
- `delete_channel_permission`: remove a channel permission overwrite
- `delete_channel`: delete a channel or thread

Existing useful actions remain available:

- `list_guilds`
- `list_channels`
- `channel_info`
- `list_roles`
- `add_role`
- `remove_role`
- `fetch_messages`
- `create_thread`

## Free-response command channels with automatic threads

Hermes normally answers free-response channels inline. For a command-center
workflow where every new top-level request should open a fresh thread, this pack
uses the native opt-in. Put these values in the **local** config for every
gateway/profile that needs the behavior:

```yaml
discord:
  require_mention: true
  auto_thread: true
  free_response_auto_thread: true
  free_response_channels:
    - 'YOUR_TRUSTED_CHANNEL_ID'
```

Threading requires current Hermes with native `free_response_auto_thread` support.
No threading source patch is installed. Never commit real configs or private IDs.

### Upgrading from v1.3.0

Rename `discord.auto_thread_free_response` to `discord.free_response_auto_thread`
in each local config. The configurator writes the native key and removes the old
one. Config-lock capture translates old-only configs; applying an old lock
translates its key without changing the lock file. An explicitly captured native
value wins if both keys exist. Re-capture the lock after migration.

If the old threading source patch is still installed, preserve a source diff and
config backup before removing only that patch. Do not force it onto native Hermes
or discard unrelated edits. The installer refuses old or mixed source trees;
resolve any safe-updater stash conflict before restarting.

Current upstream already handles native Discord semantic renaming correctly.
The rename patch adds only a regression test that verifies the guarded native
adapter signature; it does not rewrite upstream gateway code.

## Smart approvals

Hermes can use risk-aware command approvals:

```yaml
approvals:
  mode: smart
```

`smart` allows low-risk commands to proceed automatically while genuinely
risky actions remain owner-gated. It does not grant Discord permissions and
does not remove the requirement for clear owner intent before destructive
actions. Never use `approvals.mode: off` on a shared or internet-facing
gateway.

See [`docs/PROTECTED_COMMAND_LANES.md`](docs/PROTECTED_COMMAND_LANES.md) for
the complete private-lane, least-privilege, smart-approval, and multi-bot
loop-safety pattern.

## Safety model

This pack intentionally does **not** include credentials.

Read [`SECURITY.md`](SECURITY.md) before granting server-management permissions.

Each Hermes agent must have its own local `.env` with a Discord bot token:

```bash
DISCORD_BOT_TOKEN=REDACTED_PUT_TOKEN_IN_LOCAL_ENV_ONLY
```

Do not commit `.env`, `config.yaml`, bot tokens, OpenClaw config, session logs, or credential files.

Recommended Discord bot permissions:

- View Channels
- Send Messages
- Read Message History
- Manage Channels
- Manage Messages
- Create Public Threads
- Manage Roles, only if role/permission actions are needed

For a trusted private command-center bot, `Administrator` is simpler but less safe.

## Install on another Hermes agent

On the target machine. The pack's helper scripts run on the Hermes venv's own Python and read
YAML with whichever library it has (ruamel.yaml on current Hermes, PyYAML on older ones), so
there is nothing extra to install.

```bash
cd ~/.hermes/hermes-agent

git status -sb
# Optional but recommended: make a safety branch before patching
stamp=$(date +%Y%m%d-%H%M%S)
git branch "backup/pre-discord-admin-pack-$stamp"

# Keep the pack outside the Hermes source checkout so update tooling survives.
PACK="$HOME/.hermes/local-packs/hermes-discord-admin-pack"
mkdir -p "$(dirname "$PACK")"
if [[ -d "$PACK/.git" ]]; then
  git -C "$PACK" pull --ff-only
else
  git clone https://github.com/whosebruce/hermes-discord-admin-pack.git "$PACK"
fi

# Apply both remaining patches. This also turns on discord.free_response_auto_thread
# (HERMES_DISCORD_SKIP_THREADING=1 skips that) and sets approvals.mode to smart
# (HERMES_DISCORD_SKIP_APPROVALS=1 skips that) in the local config, then installs the
# update guard for this profile (HERMES_DISCORD_SKIP_GUARD=1 skips that).
bash "$PACK/scripts/apply-discord-admin-pack.sh" ~/.hermes/hermes-agent

# Persist command-channel behavior in LOCAL config (repeat --channel as needed)
python "$PACK/scripts/configure-discord-threading.py" \
  --hermes-home ~/.hermes \
  --channel 'YOUR_TRUSTED_CHANNEL_ID' \
  --restrict-to-configured-channels \
  --approvals-mode smart \
  --enable-output-redaction

# The installer already set up the update guard for this profile. Run it again by hand
# after changing the command channels, or to cover more profiles (add NAME=HERMES_HOME
# arguments): it captures only Discord + approvals values into a private local lock and
# installs the safe-update wrapper.
bash "$PACK/scripts/install-update-guard.sh" "default=$HOME/.hermes"

# Run focused tests. Current Hermes keeps its test tools in a
# [dependency-groups] dev table, which needs pip 25.1 or newer.
source venv/bin/activate   # or .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e . --group dev
# Older Hermes checkouts without that table: python -m pip install -e ".[dev]"
bash scripts/run_tests.sh \
  tests/tools/test_discord_tool.py \
  tests/gateway/test_discord_channel_controls.py \
  tests/gateway/test_discord_free_response.py \
  tests/gateway/relay/test_relay_threads.py -q

# Run pack-local helper tests and the identifier-safe readiness doctor
python -m pytest -q "$PACK/tests"
python "$PACK/scripts/discord-pack-doctor.py" \
  --hermes-repo ~/.hermes/hermes-agent \
  --hermes-home ~/.hermes \
  --require-smart-approvals

# Enable toolsets if needed
hermes tools enable discord
hermes tools enable discord_admin

# Restart gateway so the live tool schema reloads
hermes gateway restart
# or, if installed as a user systemd service:
systemctl --user restart hermes-gateway.service
```

Test counts change as Hermes evolves; require a zero exit code rather than a
hard-coded pass count.

The repository's scheduled GitHub Actions workflow repeats this process twice:
against the newest Hermes Agent release tag (must pass; this is what installs run)
and against upstream `main` (an early warning that the patch needs a refresh before
the next release; it never fails the run). Compatibility evidence is tied to each
workflow run rather than a stale hard-coded upstream revision or test count.

When upstream moves on, `patches/hermes-discord-admin.patch` is refreshed for the
newest Hermes and the previous version is kept as
`patches/compat/hermes-discord-admin.<hermes-release>.patch`. The installer tries the
current patch first, then the compat variants, and applies the first one that fits,
so a pack checkout works on both the current release and the next one.

## Surviving Hermes updates

The installed behavior has two layers:

1. `config.yaml` stores the trusted lane IDs and `free_response_auto_thread`.
2. Current Hermes owns native threading; this pack still patches admin actions.

The threading config normally survives a source update, but the admin patch may not.
Therefore a blind `hermes update`, raw `git pull`, or replacement checkout is
**not** claimed to preserve the complete behavior automatically. The installer sets
up the update guard; use its wrapper instead:

```bash
git -C ~/.hermes/local-packs/hermes-discord-admin-pack pull --ff-only
hermes-discord-safe-update
```

The wrapper backs up default/profile config and auth files, temporarily removes
pack-owned source changes, preserves unrelated local work in a stash, then runs
Hermes's own updater (`hermes update --yes --no-gateway-restart`). That updater
follows the install's release channel, installs from Hermes's lockfile and migrates
the config. The wrapper then reapplies both remaining patches and the private config
lock, checks that the patched tool compiles, and runs the doctor. It deliberately
does not restart the gateway after a failed or unreviewed update. If Hermes's
updater fails, the patches and local work are put back as they were.

Switches, all optional environment variables:

- `HERMES_DISCORD_UPDATE_CHANNEL=stable|main|...` updates to that channel for this run.
- `HERMES_DISCORD_RUN_UPSTREAM_TESTS=1` also runs Hermes's Discord tests. Hermes's test
  runner builds its own test environment (about 1 GB), so this is off by default; the
  pack's daily CI runs those tests against every Hermes release.
- The guard and the doctor refuse a profile unless `approvals.mode` is `smart`. The
  installer sets that for you; by hand it is `hermes config set approvals.mode smart`.
  `HERMES_DISCORD_REQUIRE_SMART_APPROVALS=0` lifts that rule.

For values that must survive every update, copy
[`examples/config-lock.yaml.example`](examples/config-lock.yaml.example) to an
ignored local path, replace placeholders locally, and run:

```bash
python scripts/apply-config-lock.py --lock /path/to/local-config-lock.yaml
python scripts/discord-pack-doctor.py \
  --hermes-repo ~/.hermes/hermes-agent \
  --hermes-home ~/.hermes \
  --require-smart-approvals
```

The capture and apply helpers report profile names and counts only; they never
print protected channel IDs or captured values. The capture allowlist includes
Discord behavior, approval policy, Discord streaming, and the secret/PII
redaction booleans; it excludes model credentials, provider keys, tokens,
personal paths, and unrelated config. See the
[portable local configuration matrix](docs/PORTABLE_LOCAL_CONFIG.md) for the
public/private boundary. Full agent instructions are in
[`AGENT_README.md`](AGENT_README.md).

## Configure the Discord bot

1. Create or reuse a Discord application/bot in the Discord Developer Portal.
2. Enable required privileged intents if needed:
   - Message Content Intent for reading message text broadly.
   - Server Members Intent for member lookup/search.
3. Invite the bot to the server with appropriate permissions.
4. On the Hermes host, put the bot token in the local Hermes env file only:

```bash
hermes config env-path
# edit that file locally, never commit it
```

Example local-only env entry:

```bash
DISCORD_BOT_TOKEN=your_local_token_here
```

5. Restart the Hermes gateway.

## Usage examples

Create a text channel:

```json
{
  "action": "create_channel",
  "guild_id": "DISCORD_GUILD_ID",
  "name": "experiments-2",
  "channel_type": "text",
  "parent_id": "OPTIONAL_CATEGORY_ID",
  "topic": "Testing area"
}
```

Create a voice channel:

```json
{
  "action": "create_channel",
  "guild_id": "DISCORD_GUILD_ID",
  "name": "War Room",
  "channel_type": "voice",
  "parent_id": "OPTIONAL_CATEGORY_ID",
  "bitrate": 64000,
  "user_limit": 5
}
```

Move a channel:

```json
{
  "action": "move_channel",
  "guild_id": "DISCORD_GUILD_ID",
  "channel_id": "CHANNEL_ID",
  "position": 5,
  "parent_id": "OPTIONAL_CATEGORY_ID",
  "lock_permissions": true
}
```

Rename/edit a channel:

```json
{
  "action": "edit_channel",
  "channel_id": "CHANNEL_ID",
  "name": "resources",
  "topic": "Curated links and documents"
}
```

Set a channel permission overwrite:

```json
{
  "action": "set_channel_permission",
  "channel_id": "CHANNEL_ID",
  "overwrite_id": "ROLE_OR_USER_ID",
  "overwrite_type": "role",
  "allow": "1024",
  "deny": "0"
}
```

Delete a channel permission overwrite:

```json
{
  "action": "delete_channel_permission",
  "channel_id": "CHANNEL_ID",
  "overwrite_id": "ROLE_OR_USER_ID"
}
```

Delete a channel:

```json
{
  "action": "delete_channel",
  "channel_id": "CHANNEL_ID"
}
```

For destructive actions like `delete_channel`, require explicit user confirmation before calling the tool.

## Privacy gate before pushing changes

Run this from this pack repo before pushing:

```bash
git status -sb
python scripts/privacy_scan.py --surface all
```

Add operator-specific names, IDs, paths, domains, and labels to the ignored
`.privacy-patterns.local` file, then run:

```bash
python scripts/privacy_scan.py --surface all \
  --patterns-file .privacy-patterns.local
```

The scanner reports where a finding occurred without printing the matched
private value. After pushing, fresh-clone the public HTTPS repository and run
the tests and scanner again.

## Optional extras

These are standalone Hermes fixes that aren't about Discord. The installer and
safe updater never apply them; each one has its own README with apply and
revert steps.

- [`extras/camofox-vault-fill/`](extras/camofox-vault-fill/README.md): makes
  Hermes Vault autofill (`browser_vault_fill`) work on the Camofox browser
  backend. Without it, fills fail with `origin_mismatch` on
  `chrome://new-tab-page`.

## Status

This is a bridge pack for Hermes operators. Long term, the better home for these actions is an upstream Hermes Agent PR or a maintained fork/branch.

MIT licensed. Maintained by Jonathan Bruce ([@whosebruce](https://github.com/whosebruce)).
