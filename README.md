# claude-mode

Small command-line helper for switching Claude Code between subscription mode
and Anthropic-compatible API profiles.

It edits `~/.claude/settings.json`, keeps profile secrets in
`~/.claude/claude-mode-profiles.json`, redacts tokens in status output, and
backs up settings before each switch.

## Install

```bash
uv tool install git+https://github.com/annajcy/claude-mode.git
```

For local development from a clone:

```bash
uv sync
uv run claude-mode --help
uv tool install -e .
```

Make sure the uv tool bin directory, usually `~/.local/bin`, is on your
`PATH`.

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

### Per-session mode (run two terminals at once)

`--profile NAME` and `--sub` switch the mode for **this session only**, with
zero writes to `~/.claude/settings.json`. The two flags are mutually
exclusive. Isolation works by pointing `CLAUDE_CONFIG_DIR` at a temporary
directory whose `settings.json` carries this session's mode and that
symlinks back into the real `~/.claude/` for agents, skills, plugins,
projects, etc. The temp directory is removed when Claude exits.

```bash
# Terminal A — API session (e.g. GLM)
claude-mode run --profile glm

# Terminal B — subscription session, simultaneously
claude-mode run --sub
```

Global mode switching (`claude-mode api` / `claude-mode subscription`) is
unaffected and remains the way to set the default for sessions that don't
pass these flags.

## Files

`~/.claude/settings.json` is the active Claude Code settings file.

`~/.claude/claude-mode-profiles.json` stores API profiles and tokens. Keep it
private. This repository includes only an example profile file.

`~/.claude/backups/` receives timestamped settings backups before each switch.

## Test

```bash
uv run pytest -q
```
