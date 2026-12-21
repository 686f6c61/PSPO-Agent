"""Resiliencia de runtime, headless y humo de instaladores."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.dirname(__file__))
from hook_invoke import run_hook  # noqa: E402

STOP_HOOK = os.path.join(PLUGIN_ROOT, "hooks", "scripts", "autopilot-stop.py")


def _ready_product(tmpdir):
    runtime_dir = os.path.join(tmpdir, ".pspo-agent", "runtime")
    docs_dir = os.path.join(tmpdir, "docs")
    historias_dir = os.path.join(docs_dir, "historias")
    os.makedirs(runtime_dir)
    os.makedirs(historias_dir)
    Path(runtime_dir, "autopilot-context.md").write_text("# Contexto nino\n", encoding="utf-8")
    Path(runtime_dir, "product-phase.status").write_text("done\n", encoding="utf-8")
    Path(runtime_dir, "final-gate.status").write_text("pending\n", encoding="utf-8")
    for name in ("analisis-requisitos.md", "backlog.md", "auditoria-hu.md"):
        Path(docs_dir, name).write_text("# ok\n", encoding="utf-8")
    Path(historias_dir, "HU-01-login.md").write_text("# HU-01 · Acceso\n", encoding="utf-8")


class TestRuntimeResilience(unittest.TestCase):
    def test_corrupted_runtime_json_does_not_crash_stop_hook(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            os.makedirs(os.path.join(tmpdir, ".pspo-agent", "inbox"))
            runtime = os.path.join(tmpdir, ".pspo-agent", "runtime")
            os.makedirs(runtime)
            Path(runtime, "stop-hook-retries.json").write_text("{truncado", encoding="utf-8")
            result = run_hook(STOP_HOOK, json.dumps({"cwd": tmpdir}))
            self.assertEqual(result.returncode, 0)
            self.assertIn("decision", result.stdout)

    def test_plugin_option_headless_allows_stop(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _ready_product(tmpdir)
            env = os.environ.copy()
            env["CLAUDE_PLUGIN_OPTION_HEADLESS"] = "yes"
            result = run_hook(STOP_HOOK, json.dumps({"cwd": tmpdir}), env=env)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout.strip(), "")

    def test_hooks_normalize_windows_paths(self):
        content = Path(PLUGIN_ROOT, "hooks", "scripts", "hook_runtime.py").read_text(encoding="utf-8")
        self.assertIn("replace(\"\\\\\", \"/\")", content)
        self.assertIn('encoding="utf-8"', content)


class TestInstallerSmoke(unittest.TestCase):
    def test_install_scripts_exist_and_mention_version(self):
        for name in ("install.sh", "install.ps1", "uninstall.sh", "uninstall.ps1"):
            text = Path(PLUGIN_ROOT, name).read_text(encoding="utf-8")
            self.assertIn("3.1.0", text)
        ps1 = Path(PLUGIN_ROOT, "install.ps1").read_text(encoding="utf-8")
        self.assertIn("py", ps1)
        self.assertIn("3, 10", ps1)

    def test_run_hook_and_run_mcp_wrappers_are_executable(self):
        for rel in ("hooks/run-hook.cmd", "servers/run-mcp.cmd"):
            path = os.path.join(PLUGIN_ROOT, rel)
            self.assertTrue(os.access(path, os.X_OK), rel)
            text = Path(path).read_text(encoding="utf-8")
            self.assertIn("py -3", text)
            self.assertIn("version_info >= (3, 10)", text)

    def test_temp_dir_install_scripts_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            copies = []
            for name in ("install.sh", "uninstall.sh", "install.ps1", "uninstall.ps1"):
                source = Path(PLUGIN_ROOT, name).read_text(encoding="utf-8").replace("\r\n", "\n")
                copy = Path(tmpdir) / name
                copy.write_text(source, encoding="utf-8", newline="\n")
                restored = copy.read_text(encoding="utf-8")
                self.assertIn("3.1.0", restored)
                copies.append(copy)
            if os.name == "nt":
                return
            for copy in copies:
                if copy.suffix != ".sh":
                    continue
                result = subprocess.run(
                    ["bash", "-n", str(copy)],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


class TestLauncherE2E(unittest.TestCase):
    def _speak(self, launcher, env, messages):
        proc = subprocess.Popen(
            [sys.executable, os.path.join(PLUGIN_ROOT, "servers", launcher)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        try:
            for message in messages:
                body = json.dumps(message, ensure_ascii=False).encode("utf-8")
                proc.stdin.write(body + b"\n")
            proc.stdin.close()
            raw = proc.stdout.read().decode("utf-8")
            if proc.stderr:
                proc.stderr.read()
            proc.wait(timeout=15)
        finally:
            if proc.stdout:
                proc.stdout.close()
            if proc.stderr:
                proc.stderr.close()
            if proc.poll() is None:
                proc.kill()
        lines = [json.loads(line) for line in raw.splitlines() if line.strip()]
        return lines

    def test_notion_launcher_missing_credentials_is_error(self):
        env = os.environ.copy()
        env.pop("NOTION_TOKEN", None)
        lines = self._speak("notion-mcp-launcher.py", env, [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "verify-credentials", "arguments": {}}},
        ])
        self.assertEqual(lines[0]["result"]["serverInfo"]["name"], "notion-client")
        self.assertTrue(lines[1]["result"]["isError"])

    def test_github_launcher_lists_tools_without_credentials(self):
        env = os.environ.copy()
        env.pop("GITHUB_TOKEN", None)
        env.pop("GH_TOKEN", None)
        env["PATH"] = "/usr/bin:/bin"
        lines = self._speak("github-mcp-launcher.py", env, [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        ])
        names = {tool["name"] for tool in lines[1]["result"]["tools"]}
        self.assertIn("sync-stories", names)
        self.assertIn("get-sprint-status", names)

    def test_run_hook_executes_python_hook(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            result = run_hook(
                os.path.join(PLUGIN_ROOT, "hooks", "scripts", "block-autopilot-trello.py"),
                json.dumps({"cwd": tmpdir, "tool_name": "mcp__trello-client__create-cards"}),
            )
            self.assertEqual(result.returncode, 0)
