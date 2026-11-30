# Changelog

## Unreleased

- Update guard works on current Hermes again. `hermes-discord-safe-update` now hands the
  update itself to Hermes's own updater (`hermes update --yes --no-gateway-restart`) instead
  of `git pull origin main` plus `pip install -e ".[dev]"`. The old steps moved a release
  install onto unreleased `main`, and pip cannot install current Hermes at all (the uv-only
  Pillow override), so the wrapper stopped before it reapplied the config lock.
  `HERMES_DISCORD_UPDATE_CHANNEL` picks a channel for one run. If Hermes's updater fails,
  the patches and local work are put back.
- Installer: set `approvals.mode` to `smart` with `hermes config set`, so low-risk commands
  stop waiting for a click while risky ones still ask. It warns plainly if it cannot.
  `HERMES_DISCORD_SKIP_APPROVALS=1` leaves the mode alone.
- Installer: set up the update guard for the profile at the end, unless a lock already
  exists (`HERMES_DISCORD_SKIP_GUARD=1` skips it). If it cannot, it says plainly that the
  guard is not installed. Before, the guard was a separate step that was easy to miss, and a
  plain `hermes update` then dropped the admin actions.
- Guard no longer refuses a profile that leans on Hermes's defaults: `require_mention` and
  `auto_thread` default to what the pack needs, so they need not be written out. The lock
  records the values in effect. A profile with threading not fully on is captured as it is
  and reported (`--require-ready` refuses it). Smart approvals are still required: the guard
  refuses a profile whose `approvals.mode` is not `smart` and prints the command that turns
  it on. `HERMES_DISCORD_REQUIRE_SMART_APPROVALS=0` lifts that rule.
- Helper scripts run on the Hermes venv's Python and read YAML with ruamel.yaml when it is
  there (PyYAML otherwise), so current Hermes needs no extra `pip install pyyaml`. With
  ruamel, reapplying the lock and the configure step keep the comments in `config.yaml`.
- The wrapper follows its own symlink back to the pack, so `hermes-discord-safe-update`
  works from `~/.local/bin` without `HERMES_DISCORD_PACK_HOME`.
- Upstream Discord tests in the wrapper are opt-in (`HERMES_DISCORD_RUN_UPSTREAM_TESTS=1`):
  Hermes's test runner now builds its own test environment of about 1 GB. The wrapper always
  compiles the patched tool and runs the doctor.
- Installer: turn on `discord.free_response_auto_thread` in the local config after patching, with
  Hermes's own `hermes config set` (it keeps the file's comments and follows `HERMES_HOME`).
  Before, only the separate configure step turned it on, so an install that stopped after the
  patches left free-response channels answering inline. If the `hermes` command is missing or
  fails, the installer now says plainly that threading is not on and prints the command.
  `HERMES_DISCORD_SKIP_THREADING=1` leaves the config alone; the compatibility check sets it.
