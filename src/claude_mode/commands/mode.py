from __future__ import annotations

import os
import shutil
import subprocess
import sys
import stat
import tempfile
from pathlib import Path

from claude_mode.config import (
    API_ENV_KEYS, SETTINGS_PATH, PROFILES_PATH, CLAUDE_BIN,
    load_json, write_json, backup_settings, redact,
)
from claude_mode.profile import (
    normalize_profile, ensure_profiles, build_profile_from_args, matching_profile,
)


CONFIG_DIR_SKIP_NAMES = {"settings.json", "backups"}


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


def _should_link_into_config_dir(name: str) -> bool:
    if name in CONFIG_DIR_SKIP_NAMES:
        return False
    if ".bak-" in name or name.endswith(".tmp"):
        return False
    return True


def build_isolated_config_dir(profile: dict | None) -> Path:
    """Create a per-session CLAUDE_CONFIG_DIR clone of ~/.claude.

    A fresh tempdir is populated with symlinks to every entry of the real
    config dir except `settings.json` and `backups/`, plus a freshly written
    `settings.json` that reflects the requested mode. The user's real
    `~/.claude/settings.json` is never touched.

    profile=None  → subscription mode (API env keys stripped, effortLevel "high")
    profile=dict  → API mode with that profile applied
    """
    real_dir = SETTINGS_PATH.parent
    tempdir = Path(tempfile.mkdtemp(prefix="claude-mode-"))

    if real_dir.exists():
        for entry in real_dir.iterdir():
            if not _should_link_into_config_dir(entry.name):
                continue
            os.symlink(entry, tempdir / entry.name)

    real_settings = load_json(SETTINGS_PATH, {})
    new_settings = dict(real_settings)
    env = dict(new_settings.get("env", {}))
    for key in API_ENV_KEYS:
        env.pop(key, None)

    if profile is not None:
        overrides = {k: v for k, v in normalize_profile(profile).items() if v is not None}
        env.update(overrides)
        new_settings["effortLevel"] = profile.get("effort", "max")
    else:
        new_settings["effortLevel"] = "high"

    if env:
        new_settings["env"] = env
    else:
        new_settings.pop("env", None)

    write_json(tempdir / "settings.json", new_settings)
    return tempdir


def command_run(args) -> int:
    profile = None
    profile_name = getattr(args, "profile", None)
    use_sub = bool(getattr(args, "sub", False))
    isolate = bool(profile_name) or use_sub

    if profile_name:
        data = ensure_profiles()
        profiles = data["profiles"]
        if profile_name not in profiles:
            available = ", ".join(sorted(profiles)) or "(none)"
            print(f"Unknown API profile: {profile_name}", file=sys.stderr)
            print(f"Available profiles: {available}", file=sys.stderr)
            return 2
        profile = profiles[profile_name]

    command = [
        CLAUDE_BIN,
        "--permission-mode",
        "bypassPermissions",
        *args.claude_args,
    ]

    if not isolate:
        return subprocess_call(command)

    tempdir = build_isolated_config_dir(profile)
    env = os.environ.copy()
    env["CLAUDE_CONFIG_DIR"] = str(tempdir)
    if profile_name:
        print(f"Per-session mode: api ({profile_name}) — temp config dir: {tempdir}")
    else:
        print(f"Per-session mode: subscription — temp config dir: {tempdir}")
    try:
        return subprocess_call(command, env=env)
    finally:
        shutil.rmtree(tempdir, ignore_errors=True)


def subprocess_call(command: list[str], env: dict | None = None) -> int:
    try:
        if env is not None:
            return subprocess.run(command, env=env, check=False).returncode
        return os.spawnvp(os.P_WAIT, command[0], command)
    except FileNotFoundError:
        print(f"Could not find Claude Code executable: {command[0]}", file=sys.stderr)
        return 127
