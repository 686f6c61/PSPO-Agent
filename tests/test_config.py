"""Tests de validacion de configuracion del plugin."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLUGIN_ROOT = os.path.join(os.path.dirname(__file__), "..")


class TestPluginJson(unittest.TestCase):

    def setUp(self):
        with open(os.path.join(PLUGIN_ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            self.plugin = json.load(f)

    def test_all_skills_exist(self):
        """Las skills se autodescubren desde skills/: cada directorio debe tener SKILL.md."""
        skills_dir = os.path.join(PLUGIN_ROOT, "skills")
        skill_dirs = [d for d in os.listdir(skills_dir)
                      if os.path.isdir(os.path.join(skills_dir, d))]
        self.assertTrue(skill_dirs, "El directorio skills/ no puede estar vacio")
        for skill in skill_dirs:
            self.assertTrue(os.path.exists(os.path.join(skills_dir, skill, "SKILL.md")),
                            f"Falta SKILL.md dentro de skills/{skill}")

    def test_all_agents_exist(self):
        """Los agentes se autodescubren desde agents/: solo ficheros .md."""
        agents_dir = os.path.join(PLUGIN_ROOT, "agents")
        agent_files = os.listdir(agents_dir)
        self.assertTrue(agent_files, "El directorio agents/ no puede estar vacio")
        for agent in agent_files:
            self.assertTrue(agent.endswith(".md"),
                            f"Fichero inesperado en agents/: {agent}")

    def test_hooks_file_exists(self):
        """hooks/hooks.json se carga automaticamente, no necesita estar en plugin.json."""
        hooks_path = os.path.join(PLUGIN_ROOT, "hooks", "hooks.json")
        self.assertTrue(os.path.exists(hooks_path))

    def test_hooks_not_in_manifest(self):
        """plugin.json NO debe declarar hooks porque hooks/hooks.json se carga automaticamente."""
        self.assertNotIn("hooks", self.plugin,
                         "plugin.json no debe tener campo 'hooks' - se carga automaticamente")

    def test_required_fields(self):
        for field in ("name", "version", "description"):
            self.assertIn(field, self.plugin, f"Falta campo: {field}")

    def test_manifest_does_not_declare_mcp_servers(self):
        self.assertNotIn("mcpServers", self.plugin,
                         "plugin.json no debe declarar mcpServers: .mcp.json se autodescubre")

    def test_manifest_relies_on_autodiscovery(self):
        """commands/skills/agents se autodescubren; el manifiesto no debe listarlos."""
        for field in ("commands", "skills", "agents"):
            self.assertNotIn(field, self.plugin,
                             f"plugin.json no debe declarar '{field}': se autodescubre")

    def test_start_skill_registered(self):
        self.assertTrue(os.path.exists(os.path.join(PLUGIN_ROOT, "skills", "start", "SKILL.md")))

    def test_autopilot_skill_registered(self):
        self.assertTrue(os.path.exists(os.path.join(PLUGIN_ROOT, "skills", "autopilot", "SKILL.md")))

    def test_help_and_pspo_skills_registered(self):
        self.assertTrue(os.path.exists(os.path.join(PLUGIN_ROOT, "skills", "help", "SKILL.md")))
        self.assertTrue(os.path.exists(os.path.join(PLUGIN_ROOT, "skills", "pspo", "SKILL.md")))

    def test_commands_directory_removed(self):
        self.assertFalse(os.path.isdir(os.path.join(PLUGIN_ROOT, "commands")),
                         "commands/ debe desaparecer: las skills son el entrypoint canonico")

    def test_skill_count(self):
        skills_dir = os.path.join(PLUGIN_ROOT, "skills")
        skill_dirs = [d for d in os.listdir(skills_dir)
                      if os.path.isdir(os.path.join(skills_dir, d))]
        self.assertEqual(len(skill_dirs), 22)

    def test_agent_count(self):
        agents_dir = os.path.join(PLUGIN_ROOT, "agents")
        agents = [f for f in os.listdir(agents_dir) if f.endswith(".md")]
        self.assertEqual(len(agents), 6)


class TestSettingsJson(unittest.TestCase):

    def setUp(self):
        with open(os.path.join(PLUGIN_ROOT, "config", "defaults.json"), encoding="utf-8") as f:
            self.settings = json.load(f)
        self.defaults = self.settings["defaults"]

    def test_sprint_config_exists(self):
        self.assertIn("sprint", self.defaults)

    def test_dod_config_exists(self):
        self.assertIn("dod", self.defaults)

    def test_ai_factor_in_range(self):
        factor = self.defaults["sprint"]["ai_agent_factor"]
        lo, hi = self.defaults["sprint"]["ai_agent_factor_range"]
        self.assertGreaterEqual(factor, lo)
        self.assertLessEqual(factor, hi)

    def test_ai_factor_recommended_in_range(self):
        rec = self.defaults["sprint"]["ai_agent_factor_recommended"]
        lo, hi = self.defaults["sprint"]["ai_agent_factor_range"]
        self.assertGreaterEqual(rec, lo)
        self.assertLessEqual(rec, hi)

    def test_ai_factor_default_is_065(self):
        self.assertEqual(self.defaults["sprint"]["ai_agent_factor"], 0.65)

    def test_ai_factor_recommended_is_070(self):
        self.assertEqual(self.defaults["sprint"]["ai_agent_factor_recommended"], 0.70)

    def test_all_sections_exist(self):
        for section in ("providers", "trello", "notion", "github", "discovery", "stories", "validation", "docs", "publish", "sprint", "autopilot", "dod"):
            self.assertIn(section, self.defaults, f"Falta seccion: {section}")

    def test_sprint_duration_is_one_week_or_less(self):
        self.assertLessEqual(self.defaults["sprint"]["duration_days"], 5)

    def test_default_lists_include_blocked_and_active_sprint(self):
        lists = self.defaults["trello"]["default_lists"]
        self.assertIn("Sprint activo", lists)
        self.assertIn("Bloqueada", lists)

    def test_supported_publish_providers_include_trello_notion_github_and_local(self):
        providers = self.defaults["providers"]["supported"]
        self.assertEqual(providers, ["trello", "notion", "github", "local"])

    def test_notion_required_envs_exist(self):
        required_env = self.defaults["notion"]["required_env"]
        self.assertIn("NOTION_TOKEN", required_env)
        self.assertIn("NOTION_PARENT_PAGE_ID", required_env)

    def test_github_section_has_prefix_status_and_required_env(self):
        github = self.defaults["github"]
        self.assertEqual(github["project_title_prefix"], "PSPO")
        self.assertIn("GITHUB_TOKEN", github["required_env"])
        for option in ("Backlog", "Sprint activo", "Bloqueada", "En progreso", "En revision", "Hecho"):
            self.assertIn(option, github["status_options"])


class TestMarketplaceJson(unittest.TestCase):

    def setUp(self):
        with open(os.path.join(PLUGIN_ROOT, ".claude-plugin", "marketplace.json"), encoding="utf-8") as f:
            self.marketplace = json.load(f)

    def test_has_plugins_array(self):
        self.assertIsInstance(self.marketplace["plugins"], list)
        self.assertGreater(len(self.marketplace["plugins"]), 0)

    def test_plugin_name_matches(self):
        self.assertEqual(self.marketplace["plugins"][0]["name"], "pspo-agent")


class TestMcpJson(unittest.TestCase):

    def setUp(self):
        with open(os.path.join(PLUGIN_ROOT, ".mcp.json"), encoding="utf-8") as f:
            self.mcp = json.load(f)["mcpServers"]

    def test_trello_client_uses_python(self):
        srv = self.mcp["trello-client"]
        self.assertIn("run-mcp.cmd", srv["command"])
        self.assertEqual(srv.get("args"), ["trello"])
        self.assertIn("notion-client", self.mcp)
        self.assertIn("github-client", self.mcp)

    def test_plugin_mcp_file_exists(self):
        path = os.path.join(PLUGIN_ROOT, ".mcp.json")
        self.assertTrue(os.path.exists(path), "Falta .mcp.json")

    def test_no_plugin_scoped_mcp_duplicate(self):
        plugin_scoped = os.path.join(PLUGIN_ROOT, ".claude-plugin", "mcp.json")
        self.assertFalse(os.path.exists(plugin_scoped),
                         "No debe existir .claude-plugin/mcp.json para evitar configuraciones MCP duplicadas")

    def test_no_inline_env_placeholders(self):
        srv = self.mcp["trello-client"]
        self.assertNotIn("env", srv,
                         ".mcp.json no debe inyectar placeholders; el launcher carga .env")

    def test_no_nodejs_reference(self):
        raw = json.dumps(self.mcp)
        self.assertNotIn("node", raw.lower())


class TestMcpServerExists(unittest.TestCase):

    def test_trello_mcp_py_exists(self):
        path = os.path.join(PLUGIN_ROOT, "servers", "trello-mcp.py")
        self.assertTrue(os.path.exists(path))

    def test_trello_mcp_launcher_exists(self):
        path = os.path.join(PLUGIN_ROOT, "servers", "trello-mcp-launcher.py")
        self.assertTrue(os.path.exists(path))

    def test_trello_fallback_exists(self):
        path = os.path.join(PLUGIN_ROOT, "servers", "trello-fallback.py")
        self.assertTrue(os.path.exists(path))

    def test_notion_fallback_exists(self):
        path = os.path.join(PLUGIN_ROOT, "servers", "notion-fallback.py")
        self.assertTrue(os.path.exists(path))

    def test_github_fallback_exists(self):
        path = os.path.join(PLUGIN_ROOT, "servers", "github-fallback.py")
        self.assertTrue(os.path.exists(path))

    def test_persist_active_skill_hook_exists(self):
        path = os.path.join(PLUGIN_ROOT, "hooks", "scripts", "persist-active-skill.py")
        self.assertTrue(os.path.exists(path))

    def test_publish_provider_helper_exists(self):
        path = os.path.join(PLUGIN_ROOT, "hooks", "scripts", "publish-provider.py")
        self.assertTrue(os.path.exists(path))

    def test_notion_fallback_command_is_documented_in_env_example(self):
        with open(os.path.join(PLUGIN_ROOT, ".env.example"), encoding="utf-8") as handle:
            content = handle.read()
        self.assertIn("NOTION_PROJECT_PAGE_ID", content)
        self.assertIn("NOTION_VISION_PAGE_ID", content)

    def test_github_variables_documented_in_env_example(self):
        with open(os.path.join(PLUGIN_ROOT, ".env.example"), encoding="utf-8") as handle:
            content = handle.read()
        for var in ("GITHUB_TOKEN", "GH_TOKEN", "GITHUB_PROJECT_NUMBER", "GITHUB_PROJECT_ID"):
            self.assertIn(var, content)

    def test_no_typescript_legacy(self):
        legacy = os.path.join(PLUGIN_ROOT, "servers", "trello-mcp")
        self.assertFalse(os.path.isdir(legacy),
                         "El directorio TypeScript legacy no deberia existir")


class TestTrelloMcpLauncher(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        launcher_path = os.path.join(PLUGIN_ROOT, "servers", "trello-mcp-launcher.py")
        spec = importlib.util.spec_from_file_location("trello_mcp_launcher", launcher_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        cls.launcher = module

    def test_placeholder_env_values_are_overridden_from_dotenv(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env_path = Path(tmpdir) / ".env"
            env_path.write_text(
                "TRELLO_API_KEY=abc123\n"
                "TRELLO_TOKEN=token456\n"
                "TRELLO_BOARD_ID=board789\n",
                encoding="utf-8",
            )
            original_cwd = os.getcwd()
            try:
                os.chdir(tmpdir)
                with mock.patch.dict(os.environ, {
                    "TRELLO_API_KEY": "${TRELLO_API_KEY}",
                    "TRELLO_TOKEN": "${TRELLO_TOKEN}",
                    "TRELLO_BOARD_ID": "${TRELLO_BOARD_ID}",
                }, clear=False):
                    self.launcher._load_project_env()
                    self.assertEqual(os.environ["TRELLO_API_KEY"], "abc123")
                    self.assertEqual(os.environ["TRELLO_TOKEN"], "token456")
                    self.assertEqual(os.environ["TRELLO_BOARD_ID"], "board789")
            finally:
                os.chdir(original_cwd)


if __name__ == "__main__":
    unittest.main()
