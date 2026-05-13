from __future__ import annotations

import os
import sys
import stat

from claude_mode.config import (
    API_ENV_KEYS, SETTINGS_PATH, PROFILES_PATH, CLAUDE_BIN,
    load_json, write_json, backup_settings, redact,
)
from claude_mode.profile import (
    normalize_profile, ensure_profiles, build_profile_from_args, matching_profile,
)


def command_api(args) -> int:
    data = ensure_profiles()
    profiles = data["profiles"]
    if args.profile == "custom" and any(
        [args.base_url, args.token, args.model, args.small_model]
    ):
        missing = [
            name
            for name, value in {
                "--base-url": args.base_url,
                "--token": args.token,
                "--model": args.model,
                "--small-model": args.small_model,
            }.items()
            if not value
        ]
        if missing:
            print(f"Missing required custom option(s): {', '.join(missing)}", file=sys.stderr)
            return 2
        profiles["custom"] = build_profile_from_args(args)
        write_json(PROFILES_PATH, data, stat.S_IRUSR | stat.S_IWUSR)

    if args.profile not in profiles:
        available = ", ".join(sorted(profiles)) or "(none)"
        print(f"Unknown API profile: {args.profile}", file=sys.stderr)
        print(f"Available profiles: {available}", file=sys.stderr)
        return 2

    settings = load_json(SETTINGS_PATH, {})
    backup = backup_settings()
    env = dict(settings.get("env", {}))
    env.update(normalize_profile(profiles[args.profile]))
    settings["env"] = env
    settings["effortLevel"] = profiles[args.profile].get("effort", "max")
    write_json(SETTINGS_PATH, settings)
    print(f"Claude Code mode: api ({args.profile})")
    print(f"Base URL: {env['ANTHROPIC_BASE_URL']}")
    print(f"Model: {env['ANTHROPIC_MODEL']}")
    print(f"Token: {redact(env['ANTHROPIC_AUTH_TOKEN'])}")
    if backup:
        print(f"Backup: {backup}")
    return 0


def command_subscription(_args) -> int:
    settings = load_json(SETTINGS_PATH, {})
    backup = backup_settings()
    env = dict(settings.get("env", {}))
    for key in API_ENV_KEYS:
        env.pop(key, None)
    if env:
        settings["env"] = env
    else:
        settings.pop("env", None)
    settings["effortLevel"] = "high"
    write_json(SETTINGS_PATH, settings)
    print("Claude Code mode: subscription")
    if backup:
        print(f"Backup: {backup}")
    return 0


def command_status(_args) -> int:
    settings = load_json(SETTINGS_PATH, {})
    env = settings.get("env", {})
    base_url = env.get("ANTHROPIC_BASE_URL")
    token = env.get("ANTHROPIC_AUTH_TOKEN")
    model = env.get("ANTHROPIC_MODEL") or settings.get("model")
    if base_url or token:
        profile_name = matching_profile(base_url, model)
        suffix = f" ({profile_name})" if profile_name else ""
        print(f"Mode: api{suffix}")
        print(f"Base URL: {base_url or '(none)'}")
        print(f"Model: {model or '(none)'}")
        print(f"Token: {redact(token)}")
    else:
        print("Mode: subscription")
        print(f"Model setting: {model or '(none)'}")
    print(f"Effort: {settings.get('effortLevel', '(unset)')}")
    return 0


def command_run(args) -> int:
    command = [
        CLAUDE_BIN,
        "--permission-mode",
        "bypassPermissions",
        *args.claude_args,
    ]
    return subprocess_call(command)


def subprocess_call(command: list[str]) -> int:
    try:
        return os.spawnvp(os.P_WAIT, command[0], command)
    except FileNotFoundError:
        print(f"Could not find Claude Code executable: {command[0]}", file=sys.stderr)
        return 127
