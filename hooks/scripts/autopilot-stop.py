#!/usr/bin/env python3
"""Bloquea el Stop prematuro durante /pspo-agent:autopilot."""

from __future__ import annotations

import importlib.util
import json
import os
import sys


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
GUARD_PATH = os.path.join(SCRIPT_DIR, "autopilot-guard.py")
MAX_STOP_RETRIES = 3
RETRY_FILE_NAME = "stop-hook-retries.json"


def _load_guard():
    spec = importlib.util.spec_from_file_location("autopilot_guard", GUARD_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes"}


def _headless_enabled() -> bool:
    if _truthy(os.environ.get("PSPO_HEADLESS", "")):
        return True
    if _truthy(os.environ.get("CLAUDE_PLUGIN_OPTION_HEADLESS", "")):
        return True
    return "--headless" in sys.argv


def _retry_path(cwd: str) -> str:
    return os.path.join(cwd, ".pspo-agent", "runtime", RETRY_FILE_NAME)


def _load_retries(cwd: str) -> dict:
    path = _retry_path(cwd)
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _save_retries(cwd: str, data: dict) -> None:
    path = _retry_path(cwd)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def _build_reason(state: dict[str, object], headless: bool) -> str:
    phase = state.get("phase", "inactive")
    next_action = state.get("next_action", "")
    gate_status = str(state.get("gate_status", "") or "").strip().lower()
    branch_skill = str(state.get("branch_skill", "") or "").strip()
    next_review_skill = str(state.get("next_review_skill", "") or "").strip()
    next_plan_publish_skill = str(
        state.get("next_plan_publish_skill", "") or ""
    ).strip()

    if phase == "prepare-context":
        return (
            "Autopilot no puede detenerse todavia. La inbox existe pero aun no se ha "
            "materializado el contexto runtime.\n\n"
            f"Siguiente accion valida: {next_action}"
        )
    if phase == "delegate-product-phase":
        return (
            "Autopilot ya tiene `.pspo-agent/runtime/autopilot-context.md` y no debe "
            "terminar antes de lanzar la skill no interactiva de producto.\n\n"
            f"Siguiente accion valida: {next_action}"
        )
    if phase == "product-phase-active":
        return (
            "La fase de producto sigue activa y no puede cerrarse hasta dejar "
            "`docs/analisis-requisitos.md`, `docs/vision.md`, `docs/backlog.md`, "
            "`docs/historias/HU-*.md` y `docs/auditoria-hu.md` persistidos.\n\n"
            f"Siguiente accion valida: {next_action}"
        )
    if phase == "product-ready":
        if gate_status == "review" and not branch_skill:
            return (
                "La gate final ya esta resuelta en 'Revisar historias', pero aun no se "
                "ha abierto la skill hija.\n\n"
                f'Siguiente accion valida: Skill("{next_review_skill}")'
            )
        if gate_status == "plan-publish" and not branch_skill:
            return (
                "La gate final ya esta resuelta en 'Planificar y publicar', pero aun "
                "no se ha abierto la skill operacional correspondiente.\n\n"
                f'Siguiente accion valida: Skill("{next_plan_publish_skill}")'
            )
        if headless:
            return (
                "Autopilot headless ya dejo los artefactos listos. No uses "
                "AskUserQuestion. Continua automaticamente por la rama "
                "'Planificar y publicar' o cierra con un resumen estructurado.\n\n"
                f"Siguiente accion valida: {next_action or 'Skill(\"pspo-agent:team\")'}"
            )
        return (
            "Autopilot ya dejo los artefactos listos, pero aun no ha abierto la "
            "gate final interactiva.\n\n"
            "Antes de detenerte debes usar AskUserQuestion con estas dos opciones:\n"
            '- "Revisar historias"\n'
            '- "Planificar y publicar"\n\n'
            "Formato valido:\n"
            "AskUserQuestion({questions:[{question:\"Autopilot ha terminado la fase de "
            "producto. Que quieres hacer ahora?\",header:\"Autopilot\",options:[{label:"
            "\"Revisar historias\",description:\"Abrir validacion antes de planificar o "
            "publicar.\"},{label:\"Planificar y publicar\",description:\"Usar CSV "
            "compatible si existe, planificar sprint y publicar en Trello con resumen + "
            "adjunto .md.\"}],multiSelect:false}]})\n\n"
            f"Siguiente accion valida: {next_action}"
        )
    return ""


def _emit_block(reason: str) -> None:
    print(json.dumps({
        "decision": "block",
        "reason": reason,
        "hookSpecificOutput": {
            "hookEventName": "Stop",
            "additionalContext": reason,
        },
    }, ensure_ascii=False))


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}

    cwd = os.path.abspath(data.get("cwd") or os.getcwd())
    guard = _load_guard()
    state = guard.compute_state(cwd, ensure_scaffold=True)
    phase = str(state.get("phase", "inactive") or "inactive")
    gate_status = str(state.get("gate_status", "") or "").strip().lower()
    branch_skill = str(state.get("branch_skill", "") or "").strip()
    headless = _headless_enabled()
    stop_hook_active = bool(data.get("stop_hook_active"))

    if phase == "inactive":
        return 0
    if phase == "product-ready" and gate_status == "done":
        return 0
    if phase == "product-ready" and gate_status in {"review", "plan-publish"} and branch_skill:
        return 0
    if headless and phase == "product-ready" and gate_status in {"", "pending", "done"}:
        return 0

    reason = _build_reason(state, headless=headless)
    if not reason:
        return 0

    retries = _load_retries(cwd)
    phase_retries = int(retries.get(phase, 0) or 0)
    if stop_hook_active:
        phase_retries += 1
        retries[phase] = phase_retries
        retries["last_reason"] = reason
        _save_retries(cwd, retries)
        if phase_retries >= MAX_STOP_RETRIES:
            diagnostic = (
                f"Autopilot alcanzo el limite de {MAX_STOP_RETRIES} reintentos "
                f"del hook Stop en la fase '{phase}'. Se permite detener para evitar "
                f"un bucle infinito. Ultimo diagnostico: {reason}"
            )
            print(diagnostic, file=sys.stderr)
            return 0

    _emit_block(reason)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
