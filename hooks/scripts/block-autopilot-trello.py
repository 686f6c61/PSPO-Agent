#!/usr/bin/env python3
"""PreToolUse: evita que autopilot toque el proveedor remoto antes de producto."""

from __future__ import annotations

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from hook_runtime import compute_guard_state, cwd_of, emit_block, read_hook_payload  # noqa: E402


def main() -> int:
    payload = read_hook_payload()
    cwd = cwd_of(payload)
    tool_name = str(payload.get("tool_name") or "")
    state = compute_guard_state(cwd, ensure_scaffold=True)
    phase = str(state.get("phase") or "")
    if phase in {"inactive", "product-ready"}:
        return 0
    emit_block(
        "En /pspo-agent:autopilot Trello va despues de la fase de producto. "
        "Termina primero con Skill(\"pspo-agent:product-phase\") y deja backlog + HU "
        "individuales antes de onboarding o publish."
    )
    print(f"Tool bloqueada: {tool_name}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
