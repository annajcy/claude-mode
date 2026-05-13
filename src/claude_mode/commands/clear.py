from __future__ import annotations

import stat

from claude_mode.config import (
    API_ENV_KEYS, SETTINGS_PATH, PROFILES_PATH, BACKUP_DIR,
    load_json, write_json, confirm_clear,
)


def command_clear_settings(args) -> int:
    settings = load_json(SETTINGS_PATH, {})
    env = dict(settings.get("env", {}))
    api_keys_present = [k for k in API_ENV_KEYS if k in env]
    if not api_keys_present:
        print("No API settings to clear.")
        return 0
    if not confirm_clear(args.force, f"API settings ({len(api_keys_present)} keys) from settings.json"):
        print("Cancelled.")
        return 0
    for key in api_keys_present:
        env.pop(key, None)
    if env:
        settings["env"] = env
    else:
        settings.pop("env", None)
    write_json(SETTINGS_PATH, settings)
    print("Cleared API settings from settings.json.")
    return 0


def command_clear_profiles(args) -> int:
    data = load_json(PROFILES_PATH, {"profiles": {}})
    profiles = data.get("profiles", {})
    if not profiles:
        print("No profiles to clear.")
        return 0
    names = ", ".join(sorted(profiles))
    if not confirm_clear(args.force, f"saved profiles ({names})"):
        print("Cancelled.")
        return 0
    data["profiles"] = {}
    write_json(PROFILES_PATH, data, stat.S_IRUSR | stat.S_IWUSR)
    print(f"Cleared {len(profiles)} profile(s).")
    return 0


def command_clear_backups(args) -> int:
    if not BACKUP_DIR.exists():
        print("No backups to clear.")
        return 0
    backups = sorted(BACKUP_DIR.glob("settings.json.bak-*"))
    if not backups:
        print("No backups to clear.")
        return 0
    if not confirm_clear(args.force, f"{len(backups)} backup file(s) from {BACKUP_DIR}"):
        print("Cancelled.")
        return 0
    for bak in backups:
        bak.unlink()
    print(f"Deleted {len(backups)} backup file(s).")
    return 0


def command_clear_all(args) -> int:
    settings = load_json(SETTINGS_PATH, {})
    env = dict(settings.get("env", {}))
    api_keys_present = [k for k in API_ENV_KEYS if k in env]
    data = load_json(PROFILES_PATH, {"profiles": {}})
    profiles = data.get("profiles", {})
    backups = sorted(BACKUP_DIR.glob("settings.json.bak-*")) if BACKUP_DIR.exists() else []

    parts = []
    if api_keys_present:
        parts.append(f"{len(api_keys_present)} API key(s) from settings.json")
    if profiles:
        parts.append(f"{len(profiles)} saved profile(s)")
    if backups:
        parts.append(f"{len(backups)} backup file(s)")

    if not parts:
        print("Nothing to clear.")
        return 0

    if not confirm_clear(args.force, ", ".join(parts)):
        print("Cancelled.")
        return 0

    if api_keys_present:
        for key in api_keys_present:
            env.pop(key, None)
        if env:
            settings["env"] = env
        else:
            settings.pop("env", None)
        write_json(SETTINGS_PATH, settings)

    if profiles:
        data["profiles"] = {}
        write_json(PROFILES_PATH, data, stat.S_IRUSR | stat.S_IWUSR)

    if backups:
        for bak in backups:
            bak.unlink()

    print("Cleared all claude-mode configuration.")
    return 0
