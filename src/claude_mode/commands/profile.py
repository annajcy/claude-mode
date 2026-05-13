from __future__ import annotations

import stat
import sys

from claude_mode.config import (
    SETTINGS_PATH, PROFILES_PATH,
    load_json, write_json, redact, confirm_clear,
)
from claude_mode.profile import (
    ensure_profiles, build_profile_from_args, matching_profile, normalize_profile,
)


def command_add(args) -> int:
    data = ensure_profiles()
    existing = args.name in data["profiles"]
    if existing:
        if not confirm_clear(args.force, f"profile \"{args.name}\" will be overwritten"):
            print("Cancelled.")
            return 0
    data["profiles"][args.name] = build_profile_from_args(args)
    write_json(PROFILES_PATH, data, stat.S_IRUSR | stat.S_IWUSR)
    print(f"Saved API profile: {args.name}")
    print(f"Base URL: {args.base_url}")
    print(f"Model: {args.model}")
    print(f"Token: {redact(args.token)}")

    if existing:
        settings = load_json(SETTINGS_PATH, {})
        env = settings.get("env", {})
        active_name = matching_profile(env.get("ANTHROPIC_BASE_URL"), env.get("ANTHROPIC_MODEL"))
        if active_name == args.name:
            env.update(normalize_profile(data["profiles"][args.name]))
            settings["env"] = env
            settings["effortLevel"] = data["profiles"][args.name].get("effort", "max")
            write_json(SETTINGS_PATH, settings)
            print("(active profile synced to settings.json)")
    return 0


def command_remove(args) -> int:
    data = ensure_profiles()
    profiles = data["profiles"]

    if args.name not in profiles:
        print(f"No such profile: {args.name}", file=sys.stderr)
        return 2

    settings = load_json(SETTINGS_PATH, {})
    env = settings.get("env", {})
    active_name = matching_profile(env.get("ANTHROPIC_BASE_URL"), env.get("ANTHROPIC_MODEL"))
    if active_name == args.name:
        print(
            f"Profile \"{args.name}\" is currently active. "
            f"Switch to another profile or subscription mode before removing it.",
            file=sys.stderr,
        )
        return 2

    if not confirm_clear(args.force, f"profile \"{args.name}\""):
        print("Cancelled.")
        return 0

    del profiles[args.name]
    write_json(PROFILES_PATH, data, stat.S_IRUSR | stat.S_IWUSR)
    print(f"Removed API profile: {args.name}")
    return 0


def command_profiles(_args) -> int:
    data = ensure_profiles()
    profiles = data.get("profiles", {})
    if not profiles:
        print("No API profiles configured.")
        return 0
    for name in sorted(profiles):
        profile = profiles[name]
        print(f"{name}: {profile.get('base_url')} | {profile.get('model')}")
    return 0
