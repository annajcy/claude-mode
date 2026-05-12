from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import sys
from datetime import datetime
from pathlib import Path


API_ENV_KEYS = {
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_MODEL",
    "ANTHROPIC_DEFAULT_OPUS_MODEL",
    "ANTHROPIC_DEFAULT_SONNET_MODEL",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL",
    "CLAUDE_CODE_SUBAGENT_MODEL",
    "CLAUDE_CODE_EFFORT_LEVEL",
}


def path_from_env(name: str, default: str) -> Path:
    return Path(os.environ.get(name, default)).expanduser()


SETTINGS_PATH = path_from_env("CLAUDE_MODE_SETTINGS", "~/.claude/settings.json")
PROFILES_PATH = path_from_env("CLAUDE_MODE_PROFILES", "~/.claude/claude-mode-profiles.json")
BACKUP_DIR = path_from_env("CLAUDE_MODE_BACKUP_DIR", "~/.claude/backups")
CLAUDE_BIN = os.environ.get("CLAUDE_MODE_CLAUDE_BIN", "claude")


def load_json(path: Path, default):
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def write_json(path: Path, data, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.write("\n")
    tmp.replace(path)
    if mode is not None:
        path.chmod(mode)


def backup_settings() -> Path | None:
    if not SETTINGS_PATH.exists():
        return None
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup = BACKUP_DIR / f"settings.json.bak-{stamp}"
    shutil.copy2(SETTINGS_PATH, backup)
    return backup


def redact(value: str | None) -> str:
    if not value:
        return "(none)"
    if len(value) <= 8:
        return "<redacted>"
    return f"{value[:4]}...{value[-4:]}"


def confirm_clear(force: bool, description: str) -> bool:
    if force:
        return True
    print(f"This will clear: {description}")
    try:
        answer = input("Are you sure? (y/N): ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer in ("y", "yes")


def normalize_profile(profile: dict) -> dict[str, str | None]:
    model = profile.get("model")
    small = profile.get("small_model") or profile.get("haiku_model") or profile.get("subagent_model")
    return {
        "ANTHROPIC_BASE_URL": profile["base_url"],
        "ANTHROPIC_AUTH_TOKEN": profile["auth_token"],
        "ANTHROPIC_MODEL": model,
        "ANTHROPIC_DEFAULT_OPUS_MODEL": profile.get("opus_model", model),
        "ANTHROPIC_DEFAULT_SONNET_MODEL": profile.get("sonnet_model", model),
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": profile.get("haiku_model", small),
        "CLAUDE_CODE_SUBAGENT_MODEL": profile.get("subagent_model", small),
        "CLAUDE_CODE_EFFORT_LEVEL": profile.get("effort", "max"),
    }


def ensure_profiles() -> dict:
    data = load_json(PROFILES_PATH, {"profiles": {}})
    data.setdefault("profiles", {})
    write_json(PROFILES_PATH, data, stat.S_IRUSR | stat.S_IWUSR)
    return data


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


def matching_profile(base_url: str | None, model: str | None) -> str | None:
    data = load_json(PROFILES_PATH, {"profiles": {}})
    for name, profile in data.get("profiles", {}).items():
        if profile.get("base_url") == base_url and profile.get("model") == model:
            return name
    return None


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


def command_add(args) -> int:
    data = ensure_profiles()
    data["profiles"][args.name] = build_profile_from_args(args)
    write_json(PROFILES_PATH, data, stat.S_IRUSR | stat.S_IWUSR)
    print(f"Saved API profile: {args.name}")
    print(f"Base URL: {args.base_url}")
    print(f"Model: {args.model}")
    print(f"Token: {redact(args.token)}")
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


def build_profile_from_args(args) -> dict:
    return {
        "base_url": args.base_url,
        "auth_token": args.token,
        "model": args.model,
        "opus_model": args.opus_model or args.model,
        "sonnet_model": args.sonnet_model or args.model,
        "haiku_model": args.haiku_model or args.small_model,
        "subagent_model": args.subagent_model or args.small_model,
        "effort": args.effort,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="claude-mode",
        description="Switch Claude Code between subscription mode and Anthropic-compatible API profiles.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    api = subparsers.add_parser("api", help="Switch Claude Code to an API profile.")
    api.add_argument("profile", nargs="?", default="deepseek")
    api.add_argument("--base-url")
    api.add_argument("--token")
    api.add_argument("--model")
    api.add_argument("--small-model")
    api.add_argument("--opus-model")
    api.add_argument("--sonnet-model")
    api.add_argument("--haiku-model")
    api.add_argument("--subagent-model")
    api.add_argument("--effort", default="max", choices=["low", "medium", "high", "xhigh", "max"])
    api.set_defaults(func=command_api)

    sub = subparsers.add_parser("sub", help="Switch Claude Code back to subscription mode.")
    sub.set_defaults(func=command_subscription)
    subscription = subparsers.add_parser("subscription", help="Switch Claude Code back to subscription mode.")
    subscription.set_defaults(func=command_subscription)

    status = subparsers.add_parser("status", help="Show current Claude Code mode.")
    status.set_defaults(func=command_status)

    profiles = subparsers.add_parser("profiles", help="List configured API profiles.")
    profiles.set_defaults(func=command_profiles)

    add = subparsers.add_parser("add", help="Add or replace an API profile.")
    add.add_argument("name")
    add.add_argument("--base-url", required=True)
    add.add_argument("--token", required=True)
    add.add_argument("--model", required=True)
    add.add_argument("--small-model", required=True)
    add.add_argument("--opus-model")
    add.add_argument("--sonnet-model")
    add.add_argument("--haiku-model")
    add.add_argument("--subagent-model")
    add.add_argument("--effort", default="max", choices=["low", "medium", "high", "xhigh", "max"])
    add.set_defaults(func=command_add)

    run = subparsers.add_parser(
        "run",
        help="Start Claude Code with bypassPermissions enabled.",
    )
    run.add_argument("claude_args", nargs=argparse.REMAINDER)
    run.set_defaults(func=command_run)

    clear = subparsers.add_parser("clear", help="Clear claude-mode configuration.")
    clear_subs = clear.add_subparsers(dest="clear_target", required=True)

    clear_all = clear_subs.add_parser("all", help="Clear all claude-mode configuration.")
    clear_all.add_argument("-f", "--force", action="store_true")
    clear_all.set_defaults(func=command_clear_all)

    clear_profiles = clear_subs.add_parser("profiles", help="Clear all saved API profiles.")
    clear_profiles.add_argument("-f", "--force", action="store_true")
    clear_profiles.set_defaults(func=command_clear_profiles)

    clear_settings = clear_subs.add_parser("settings", help="Remove API keys from settings.json.")
    clear_settings.add_argument("-f", "--force", action="store_true")
    clear_settings.set_defaults(func=command_clear_settings)

    clear_backups = clear_subs.add_parser("backups", help="Delete all settings.json backups.")
    clear_backups.add_argument("-f", "--force", action="store_true")
    clear_backups.set_defaults(func=command_clear_backups)

    return parser


def main(argv=None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if argv and argv[0] == "run":
        return command_run(argparse.Namespace(claude_args=argv[1:]))
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
