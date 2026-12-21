#!/usr/bin/env python3
"""Gate PreToolUse: exige credenciales de Trello antes de llamar al MCP."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from hook_io import emit_pretool_deny  # noqa: E402


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        key, value = line.split("=", 1)
        key = key.strip()
        if key:
            values[key] = _strip_quotes(value)
    return values


def _project_dir(payload: dict) -> Path:
    cwd = payload.get("cwd") or payload.get("tool_input", {}).get("cwd") or os.getcwd()
    return Path(str(cwd)).resolve()


def _credential(name: str, env_values: dict[str, str]) -> str:
    runtime = (os.environ.get(name) or "").strip()
    if runtime and not (runtime.startswith("${") and runtime.endswith("}")):
        return runtime
    return (env_values.get(name) or "").strip()


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}

    project_dir = _project_dir(payload if isinstance(payload, dict) else {})
    env_values = _parse_env_file(project_dir / ".env")
    api_key = _credential("TRELLO_API_KEY", env_values)
    token = _credential("TRELLO_TOKEN", env_values)

    if api_key and token:
        return 0

    missing = []
    if not api_key:
        missing.append("TRELLO_API_KEY")
    if not token:
        missing.append("TRELLO_TOKEN")
    reason = (
        "Faltan credenciales de Trello (" + ", ".join(missing) + "). "
        "Define las variables de entorno o el fichero .env del proyecto, "
        "o ejecuta /pspo-agent:onboarding."
    )
    emit_pretool_deny(reason)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
