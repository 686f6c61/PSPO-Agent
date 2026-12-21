#!/usr/bin/env python3
"""PreToolUse: bloquea lecturas/ediciones de .env y avisa sobre ficheros sensibles."""

from __future__ import annotations

import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from hook_io import emit_additional_context, emit_pretool_deny  # noqa: E402

ENV_BLOCK_MESSAGE = (
    "No leas .env en crudo: expone secretos en el historial. Usa Bash con los helpers oficiales: "
    ".pspo-agent/runtime/trello-fallback.sh env-status --pretty, "
    ".pspo-agent/runtime/notion-fallback.sh env-status --pretty, "
    ".pspo-agent/runtime/github-fallback.sh env-status --pretty o "
    ".pspo-agent/runtime/publish-provider.py ."
)
SENSITIVE_WARNING = (
    "[pspo-agent] Aviso: lectura de fichero sensible detectada. "
    "No muestres ni copies valores de API keys, tokens o credenciales en la conversacion."
)


def _normalize(path: str) -> str:
    return path.replace("\\", "/").strip()


def _collect_targets(tool_input: dict) -> list[str]:
    values: list[str] = []
    for key in ("file_path", "path", "notebook_path", "pattern", "glob"):
        value = tool_input.get(key)
        if isinstance(value, str) and value.strip():
            values.append(value)
    for key in ("paths",):
        value = tool_input.get(key)
        if isinstance(value, list):
            values.extend(str(item) for item in value)
    return values


def _is_env_path(path: str) -> bool:
    normalized = _normalize(path).lower()
    base = os.path.basename(normalized)
    if base == ".env.example":
        return False
    return base == ".env" or base.startswith(".env.")


def _is_sensitive(path: str) -> bool:
    normalized = _normalize(path).lower()
    return any(token in normalized for token in ("credentials", "secret", "token"))


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0

    tool_input = payload.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        tool_input = {}
    targets = _collect_targets(tool_input)
    if not targets:
        return 0

    if any(_is_env_path(target) for target in targets):
        emit_pretool_deny(ENV_BLOCK_MESSAGE)
        return 0

    if any(_is_sensitive(target) for target in targets):
        emit_additional_context("PreToolUse", SENSITIVE_WARNING)
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
