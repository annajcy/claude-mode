from __future__ import annotations

import stat

from claude_mode.config import load_json, write_json, PROFILES_PATH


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


def matching_profile(base_url: str | None, model: str | None) -> str | None:
    data = load_json(PROFILES_PATH, {"profiles": {}})
    for name, profile in data.get("profiles", {}).items():
        if profile.get("base_url") == base_url and profile.get("model") == model:
            return name
    return None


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
