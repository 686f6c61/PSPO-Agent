#!/usr/bin/env python3
"""Helpers para emitir el contrato JSON oficial de hooks de Claude Code."""

from __future__ import annotations

import json
import sys


def emit_pretool_deny(reason: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }, ensure_ascii=False))


def emit_additional_context(event_name: str, context: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": event_name,
            "additionalContext": context,
        }
    }, ensure_ascii=False))


def main() -> int:
    if len(sys.argv) < 3:
        print("Uso: hook_io.py deny|context <mensaje> [evento]", file=sys.stderr)
        return 1
    action = sys.argv[1]
    message = sys.argv[2]
    if action == "deny":
        emit_pretool_deny(message)
        return 0
    if action == "context":
        event_name = sys.argv[3] if len(sys.argv) > 3 else "PostToolUse"
        emit_additional_context(event_name, message)
        return 0
    print(f"Accion no soportada: {action}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