- Compatibility CI: install Hermes from its own `uv.lock` with `uv sync --frozen` when the revision
  ships one, instead of `pip install -e`. Since late October Hermes settles a Pillow pin conflict
  (Pillow 13 vs browser-harness's `pillow==12.3.0`) with a uv-only override that pip can't read, so
  both jobs failed at "Install test dependencies" from 2026-10-28 and never reached the tests.
  Revisions without a lockfile keep the pip path. Checked against v0.23.2: both patches apply and
  the four upstream Discord test files pass.
- Refresh the admin-action patch for current Hermes `main` (2026-10-13): upstream's linter and
  import-path cleanups moved its context, so the daily check had failed since 2026-10-08. The
  added and removed lines are unchanged.
- Keep the previous patch as `patches/compat/hermes-discord-admin.v2026.9.24.patch` for the
  current release (v2026.9.24). The installer and safe updater pick the first variant that fits.
- Compatibility CI now tests the newest Hermes release tag (required) and `main` (early warning,
  non-blocking) instead of `main` alone.
- Installer: fix "unbound variable" on macOS bash 3.2 when every patch is already applied.
- Add optional `extras/camofox-vault-fill/`, a Hermes patch that makes vault autofill work on the Camofox browser backend. The installer and safe updater do not apply it.

## 1.4.0

- Remove the obsolete free-response threading patch now that Hermes implements it natively.
- Use `discord.free_response_auto_thread` in setup, examples, doctor, and config locks.
- Translate legacy config-lock keys and remove the retired key from applied configs.
- Refuse installation on Hermes without native threading or with the retired patch still present.
- Keep the admin-action patch and native-title regression patch; add native threading tests to compatibility and update checks.
- Older Hermes versions without native support must remain on a compatible older pack release.

## 1.3.0 — 2026-09-13

- Rebase admin actions onto the current manifest-driven Discord dispatcher; preserve profile-scoped tokens and action allowlists.
- Refresh command-channel threading against current config defaults and the per-profile YAML bridge.
- Keep native semantic renaming upstream-owned; ship its regression test without an obsolete gateway source hunk.
- Use the canonical isolated upstream test runner, install its development dependencies, and reuse the idempotent installer in compatibility CI.
- Run privacy checks even when compatibility fails. Update doctor paths for decomposed upstream modules.
- Accept numeric zero for channel positions. Migration errors stop the safe updater before completion.

### Compatibility evidence

- Tested against Hermes Agent `e21a6fb159a0cf5a5f0c7cf6ee475668d8845b5e`.
- Focused current-upstream suite: 83 passed.
- Pack and installer suite: 10 passed.
- Safe-update lifecycle completed without restarting a gateway.
- Working-tree, index, history, and fresh-clone privacy scans reported zero findings.


All notable public changes are recorded here. Real server IDs, profile names, credentials, and operator-specific paths are never included.

## 1.2.0 — 2026-08-14

### Added

- Native Discord semantic thread-title auto-rename compatibility.
- Safe output-redaction configuration for local Hermes profiles.

### Changed

- Refreshed the Discord administration and free-response auto-thread patches against current Hermes Agent.
- Expanded the private config-lock allowlist to preserve reusable Discord, approval, streaming, and redaction behavior while excluding credentials, personal paths, model/provider settings, and unrelated config.
- Extended current-upstream, privacy, and fresh-clone verification to all three patches.

## 1.1.1 — 2026-07-19

### Added

- Persistent-pack installation under the operator's Hermes home.
- A privacy-minimized config-lock capture helper that stores only approved Discord and approval settings.
- `hermes-discord-safe-update`, which backs up local state, preserves unrelated work, updates Hermes, reapplies the pack and config lock, reinstalls, and verifies before any gateway restart.

### Clarified

- The pack reproduces the protected top-level-message → fresh-thread behavior.
- Local config alone survives ordinary source updates, but the source patch is only update-safe when the installed wrapper or an equivalent preservation workflow is used. A blind raw update is not claimed as protected.

## 1.1.0 — 2026-07-19

### Added

- Daily and push-triggered compatibility CI against current Hermes Agent `main`.
- `discord-pack-doctor.py` for identifier-safe patch and profile readiness checks.
- A generic local config-lock reapply helper and sanitized template.
- Optional `approvals.mode: smart` configuration for low-risk automatic approval with risky actions still gated.
- Protected command-lane and multi-bot loop-safety guidance.
- Working-tree, exact-index, and reachable-history privacy scanning.
- Public security policy and MIT license.
- Unit tests for the configuration, config-lock, doctor, and privacy helpers.

### Changed

- The command-lane configurator no longer prints configured channel IDs.
- Installation examples use local smart approvals and an optional channel allowlist.
- Update guidance now includes a non-mutating doctor and config-lock reapplication.

### Compatibility evidence

- Tested against Hermes Agent `9823f15f6` on 2026-07-19.
- Both patches applied cleanly.
- Focused upstream suite: 126 passed; two dependency deprecation warnings.

## 1.0.0 — 2026-07-12

- Initial sanitized Discord administration patch.
- Free-response command-channel auto-thread opt-in.
- Local configuration helper and agent handoff documentation.
