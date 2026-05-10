# claude-mode

Small command-line helper for switching Claude Code between subscription mode
and Anthropic-compatible API profiles.

It edits `~/.claude/settings.json`, keeps profile secrets in
`~/.claude/claude-mode-profiles.json`, redacts tokens in status output, and
backs up settings before each switch.

## Install

```bash
install -m 700 bin/claude-mode ~/.local/bin/claude-mode
```

Make sure `~/.local/bin` is on your `PATH`.

## Usage

Show the current mode:

```bash
claude-mode status
```

Switch to subscription mode:

```bash
claude-mode sub
```

Add an Anthropic-compatible API profile:

```bash
claude-mode add deepseek \
  --base-url https://api.deepseek.com/anthropic \
  --token your-deepseek-api-key \
  --model 'deepseek-v4-pro[1m]' \
  --small-model deepseek-v4-flash
```

Switch to an API profile:

```bash
claude-mode api deepseek
```

Create or replace a one-off `custom` profile and switch to it:

```bash
claude-mode api custom \
  --base-url https://api.example.com/anthropic \
  --token your-api-key \
  --model your-main-model \
  --small-model your-small-model
```

Start Claude Code with bypass permissions:

```bash
claude-mode run
```

Forward Claude Code arguments:

```bash
claude-mode run --model opus
claude-mode run -p "hello"
claude-mode run --continue
```

## Files

`~/.claude/settings.json` is the active Claude Code settings file.

`~/.claude/claude-mode-profiles.json` stores API profiles and tokens. Keep it
private. This repository includes only an example profile file.

`~/.claude/backups/` receives timestamped settings backups before each switch.

## Test

```bash
python3 tests/test_claude_mode.py
```
