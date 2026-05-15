#!/usr/bin/env python3
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ClaudeModeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.settings = root / "settings.json"
        self.profiles = root / "profiles.json"
        self.backups = root / "backups"
        self.fake_claude = root / "fake-claude"
        self.claude_args = root / "claude-args.json"
        self.settings.write_text(
            json.dumps(
                {
                    "model": "opus",
                    "effortLevel": "high",
                    "enabledPlugins": {"example": True},
                }
            )
        )
        self.fake_claude.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "out = {'args': sys.argv[1:], 'CLAUDE_CONFIG_DIR': os.environ.get('CLAUDE_CONFIG_DIR')}\n"
            "cdir = os.environ.get('CLAUDE_CONFIG_DIR')\n"
            "if cdir and os.path.isdir(cdir):\n"
            "    out['config_dir_listing'] = sorted(os.listdir(cdir))\n"
            "    sp = os.path.join(cdir, 'settings.json')\n"
            "    if os.path.isfile(sp):\n"
            "        out['config_dir_settings'] = json.load(open(sp))\n"
            "open(os.environ['CLAUDE_MODE_TEST_ARGS'], 'w').write(json.dumps(out))\n"
        )
        self.fake_claude.chmod(0o700)
        self.profiles.write_text(
            json.dumps(
                {
                    "profiles": {
                        "test": {
                            "base_url": "https://api.example.test/anthropic",
                            "auth_token": "token-test-secret-value",
                            "model": "model-main",
                            "opus_model": "model-main",
                            "sonnet_model": "model-main",
                            "haiku_model": "model-small",
                            "subagent_model": "model-small",
                            "effort": "max",
                        }
                    }
                }
            )
        )

    def tearDown(self):
        self.tmp.cleanup()

    def run_tool(self, *args):
        env = os.environ.copy()
        env["CLAUDE_MODE_SETTINGS"] = str(self.settings)
        env["CLAUDE_MODE_PROFILES"] = str(self.profiles)
        env["CLAUDE_MODE_BACKUP_DIR"] = str(self.backups)
        env["CLAUDE_MODE_CLAUDE_BIN"] = str(self.fake_claude)
        env["CLAUDE_MODE_TEST_ARGS"] = str(self.claude_args)
        return subprocess.run(
            [sys.executable, "-m", "claude_mode.cli", *args],
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

    def read_settings(self):
        return json.loads(self.settings.read_text())

    def test_api_profile_writes_claude_code_env_and_preserves_other_settings(self):
        result = self.run_tool("api", "test")

        self.assertEqual(result.returncode, 0, result.stderr)
        settings = self.read_settings()
        self.assertEqual(settings["enabledPlugins"], {"example": True})
        self.assertEqual(settings["effortLevel"], "max")
        self.assertEqual(
            settings["env"]["ANTHROPIC_BASE_URL"],
            "https://api.example.test/anthropic",
        )
        self.assertEqual(settings["env"]["ANTHROPIC_AUTH_TOKEN"], "token-test-secret-value")
        self.assertEqual(settings["env"]["ANTHROPIC_MODEL"], "model-main")
        self.assertEqual(settings["env"]["CLAUDE_CODE_SUBAGENT_MODEL"], "model-small")
        self.assertTrue(any(self.backups.iterdir()))

    def test_subscription_removes_api_env_without_touching_other_env(self):
        self.run_tool("api", "test")
        settings = self.read_settings()
        settings["env"]["KEEP_ME"] = "yes"
        self.settings.write_text(json.dumps(settings))

        result = self.run_tool("sub")

        self.assertEqual(result.returncode, 0, result.stderr)
        settings = self.read_settings()
        self.assertEqual(settings["effortLevel"], "high")
        self.assertEqual(settings["env"], {"KEEP_ME": "yes"})

    def test_fast_consecutive_switches_keep_distinct_backups(self):
        first = self.run_tool("api", "test")
        second = self.run_tool("sub")

        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(len(list(self.backups.iterdir())), 2)

    def test_status_redacts_token(self):
        self.run_tool("api", "test")

        result = self.run_tool("status")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("api", result.stdout)
        self.assertIn("toke...alue", result.stdout)
        self.assertNotIn("token-test-secret-value", result.stdout)

    def test_api_custom_saves_profile_and_switches_to_it(self):
        result = self.run_tool(
            "api",
            "custom",
            "--base-url",
            "https://custom.example/anthropic",
            "--token",
            "token-custom-value",
            "--model",
            "custom-main",
            "--small-model",
            "custom-small",
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        settings = self.read_settings()
        self.assertEqual(settings["env"]["ANTHROPIC_BASE_URL"], "https://custom.example/anthropic")
        self.assertEqual(settings["env"]["ANTHROPIC_MODEL"], "custom-main")
        self.assertEqual(settings["env"]["CLAUDE_CODE_SUBAGENT_MODEL"], "custom-small")
        profiles = json.loads(self.profiles.read_text())
        self.assertEqual(profiles["profiles"]["custom"]["auth_token"], "token-custom-value")

    def test_run_starts_claude_with_bypass_permissions_and_forwards_args(self):
        result = self.run_tool("run", "--model", "opus", "hello")

        self.assertEqual(result.returncode, 0, result.stderr)
        captured = json.loads(self.claude_args.read_text())
        self.assertEqual(
            captured["args"],
            ["--permission-mode", "bypassPermissions", "--model", "opus", "hello"],
        )
        self.assertIsNone(captured["CLAUDE_CONFIG_DIR"])

    def test_run_with_profile_injects_isolated_config_dir_without_touching_settings(self):
        original = self.settings.read_text()

        result = self.run_tool("run", "--profile", "test")

        self.assertEqual(result.returncode, 0, result.stderr)
        captured = json.loads(self.claude_args.read_text())
        self.assertIsNotNone(captured["CLAUDE_CONFIG_DIR"])
        self.assertIn("settings.json", captured["config_dir_listing"])
        env = captured["config_dir_settings"]["env"]
        self.assertEqual(env["ANTHROPIC_BASE_URL"], "https://api.example.test/anthropic")
        self.assertEqual(env["ANTHROPIC_AUTH_TOKEN"], "token-test-secret-value")
        self.assertEqual(env["ANTHROPIC_MODEL"], "model-main")
        self.assertEqual(captured["config_dir_settings"]["effortLevel"], "max")
        # User's real settings.json must be untouched and no backup created.
        self.assertEqual(self.settings.read_text(), original)
        self.assertFalse(self.backups.exists() and any(self.backups.iterdir()))
        # Tempdir must be cleaned up after the run.
        self.assertFalse(Path(captured["CLAUDE_CONFIG_DIR"]).exists())

    def test_run_with_sub_strips_api_env_in_isolated_dir(self):
        # Pre-populate user settings with API env to prove --sub isolates it.
        self.settings.write_text(
            json.dumps(
                {
                    "model": "opus",
                    "effortLevel": "max",
                    "env": {
                        "ANTHROPIC_BASE_URL": "https://leaked.example/",
                        "ANTHROPIC_AUTH_TOKEN": "leaked-token",
                        "KEEP_ME": "yes",
                    },
                }
            )
        )
        original = self.settings.read_text()

        result = self.run_tool("run", "--sub")

        self.assertEqual(result.returncode, 0, result.stderr)
        captured = json.loads(self.claude_args.read_text())
        self.assertIsNotNone(captured["CLAUDE_CONFIG_DIR"])
        ephemeral = captured["config_dir_settings"]
        self.assertEqual(ephemeral["effortLevel"], "high")
        self.assertNotIn("ANTHROPIC_BASE_URL", ephemeral.get("env", {}))
        self.assertNotIn("ANTHROPIC_AUTH_TOKEN", ephemeral.get("env", {}))
        self.assertEqual(ephemeral.get("env", {}).get("KEEP_ME"), "yes")
        # User's real settings.json untouched.
        self.assertEqual(self.settings.read_text(), original)

    def test_run_with_unknown_profile_errors_with_available_list(self):
        result = self.run_tool("run", "--profile", "does-not-exist")

        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown API profile: does-not-exist", result.stderr)
        self.assertIn("test", result.stderr)
        # Fake claude should not have been invoked.
        self.assertFalse(self.claude_args.exists())

    def test_run_profile_and_sub_are_mutually_exclusive(self):
        result = self.run_tool("run", "--profile", "test", "--sub")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not allowed with argument", result.stderr.lower() + result.stdout.lower())

    def test_clear_settings_removes_api_env_keys(self):
        self.run_tool("api", "test")
        settings = json.loads(self.settings.read_text())
        settings["env"]["KEEP_ME"] = "yes"
        self.settings.write_text(json.dumps(settings))

        result = self.run_tool("clear", "settings", "-f")

        self.assertEqual(result.returncode, 0, result.stderr)
        updated = json.loads(self.settings.read_text())
        self.assertEqual(updated["env"], {"KEEP_ME": "yes"})
        self.assertNotIn("ANTHROPIC_BASE_URL", updated["env"])

    def test_clear_profiles_removes_all_profiles(self):
        result = self.run_tool("clear", "profiles", "-f")

        self.assertEqual(result.returncode, 0, result.stderr)
        profiles = json.loads(self.profiles.read_text())
        self.assertEqual(profiles["profiles"], {})

    def test_clear_backups_deletes_backup_files(self):
        self.run_tool("api", "test")
        self.run_tool("sub")
        self.assertTrue(any(self.backups.iterdir()))

        result = self.run_tool("clear", "backups", "-f")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any(self.backups.iterdir()))

    def test_clear_all_clears_everything(self):
        self.run_tool("api", "test")
        self.run_tool("sub")

        result = self.run_tool("clear", "all", "-f")

        self.assertEqual(result.returncode, 0, result.stderr)
        settings = json.loads(self.settings.read_text())
        self.assertNotIn("ANTHROPIC_BASE_URL", settings.get("env", {}))
        profiles = json.loads(self.profiles.read_text())
        self.assertEqual(profiles["profiles"], {})
        self.assertFalse(any(self.backups.iterdir()))

    def test_clear_noop_when_empty(self):
        self.profiles.write_text(json.dumps({"profiles": {}}))
        self.settings.write_text(json.dumps({"env": {"KEEP_ME": "yes"}}))

        result = self.run_tool("clear", "all", "-f")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Nothing to clear.", result.stdout)


if __name__ == "__main__":
    unittest.main()
