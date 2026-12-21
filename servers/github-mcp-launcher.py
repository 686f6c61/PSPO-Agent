#!/usr/bin/env python3
"""Carga .env del proyecto y arranca el servidor MCP de GitHub Projects."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SERVERS_DIR = Path(__file__).resolve().parent
if str(SERVERS_DIR) not in sys.path:
    sys.path.insert(0, str(SERVERS_DIR))

import story_parser  # noqa: E402


def _load_server_main():
    server_path = SERVERS_DIR / "github-mcp.py"
    spec = importlib.util.spec_from_file_location("github_mcp_server", server_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"No se pudo cargar el servidor MCP desde {server_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.main


def main() -> None:
    story_parser.load_project_env()
    _load_server_main()()


if __name__ == "__main__":
    main()
