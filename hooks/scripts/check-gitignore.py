#!/usr/bin/env python3
"""PostToolUse: avisa si se escribe un .env que no esta cubierto por .gitignore."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from hook_io import emit_additional_context  # noqa: E402


def _normalize(path: str) -> str:
    return path.replace("\\", "/")


def _file_path(payload: dict) -> str:
    tool_input = payload.get("tool_input") or {}
    if isinstance(tool_input, dict):
        for key in ("file_path", "path"):
            value = tool_input.get(key)
            if isinstance(value, str) and value.strip():
                return value
    tool_response = payload.get("tool_response") or payload.get("tool_output") or {}
    if isinstance(tool_response, dict):
        for key in ("file_path", "path"):
            value = tool_response.get(key)
            if isinstance(value, str) and value.strip():
                return value
    return ""


def _gitignore_covers_env(gitignore_path: Path) -> bool:
    try:
        lines = gitignore_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line in {".env", "/.env", ".env*", "/.env*"}:
            return True
        if line.startswith(".env") or line.startswith("/.env"):
            return True
    return False


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0

    file_path = _normalize(_file_path(payload if isinstance(payload, dict) else {}))
    if not file_path:
        return 0
    basename = os.path.basename(file_path)
    if basename == ".env.example":
        return 0
    if basename != ".env" and not basename.startswith(".env."):
        return 0

    cwd = Path(str((payload or {}).get("cwd") or os.getcwd()))
    gitignore = cwd / ".gitignore"
    if not gitignore.is_file():
        emit_additional_context(
            "PostToolUse",
            f"Se ha escrito {basename} pero no existe .gitignore. "
            "Las credenciales podrian subirse al repositorio. Crea un .gitignore y anade '.env'.",
        )
        return 0
    if not _gitignore_covers_env(gitignore):
        emit_additional_context(
            "PostToolUse",
            f"Se ha escrito {basename} pero .env NO esta en .gitignore. "
            "Las credenciales podrian subirse al repositorio. Anade '.env' al fichero .gitignore.",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
