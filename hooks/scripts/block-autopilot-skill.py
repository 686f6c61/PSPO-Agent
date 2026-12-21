#!/usr/bin/env python3
"""PreToolUse (Skill): fuerza el carril de orquestacion de autopilot."""

from __future__ import annotations

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from hook_runtime import (  # noqa: E402
    clear_marker,
    compute_guard_state,
    cwd_of,
    emit_block,
    read_hook_payload,
    tool_input_of,
    write_marker,
)


REVIEW_SKILLS = {
    "pspo-agent:validate",
    "pspo-agent:audit",
    "pspo-agent:team",
    "pspo-agent:onboarding",
    "pspo-agent:assign",
    "pspo-agent:dependencies",
    "pspo-agent:sprint-plan",
    "pspo-agent:publish",
}
PLAN_SKILLS = {
    "pspo-agent:onboarding",
    "pspo-agent:team",
    "pspo-agent:assign",
    "pspo-agent:dependencies",
    "pspo-agent:sprint-plan",
    "pspo-agent:publish",
}


def main() -> int:
    payload = read_hook_payload()
    cwd = cwd_of(payload)
    tool_input = tool_input_of(payload)
    skill_name = str(tool_input.get("skill") or tool_input.get("name") or "")
    state = compute_guard_state(cwd, ensure_scaffold=True)
    phase = str(state.get("phase") or "")
    gate_status = str(state.get("gate_status") or "")
    branch_skill_file = str(state.get("branch_skill_file") or "")

    if phase == "product-ready" and skill_name == "pspo-agent:autopilot":
        if branch_skill_file:
            clear_marker(branch_skill_file)
        return 0

    if phase == "inactive":
        return 0
    if phase == "prepare-context":
        emit_block(
            "En /pspo-agent:autopilot no lances skills todavia. Primero usa "
            "Glob(\".pspo-agent/inbox/*\") para preparar el contexto runtime."
        )
        return 0
    if phase == "delegate-product-phase":
        if skill_name == "pspo-agent:product-phase":
            return 0
        emit_block(
            "Ya existe .pspo-agent/runtime/autopilot-context.md. La siguiente skill "
            "valida es Skill(\"pspo-agent:product-phase\")."
        )
        return 0
    if phase == "product-phase-active":
        emit_block(
            "La fase de producto sigue activa. No abras otra skill hasta que "
            "product-phase deje los artefactos de docs/ y marque su estado en runtime."
        )
        return 0

    if gate_status in {"", "pending"}:
        emit_block(
            "Autopilot ya termino la fase de producto. Antes de abrir otra skill debes "
            "resolver la gate final con AskUserQuestion y elegir 'Revisar historias' o "
            "'Planificar y publicar'."
        )
        return 0
    if gate_status == "review":
        if skill_name in REVIEW_SKILLS:
            if branch_skill_file:
                write_marker(branch_skill_file, skill_name)
            return 0
        emit_block(
            "La rama elegida es 'Revisar historias'. No vuelvas a product-phase ni abras "
            "skills laterales. La continuacion valida empieza en Skill(\"pspo-agent:validate\")."
        )
        return 0
    if gate_status == "plan-publish":
        if skill_name in PLAN_SKILLS:
            if branch_skill_file:
                write_marker(branch_skill_file, skill_name)
            return 0
        emit_block(
            "La rama elegida es 'Planificar y publicar'. No vuelvas a product-phase ni "
            "abras validate. La continuacion valida es onboarding/team si faltan "
            "prerequisitos y luego assign -> dependencies -> sprint-plan -> publish."
        )
        return 0
    if gate_status == "done":
        if branch_skill_file:
            clear_marker(branch_skill_file)
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
