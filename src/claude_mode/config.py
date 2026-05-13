from __future__ import annotations

import json
import os
import shutil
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
