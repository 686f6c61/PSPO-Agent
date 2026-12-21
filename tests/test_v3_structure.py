"""Validacion estructural de manifiestos, hooks, skills y contrato MCP v3."""
import json
import os
import re
import unittest

PLUGIN_ROOT = os.path.join(os.path.dirname(__file__), "..")


def read_file(rel_path):
    with open(os.path.join(PLUGIN_ROOT, rel_path), encoding="utf-8") as handle:
        return handle.read()


class TestV3Manifests(unittest.TestCase):
    def test_plugin_manifest_schema(self):
        plugin = json.loads(read_file(".claude-plugin/plugin.json"))
        for field in ("name", "version", "description"):
            self.assertIn(field, plugin)
        self.assertEqual(plugin["version"], "3.1.0")
        self.assertNotIn("mcpServers", plugin)

    def test_marketplace_version(self):
        marketplace = json.loads(read_file(".claude-plugin/marketplace.json"))
        self.assertEqual(marketplace["plugins"][0]["version"], "3.1.0")

    def test_defaults_live_under_config(self):
        defaults = json.loads(read_file("config/defaults.json"))
        self.assertEqual(defaults["version"], "3.1.0")
        self.assertFalse(os.path.exists(os.path.join(PLUGIN_ROOT, "settings.json")))

    def test_mcp_json_is_cross_platform(self):
        mcp = json.loads(read_file(".mcp.json"))
        command = mcp["mcpServers"]["trello-client"]["command"]
        self.assertIn("run-mcp.cmd", command)
        self.assertEqual(mcp["mcpServers"]["trello-client"]["args"], ["trello"])
        self.assertEqual(mcp["mcpServers"]["notion-client"]["args"], ["notion"])
        self.assertEqual(mcp["mcpServers"]["github-client"]["args"], ["github"])
        self.assertTrue(os.path.exists(os.path.join(PLUGIN_ROOT, "servers", "run-mcp.cmd")))


class TestV3Skills(unittest.TestCase):
    def _skill_files(self):
        skills_dir = os.path.join(PLUGIN_ROOT, "skills")
        files = []
        for name in os.listdir(skills_dir):
            path = os.path.join(skills_dir, name, "SKILL.md")
            if os.path.isfile(path):
                files.append(path)
        return files

    def test_skill_line_ceiling(self):
        for path in self._skill_files():
            with open(path, encoding="utf-8") as handle:
                lines = handle.read().splitlines()
            self.assertLessEqual(
                len(lines), 500,
                f"{path} supera el techo de 500 lineas ({len(lines)})",
            )

    def test_no_task_in_allowed_tools(self):
        for path in self._skill_files():
            with open(path, encoding="utf-8") as handle:
                frontmatter = handle.read().split("---", 2)[1]
            allowed = ""
            for line in frontmatter.splitlines():
                if line.startswith("allowed-tools:"):
                    allowed = line
            self.assertNotIn("Task", allowed, f"{path} declara Task en allowed-tools")

    def test_product_phase_is_internal(self):
        content = read_file("skills/product-phase/SKILL.md")
        frontmatter = content.split("---", 2)[1]
        self.assertIn("user-invocable: false", frontmatter)
        self.assertIn("disallowed-tools: AskUserQuestion", frontmatter)

    def test_side_effect_skills_disable_model_invocation(self):
        for name in ("publish", "update", "onboarding", "autopilot", "export"):
            frontmatter = read_file(f"skills/{name}/SKILL.md").split("---", 2)[1]
            self.assertIn("disable-model-invocation: true", frontmatter, name)

    def test_public_entrypoints_exist(self):
        expected = {
            "start", "pspo", "help", "autopilot", "onboarding", "discovery",
            "analyze", "generate-stories", "validate", "publish", "save-docs",
            "team", "assign", "dependencies", "sprint-plan", "sprint-review",
            "audit", "export", "update", "product-phase", "sync", "release-notes",
        }
        actual = {
            name for name in os.listdir(os.path.join(PLUGIN_ROOT, "skills"))
            if os.path.isfile(os.path.join(PLUGIN_ROOT, "skills", name, "SKILL.md"))
        }
        self.assertEqual(actual, expected)


class TestV3Hooks(unittest.TestCase):
    def test_hooks_json_timeouts_and_unified_matchers(self):
        hooks = json.loads(read_file("hooks/hooks.json"))
        matchers = [group.get("matcher") for group in hooks["hooks"]["PreToolUse"]]
        self.assertIn("Agent|Task", matchers)
        self.assertIn("Read|Grep|Edit", matchers)
        self.assertNotIn("Task", matchers)
        self.assertNotIn("Read", matchers)
        post = [group.get("matcher") for group in hooks["hooks"]["PostToolUse"]]
        self.assertIn("Write|Edit", post)
        for event_groups in hooks["hooks"].values():
            for group in event_groups:
                for hook in group["hooks"]:
                    self.assertIn("timeout", hook)
                    self.assertGreater(hook["timeout"], 0)

    def test_blocking_hooks_emit_hook_specific_output_contract(self):
        scripts = [
            "hooks/scripts/block-secret-prompt-leak.py",
            "hooks/scripts/block-onboarding-credential-reask.py",
            "hooks/scripts/check-env.py",
            "hooks/scripts/warn-sensitive-read.py",
            "hooks/scripts/block-trello-bash.py",
            "hooks/scripts/block-autopilot-trello.py",
            "hooks/scripts/block-autopilot-agent.py",
            "hooks/scripts/block-autopilot-drift.py",
            "hooks/scripts/block-autopilot-skill.py",
        ]
        for rel in scripts:
            content = read_file(rel)
            helper = read_file("hooks/scripts/hook_io.py")
            combined = content + helper
            self.assertTrue(
                "permissionDecision" in combined and (
                    "permissionDecision" in content
                    or "emit_pretool_deny" in content
                    or "emit_block" in content
                ),
                rel,
            )
            self.assertTrue(
                "hookSpecificOutput" in content
                or "emit_pretool_deny" in content
                or "emit_block" in content,
                rel,
            )


class TestV3McpContract(unittest.TestCase):
    def test_server_defaults_to_ndjson_and_dynamic_protocol(self):
        content = read_file("servers/trello-mcp.py")
        self.assertIn("ndjson", content)
        self.assertIn("negotiate_protocol_version", content)
        self.assertNotIn('protocolVersion": "2024-11-05"', content)
        self.assertIn("readOnlyHint", content)
        self.assertIn("MISSING_CREDENTIALS_MESSAGE", content)
        self.assertNotIn("sys.exit(1)", content)

    def test_launcher_does_not_walk_filesystem_root(self):
        content = read_file("servers/trello-mcp-launcher.py")
        self.assertNotIn("cwd.parents", content)
        self.assertNotIn("pspo-agent-mcp-launcher.log", content)


if __name__ == "__main__":
    unittest.main()
