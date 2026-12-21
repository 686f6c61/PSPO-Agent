"""Contrato del parser compartido de historias y .env."""
import os
import tempfile
import unittest

from pathlib import Path
import sys

SERVERS = os.path.join(os.path.dirname(__file__), "..", "servers")
sys.path.insert(0, SERVERS)

import story_parser  # noqa: E402


HU = """# HU-01 · Acceso con acentos

| Campo | Valor |
|-------|-------|
| ID | HU-01 |
| Prioridad | Alta |
| Estimacion | M (4h) |
| Estado | En progreso |
| Asignado a | Ana García (ana@example.com) |
| Dependencias | HU-02, ninguna |

## Resumen

El usuario inicia sesion con contrasena valida.
"""


class TestStoryParser(unittest.TestCase):
    def test_parses_spanish_story_and_dependencies(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "HU-01.md"
            path.write_text(HU, encoding="utf-8")
            parsed = story_parser.parse_story_markdown({"filePath": str(path)})
        self.assertEqual(parsed["storyId"], "HU-01")
        self.assertEqual(parsed["priority"], "Alta")
        self.assertEqual(parsed["size"], "M")
        self.assertEqual(parsed["hours"], 4.0)
        self.assertEqual(parsed["assignedEmail"], "ana@example.com")
        self.assertEqual(parsed["dependencyStoryIds"], ["HU-02"])
        self.assertIn("contrasena", parsed["summary"])

    def test_malformed_env_does_not_raise(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env_path = Path(tmpdir) / ".env"
            env_path.write_text("SIN_IGUAL\nNOTION_TOKEN=\"ntn_ok\"\n", encoding="utf-8")
            values = story_parser.parse_env_file(env_path)
        self.assertEqual(values["NOTION_TOKEN"], "ntn_ok")
        self.assertNotIn("SIN_IGUAL", values)

    def test_report_uses_utf8(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            report = Path(tmpdir) / "docs" / "publish-report.md"
            story_parser.write_markdown_report(report, "Informe con nino y senal")
            self.assertIn("nino", report.read_text(encoding="utf-8"))
