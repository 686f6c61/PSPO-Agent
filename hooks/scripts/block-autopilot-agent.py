#!/usr/bin/env python3
"""PreToolUse (Agent|Task): restringe delegaciones durante autopilot/onboarding."""

from __future__ import annotations

import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from hook_runtime import (  # noqa: E402
    compute_guard_state,
    cwd_of,
    emit_block,
    read_hook_payload,
    tool_input_of,
)


def main() -> int:
    payload = read_hook_payload()
    cwd = cwd_of(payload)
    tool_name = str(payload.get("tool_name") or "")
    tool_input = tool_input_of(payload)
    payload_lower = json.dumps(tool_input, ensure_ascii=False).lower()
    state = compute_guard_state(cwd, ensure_scaffold=True)
    phase = str(state.get("phase") or "")
    active_skill = str(state.get("active_skill") or "")
    publish_provider = str(state.get("publish_provider") or "")
    provider_needs_choice = bool(state.get("publish_provider_needs_choice"))
    gate_status = str(state.get("gate_status") or "")
    branch_skill = str(state.get("branch_skill") or "")

    if phase == "inactive":
        if active_skill == "pspo-agent:onboarding":
            if provider_needs_choice or not publish_provider:
                emit_block(
                    "En /pspo-agent:onboarding no uses "
                    f"{tool_name} para descubrir estado. La ruta valida empieza por "
                    "trello-fallback/notion-fallback/github-fallback env-status y "
                    ".pspo-agent/runtime/publish-provider.py."
                )
                return 0
            if publish_provider in {"notion", "github", "local"}:
                emit_block(
                    f"En /pspo-agent:onboarding con proveedor {publish_provider} no uses "
                    f"{tool_name}. La ruta valida es Bash con notion-fallback.sh o "
                    "github-fallback.sh o .pspo-agent/runtime/publish-provider.py; "
                    "no delegues a agentes genericos."
                )
                return 0
            if "publisher" in payload_lower:
                return 0
            emit_block(
                f"En /pspo-agent:onboarding con proveedor Trello no uses {tool_name} "
                "genericos ni exploradores. La unica delegacion valida es `Task` con "
                "`publisher` para verify-credentials, create-board y configuracion del tablero."
            )
            return 0
        return 0

    if phase == "product-phase-active":
        emit_block(
            f"Durante product-phase no uses {tool_name}. Redacta y persiste analisis, "
            "vision, backlog, HUs y auditoria directamente con Write/Edit en esta misma sesion."
        )
        print("Secuencia valida durante product-phase:", file=sys.stderr)
        print("  Read/Glob puntuales -> Write/Edit de docs/ y runtime", file=sys.stderr)
        print("  Sin Agent, sin Task y sin volver a la inbox", file=sys.stderr)
        return 0

    if phase == "product-ready":
        if gate_status == "plan-publish" and branch_skill == "pspo-agent:onboarding":
            if provider_needs_choice or not publish_provider:
                emit_block(
                    "Durante onboarding desde autopilot primero resuelve el proveedor remoto. "
                    f"No uses {tool_name} todavia: la ruta valida es "
                    "trello-fallback/notion-fallback/github-fallback env-status y "
                    ".pspo-agent/runtime/publish-provider.py."
                )
                return 0
            if publish_provider == "notion":
                emit_block(
                    "Durante onboarding Notion desde autopilot no uses "
                    f"{tool_name}. La ruta valida es notion-fallback.sh verify-credentials "
                    "-> retrieve-page -> create-project -> save-project-targets."
                )
                return 0
            if publish_provider == "github":
                emit_block(
                    "Durante onboarding GitHub Projects desde autopilot no uses "
                    f"{tool_name}. La ruta valida es github-fallback.sh verify-credentials "
                    "-> create-project -> save-project-targets."
                )
                return 0
            if publish_provider == "local":
                emit_block(
                    f"Con proveedor local no uses {tool_name} durante onboarding. "
                    "No hay onboarding remoto: continua con team/assign/dependencies/"
                    "sprint-plan/publish local."
                )
                return 0
            if "publisher" in payload_lower and "list-boards" in payload_lower:
                emit_block(
                    "En onboarding desde autopilot no listes tableros ni pidas eleccion "
                    "al usuario. Usa el agente publisher para create-board con "
                    "'{nombre_proyecto} - Backlog', luego manage-lists, manage-labels y "
                    "guardado de TRELLO_BOARD_ID."
                )
                return 0
            if "publisher" in payload_lower:
                return 0
            emit_block(
                "Durante onboarding Trello desde autopilot no uses "
                f"{tool_name} genericos ni exploradores. La unica delegacion valida es "
                "el agente publisher para verify-credentials, create-board y "
                "configuracion del tablero."
            )
            return 0
        return 0

    emit_block(
        f"En /pspo-agent:autopilot no se permite lanzar {tool_name} directamente. "
        "Encadena primero Skill(\"pspo-agent:product-phase\"); esa skill es la unica "
        "que puede delegar la fase de producto."
    )
    print("Secuencia valida:", file=sys.stderr)
    print("  pspo-agent:product-phase", file=sys.stderr)
    print("  -> gate final -> validate o assign/dependencies/sprint-plan/publish", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
