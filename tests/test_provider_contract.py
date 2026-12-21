"""Contrato multi-proveedor: mismas HU, alta idempotente y estado de sprint."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SERVERS = os.path.join(os.path.dirname(__file__), "..", "servers")
import sys
sys.path.insert(0, SERVERS)

import importlib.util  # noqa: E402

import story_parser  # noqa: E402


def _load(name, filename):
    path = os.path.join(SERVERS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


github_mcp = _load("github_mcp", "github-mcp.py")
notion_mcp = _load("notion_mcp", "notion-mcp.py")


HU = """# HU-07 · Pedido

| Campo | Valor |
|-------|-------|
| ID | HU-07 |
| Prioridad | Media |
| Estimacion | S |
| Estado | Hecho |
| Dependencias | ninguna |

## Resumen

El cliente confirma el pedido.
"""


class TestMultiProviderContract(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        stories = Path(self.tmpdir.name) / "docs" / "historias"
        stories.mkdir(parents=True)
        (stories / "HU-07.md").write_text(HU, encoding="utf-8")
        self.stories = stories

    def test_local_parse_is_stable_across_providers(self):
        parsed = story_parser.parse_story_markdown({"filePath": str(self.stories / "HU-07.md")})
        self.assertEqual(parsed["storyId"], "HU-07")
        self.assertEqual(parsed["state"], "Hecho")

    def test_notion_sync_is_idempotent(self):
        calls = []

        def fake_sync(args):
            calls.append(args)
            return {"ok": True, "created": [] if calls else ["HU-07"], "updated": ["HU-07"] if len(calls) > 1 else []}

        with mock.patch.object(notion_mcp.FALLBACK, "sync_stories_from_folder", side_effect=fake_sync):
            first = notion_mcp.sync_stories({"storiesDir": str(self.stories)})
            second = notion_mcp.sync_stories({"storiesDir": str(self.stories)})
        self.assertTrue(first["ok"])
        self.assertEqual(second["updated"], ["HU-07"])
        self.assertEqual(len(calls), 2)

    def test_github_sprint_status_uses_remote_items(self):
        item = {
            "id": "PVTI_1",
            "content": {"title": "HU-07 · Pedido"},
            "fields": [{"name": "Status", "value": "Hecho"}],
        }
        with mock.patch.object(github_mcp, "_credentials_ready", return_value=True), \
             mock.patch.object(github_mcp.FALLBACK, "_resolve_project_id", return_value="PVT_1"), \
             mock.patch.object(github_mcp.FALLBACK, "_list_project_items", return_value=[item]):
            status = github_mcp.get_sprint_status({"cwd": self.tmpdir.name})
        self.assertEqual(status["provider"], "github")
        self.assertEqual(status["stories"][0]["storyId"], "HU-07")
        self.assertEqual(status["stories"][0]["status"], "Hecho")
        self.assertEqual(status["stories"][0]["dodPercent"], 100)

    def test_notion_sprint_status_without_credentials_stays_local(self):
        with mock.patch.object(notion_mcp, "_credentials_ready", return_value=False):
            status = notion_mcp.get_sprint_status({"cwd": self.tmpdir.name})
        self.assertTrue(status["ok"])
        self.assertEqual(status["stories"][0]["status"], "Hecho")
        self.assertEqual(status["stories"][0]["dodPercent"], 100)


class TestMcpMissingCredentials(unittest.TestCase):
    def test_notion_tool_call_is_error_without_token(self):
        env = os.environ.copy()
        env.pop("NOTION_TOKEN", None)
        server = notion_mcp.MCPServer(
            server_name="notion-client",
            server_version="3.1.0",
            tools=notion_mcp.TOOLS,
            credentials_ready=lambda: False,
            missing_credentials_message=notion_mcp.MISSING,
            invoke=notion_mcp.invoke,
        )
        response = server._call_tool(1, "verify-credentials", {})
        self.assertTrue(response["result"]["isError"])
        self.assertIn("NOTION_TOKEN", response["result"]["content"][0]["text"])

    def test_github_initialize_negotiates_protocol(self):
        server = github_mcp.MCPServer(
            server_name="github-client",
            server_version="3.1.0",
            tools=github_mcp.TOOLS,
            credentials_ready=lambda: False,
            missing_credentials_message=github_mcp.MISSING,
            invoke=github_mcp.invoke,
        )
        response = server._handle({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05"},
        })
        self.assertEqual(response["result"]["protocolVersion"], "2024-11-05")
        listed = server._handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        names = {tool["name"] for tool in listed["result"]["tools"]}
        self.assertIn("sync-stories", names)
        self.assertIn("get-sprint-status", names)
        annotations = listed["result"]["tools"][0]["annotations"]
        self.assertIn("readOnlyHint", annotations)
        self.assertTrue(json.dumps(listed, ensure_ascii=False))
