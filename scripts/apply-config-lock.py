#!/usr/bin/env python3
"""Reapply a sanitized set of protected Hermes config values after updates."""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))  # pack_yaml lives beside this script
import pack_yaml  # noqa: E402


def load_yaml(path: Path, for_edit: bool = False) -> dict[str, Any]:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    loaded = pack_yaml.load_for_edit(text) if for_edit else pack_yaml.load(text)
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise SystemExit(f"Expected a YAML mapping in {path.name}")
    return loaded


def set_dotted(data: dict[str, Any], dotted: str, value: Any) -> None:
    cur = data
    parts = dotted.split(".")
    if not all(parts):
        raise SystemExit("Config-lock keys must be non-empty dotted paths")
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    # Leave a value that already matches alone, so comments on it survive.
    # (1 == True in Python, so a number is not allowed to stand in for a boolean.)
    key = parts[-1]
    matches = (
        key in cur
        and cur[key] == value
        and isinstance(cur[key], bool) == isinstance(value, bool)
    )
    if not matches:
        cur[key] = value


def atomic_write(path: Path, rendered: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = path.with_name(f"config.yaml.pre-config-lock-{stamp}.bak")
        backup.write_bytes(path.read_bytes())
        backup.chmod(0o600)
    tmp = path.with_suffix(".yaml.tmp")
    tmp.write_text(rendered, encoding="utf-8")
    tmp.chmod(0o600)
    tmp.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", required=True, help="Config-lock YAML; keep real IDs in a local ignored copy")
    parser.add_argument("--profile", action="append", help="Apply only this profile name; repeat as needed")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    lock = load_yaml(Path(args.lock).expanduser())
    profiles = lock.get("profiles")
    if not isinstance(profiles, dict) or not profiles:
        raise SystemExit("Config lock must contain a non-empty profiles: mapping")
    wanted = set(args.profile or [])
    changed = 0
    visited = 0

    for name, spec in profiles.items():
        if wanted and name not in wanted:
            continue
        if not isinstance(spec, dict):
            raise SystemExit(f"Profile {name!r} must be a mapping")
        home_raw = spec.get("home")
        values = spec.get("values")
        if not home_raw or not isinstance(values, dict) or not values:
            raise SystemExit(f"Profile {name!r} requires home and non-empty values")
        visited += 1
        cfg_path = Path(str(home_raw)).expanduser() / "config.yaml"
        cfg = load_yaml(cfg_path, for_edit=True)
        before = pack_yaml.dump_edited(cfg)
        values = dict(values)
        legacy = "discord.auto_thread_free_response"
        native = "discord.free_response_auto_thread"
        if legacy in values:
            # The explicitly captured native setting wins if a lock contains both.
            values.setdefault(native, values.pop(legacy))
        for dotted, value in values.items():
            set_dotted(cfg, str(dotted), value)
        discord = cfg.get("discord")
        if isinstance(discord, dict) and "auto_thread_free_response" in discord:
            if native not in values:
                discord.setdefault("free_response_auto_thread", discord["auto_thread_free_response"])
            discord.pop("auto_thread_free_response")
        after = pack_yaml.dump_edited(cfg)
        if before != after:
            changed += 1
            if not args.dry_run:
                atomic_write(cfg_path, after)
            print(f"profile={name} status={'would-update' if args.dry_run else 'updated'}")
        else:
            print(f"profile={name} status=ok")

    if wanted and visited != len(wanted):
        missing = sorted(wanted - set(profiles))
        raise SystemExit(f"Unknown profile name(s): {', '.join(missing)}")
    print(f"profiles_checked={visited}")
    print(f"profiles_changed={changed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
