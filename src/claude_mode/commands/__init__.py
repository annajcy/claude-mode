from __future__ import annotations

import argparse

from .mode import command_api, command_subscription, command_status, command_run
from .clear import command_clear_all, command_clear_profiles, command_clear_settings, command_clear_backups
from .profile import command_add, command_remove, command_profiles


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

    remove = subparsers.add_parser("remove", help="Remove an API profile.")
    remove.add_argument("-f", "--force", action="store_true")
    remove.add_argument("name")
    remove.set_defaults(func=command_remove)

    add = subparsers.add_parser("add", help="Add or replace an API profile.")
    add.add_argument("-f", "--force", action="store_true")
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
        description=(
            "Start Claude Code with bypassPermissions enabled. "
            "Use --profile or --sub to switch mode for this session only, "
            "without modifying ~/.claude/settings.json."
        ),
    )
    run_mode = run.add_mutually_exclusive_group()
    run_mode.add_argument(
        "--profile",
        help="Apply this API profile for this session only (ephemeral, no global change).",
    )
    run_mode.add_argument(
        "--sub",
        action="store_true",
        help="Force subscription mode for this session only (ephemeral, no global change).",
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


def build_run_parser() -> argparse.ArgumentParser:
    """Standalone parser for the `run` subcommand.

    Used by cli.py to dispatch `claude-mode run ...` while still letting
    unrecognized flags (e.g. `--resume`) pass through to claude.
    """
    parser = argparse.ArgumentParser(
        prog="claude-mode run",
        description=(
            "Start Claude Code with bypassPermissions enabled. "
            "Use --profile or --sub to switch mode for this session only, "
            "without modifying ~/.claude/settings.json."
        ),
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--profile",
        help="Apply this API profile for this session only (ephemeral, no global change).",
    )
    group.add_argument(
        "--sub",
        action="store_true",
        help="Force subscription mode for this session only (ephemeral, no global change).",
    )
    return parser
