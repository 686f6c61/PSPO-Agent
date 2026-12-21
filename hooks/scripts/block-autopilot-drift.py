#!/usr/bin/env python3
"""PreToolUse: bloquea desvios laterales durante autopilot y skills de arranque."""

from __future__ import annotations

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from hook_runtime import (  # noqa: E402
    compute_guard_state,
    cwd_of,
    emit_block,
    load_module,
    normalize_path,
    read_hook_payload,
    tool_input_of,
)


def _joined_values(tool_input: dict) -> str:
    values = [
        tool_input.get("path") or "",
        tool_input.get("file_path") or "",
        tool_input.get("pattern") or "",
        tool_input.get("query") or "",
    ]
    return "\n".join(str(value) for value in values if value)


def main() -> int:
    payload = read_hook_payload()
    cwd = cwd_of(payload)
    tool_name = str(payload.get("tool_name") or "")
    tool_input = tool_input_of(payload)
    state = compute_guard_state(cwd, ensure_scaffold=True)
    phase = str(state.get("phase") or "")
    active_skill = str(state.get("active_skill") or "")
    start_bootstrap = str(state.get("start_bootstrap") or "")
    onboarding_bootstrap = str(state.get("onboarding_bootstrap") or "")
    gate_status = str(state.get("gate_status") or "")
    branch_skill = str(state.get("branch_skill") or "")
    next_review_skill = str(state.get("next_review_skill") or "")
    next_plan_publish_skill = str(state.get("next_plan_publish_skill") or "")
    publish_provider = str(state.get("publish_provider") or "")
    provider_needs_choice = bool(state.get("publish_provider_needs_choice"))
    is_autopilot_entry = (not active_skill) or active_skill == "pspo-agent:autopilot"

    normalized_cwd = normalize_path(cwd)
    normalized_values = normalize_path(_joined_values(tool_input))
    normalized_runtime = f"{normalized_cwd}/.pspo-agent/runtime/autopilot-context.md"
    normalized_inbox_prefix = f"{normalized_cwd}/.pspo-agent/inbox"
    runtime_hint = ".pspo-agent/runtime/autopilot-context.md"
    runtime_prefix_hint = ".pspo-agent/runtime/"
    inbox_hint = ".pspo-agent/inbox"
    inbox_glob_hint = ".pspo-agent/inbox/*"
    env_hint = ".env"
    env_example_hint = ".env.example"
    gitignore_hint = ".gitignore"
    settings_hint = ".claude/settings.local.json"
    docs_vision_hint = "docs/vision.md"
    docs_backlog_hint = "docs/backlog.md"
    docs_analysis_hint = "docs/analisis-requisitos.md"
    docs_audit_hint = "docs/auditoria-hu.md"
    docs_stories_hint = "docs/historias/hu-"

    if phase == "prepare-context":
        try:
            bootstrap = load_module("autopilot-bootstrap.py", "autopilot_bootstrap")
            bootstrap.bootstrap_context(cwd)
        except Exception:
            pass

    if phase == "inactive":
        if active_skill == "pspo-agent:start":
            if start_bootstrap != "done":
                emit_block(
                    "En /pspo-agent:start no explores el workspace ni uses ToolSearch todavia. "
                    "Primera accion valida: Bash(\".pspo-agent/runtime/trello-fallback.sh env-status --pretty\"), "
                    "Bash(\".pspo-agent/runtime/notion-fallback.sh env-status --pretty\") o "
                    "Bash(\".pspo-agent/runtime/publish-provider.py .\")."
                )
                return 0
            if tool_name in {"ToolSearch", "TodoWrite"}:
                emit_block(
                    "En /pspo-agent:start no uses ToolSearch ni TodoWrite. Tras env-status y "
                    "publish-provider, continua con publisher o trello-fallback para Trello, "
                    "notion-fallback para Notion, o con globs concretos del proyecto."
                )
                return 0
            if tool_name == "Glob":
                allowed = (
                    "docs/historias/hu-" in normalized_values
                    or "*.csv" in normalized_values
                    or "docs/asignaciones.md" in normalized_values
                    or "docs/dependencias.md" in normalized_values
                    or "docs/sprint-plan.md" in normalized_values
                    or "docs/vision.md" in normalized_values
                )
                if not allowed:
                    emit_block(
                        "En /pspo-agent:start solo puedes usar globs acotados del proyecto "
                        "(HU-*.md, *.csv, asignaciones, dependencias, sprint-plan, vision) "
                        "despues de env-status."
                    )
                    return 0
        if active_skill == "pspo-agent:onboarding":
            if onboarding_bootstrap != "done":
                emit_block(
                    "En /pspo-agent:onboarding no explores rutas laterales todavia. Primera "
                    "accion valida: Bash(\".pspo-agent/runtime/trello-fallback.sh env-status --pretty\"), "
                    "Bash(\".pspo-agent/runtime/notion-fallback.sh env-status --pretty\") o "
                    "Bash(\".pspo-agent/runtime/publish-provider.py .\")."
                )
                return 0
            if tool_name in {"ToolSearch", "TodoWrite"}:
                emit_block(
                    "En /pspo-agent:onboarding no uses ToolSearch ni TodoWrite. Tras env-status "
                    "y publish-provider, sigue por el carril oficial del proveedor: "
                    "publisher/trello-fallback para Trello o notion-fallback para Notion."
                )
                return 0
        if active_skill == "pspo-agent:publish":
            if tool_name in {"ToolSearch", "TodoWrite"}:
                emit_block(
                    "En /pspo-agent:publish no uses ToolSearch ni TodoWrite. Lee solo "
                    "docs/backlog.md, docs/vision.md, docs/historias/HU-*.md y usa "
                    "publish-provider/env-status si necesitas estado remoto."
                )
                return 0
            if tool_name in {"Glob", "Read"} and (
                ".claude/" in normalized_values
                or ".local.md" in normalized_values
                or "claude.md" in normalized_values
            ):
                emit_block(
                    "En /pspo-agent:publish no uses .claude, *.local.md ni CLAUDE.md como "
                    "fuente de verdad. Publica solo desde docs/, publish-provider y los wrappers oficiales."
                )
                return 0
        if tool_name == "Glob":
            if (
                ".claude/pspo-agent" in normalized_values
                or (".claude/" in normalized_values and ".local.md" in normalized_values)
                or "docs/product/" in normalized_values
            ):
                emit_block(
                    "No uses .claude ni docs/product como fuente de verdad del plugin. "
                    "Usa env-status, .env.example, .gitignore y artefactos reales de docs/."
                )
                return 0
            if (
                ".pspo-agent" in normalized_values
                and ".pspo-agent/inbox" not in normalized_values
                and ".pspo-agent/runtime" not in normalized_values
            ):
                emit_block(
                    "No hagas barridos genericos de .pspo-agent. Usa solo rutas concretas "
                    "como .pspo-agent/inbox/* o .pspo-agent/runtime/autopilot-context.md "
                    "cuando el flujo lo requiera."
                )
                return 0
        return 0

    if phase == "product-ready":
        if gate_status == "review":
            if branch_skill and is_autopilot_entry:
                emit_block(
                    "Autopilot ya tiene la rama 'Revisar historias' seleccionada. No reabras "
                    f"la inbox ni explores el workspace: la siguiente accion valida es Skill(\"{branch_skill}\")."
                )
                return 0
            if branch_skill:
                return 0
            emit_block(
                "La gate final ya esta resuelta en 'Revisar historias'. No reabras la inbox "
                f"ni explores el workspace desde autopilot. La siguiente accion valida es Skill(\"{next_review_skill}\")."
            )
            return 0
        if gate_status == "plan-publish":
            if branch_skill and is_autopilot_entry:
                emit_block(
                    "Autopilot ya tiene la rama 'Planificar y publicar' seleccionada. No reabras "
                    f"la inbox ni explores el workspace: la siguiente accion valida es Skill(\"{branch_skill}\")."
                )
                return 0
            if branch_skill == "pspo-agent:onboarding":
                if tool_name == "ToolSearch" and "askuserquestion" in normalized_values:
                    return 0
                if tool_name in {"Glob", "Read"} and any(
                    hint in normalized_values
                    for hint in (
                        env_hint,
                        env_example_hint,
                        gitignore_hint,
                        settings_hint,
                        normalized_runtime,
                        runtime_hint,
                        runtime_prefix_hint,
                        normalized_inbox_prefix,
                        inbox_hint,
                        inbox_glob_hint,
                    )
                ):
                    return 0
                if provider_needs_choice or not publish_provider:
                    emit_block(
                        "Durante onboarding desde autopilot primero resuelve el proveedor remoto. "
                        "Secuencia valida: Bash(\".pspo-agent/runtime/trello-fallback.sh env-status --pretty\"), "
                        "Bash(\".pspo-agent/runtime/notion-fallback.sh env-status --pretty\"), "
                        "Bash(\".pspo-agent/runtime/github-fallback.sh env-status --pretty\") y "
                        "Bash(\".pspo-agent/runtime/publish-provider.py .\"). Solo puedes tocar "
                        ".env.example, .gitignore, .claude/settings.local.json, "
                        ".pspo-agent/runtime/autopilot-context.md y .pspo-agent/inbox/*."
                    )
                    return 0
                if publish_provider == "notion":
                    emit_block(
                        "Durante onboarding desde autopilot con proveedor Notion no explores "
                        ".claude global, caches ni rutas externas. Siguiente secuencia valida: "
                        "Bash(\".pspo-agent/runtime/notion-fallback.sh env-status --pretty\"), luego "
                        "Bash(\".pspo-agent/runtime/notion-fallback.sh verify-credentials --pretty\"), "
                        "despues retrieve-page/create-project/save-project-targets. Solo puedes tocar "
                        ".env.example, .gitignore, .claude/settings.local.json, "
                        ".pspo-agent/runtime/autopilot-context.md y .pspo-agent/inbox/*."
                    )
                    return 0
                if publish_provider == "github":
                    emit_block(
                        "Durante onboarding desde autopilot con proveedor GitHub Projects no explores "
                        ".claude global, caches ni rutas externas. Siguiente secuencia valida: "
                        "Bash(\".pspo-agent/runtime/github-fallback.sh env-status --pretty\"), luego "
                        "Bash(\".pspo-agent/runtime/github-fallback.sh verify-credentials --pretty\"), "
                        "despues create-project/save-project-targets. Solo puedes tocar .env.example, "
                        ".gitignore, .claude/settings.local.json, .pspo-agent/runtime/autopilot-context.md "
                        "y .pspo-agent/inbox/*."
                    )
                    return 0
                if publish_provider == "local":
                    emit_block(
                        "Durante onboarding desde autopilot con proveedor local no explores .claude "
                        "global, caches ni rutas externas. No hay onboarding remoto: sal del carril "
                        "lateral y continua con team/assign/dependencies/sprint-plan/publish local. "
                        "Solo puedes tocar .env.example, .gitignore, .claude/settings.local.json, "
                        ".pspo-agent/runtime/autopilot-context.md y .pspo-agent/inbox/*."
                    )
                    return 0
                emit_block(
                    "Durante onboarding desde autopilot con proveedor Trello no explores .claude "
                    "global, caches ni rutas externas. Siguiente secuencia valida: "
                    "Bash(\".pspo-agent/runtime/trello-fallback.sh env-status --pretty\"), luego el "
                    "agente publisher o trello-fallback para verify-credentials y despues "
                    "create-board/manage-lists/manage-labels. Solo puedes tocar .env.example, "
                    ".gitignore, .claude/settings.local.json, .pspo-agent/runtime/autopilot-context.md "
                    "y .pspo-agent/inbox/*."
                )
                return 0
            if branch_skill:
                return 0
            emit_block(
                "La gate final ya esta resuelta en 'Planificar y publicar'. No reabras la inbox "
                f"ni explores el workspace desde autopilot. La siguiente accion valida es Skill(\"{next_plan_publish_skill}\")."
            )
            return 0
        if gate_status == "done":
            return 0
        if tool_name == "ToolSearch" and "askuserquestion" in normalized_values:
            return 0
        emit_block(
            "Autopilot ya tiene backlog, auditoria y HUs listos. No vuelvas a leer la inbox "
            "ni a explorar el workspace. No uses ToolSearch: llama directamente a AskUserQuestion "
            "con header 'Autopilot', las opciones 'Revisar historias' y 'Planificar y publicar', "
            "y multiSelect=false."
        )
        return 0

    if tool_name in {"ToolSearch", "TodoWrite"}:
        if (
            tool_name == "ToolSearch"
            and phase == "product-ready"
            and gate_status not in {"review", "plan-publish", "done"}
            and "askuserquestion" in normalized_values
        ):
            return 0
        if phase == "product-phase-active":
            emit_block(
                "Durante product-phase no uses ToolSearch ni TodoWrite. Siguiente accion valida: "
                "Read(\".pspo-agent/runtime/autopilot-context.md\") o leer solo artefactos concretos de docs/."
            )
            return 0
        emit_block(
            "En /pspo-agent:autopilot no uses ToolSearch ni TodoWrite. Siguiente accion valida: "
            "Glob(\".pspo-agent/inbox/*\") y, cuando exista runtime, Skill(\"pspo-agent:product-phase\")."
        )
        return 0

    if phase == "delegate-product-phase":
        if active_skill == "pspo-agent:product-phase":
            if tool_name in {"Read", "Glob"} and any(
                hint in normalized_values
                for hint in (
                    normalized_runtime,
                    runtime_hint,
                    docs_vision_hint,
                    docs_backlog_hint,
                    docs_analysis_hint,
                    docs_audit_hint,
                    docs_stories_hint,
                )
            ):
                return 0
            emit_block(
                "Durante product-phase solo puedes leer el runtime y artefactos concretos de "
                "docs/ (vision, backlog, analisis, auditoria e historias HU-*.md)."
            )
            return 0
        if tool_name == "Read" and (
            normalized_runtime in normalized_values or runtime_hint in normalized_values
        ):
            return 0
        emit_block(
            "Ya existe .pspo-agent/runtime/autopilot-context.md. La siguiente accion debe ser "
            "Skill(\"pspo-agent:product-phase\"), no seguir leyendo ni explorando."
        )
        return 0

    if tool_name in {"Glob", "Read"}:
        if phase == "prepare-context" and not any(
            hint in normalized_values
            for hint in (normalized_inbox_prefix, inbox_hint, normalized_runtime, runtime_hint)
        ):
            emit_block(
                "En /pspo-agent:autopilot no inspecciones fuera de inbox o "
                "runtime/autopilot-context.md durante la preparacion. No leas docs, .claude, .env "
                "ni configuracion lateral antes de delegar. Primero usa "
                "Glob(\".pspo-agent/inbox/*\") y luego delega en Skill(\"pspo-agent:product-phase\")."
            )
            return 0
        if phase == "product-phase-active" and (
            normalized_inbox_prefix in normalized_values or inbox_hint in normalized_values
        ):
            emit_block(
                "Durante product-phase no vuelvas a leer la inbox. El bootstrap ya materializo "
                "brief, vision y equipo en '.pspo-agent/runtime/autopilot-context.md'."
            )
            return 0
        if phase == "product-phase-active" and (
            "docs/**/*" in normalized_values or "docs/**" in normalized_values
        ):
            emit_block(
                "Durante product-phase no hagas barridos amplios de docs/. Lee solo rutas "
                "concretas: 'docs/vision.md', 'docs/backlog.md', 'docs/analisis-requisitos.md', "
                "'docs/auditoria-hu.md' o 'Glob(\"docs/historias/HU-*.md\")'."
            )
            return 0
        if phase == "product-phase-active" and not any(
            hint in normalized_values
            for hint in (
                normalized_runtime,
                runtime_hint,
                docs_vision_hint,
                docs_backlog_hint,
                docs_analysis_hint,
                docs_audit_hint,
                docs_stories_hint,
            )
        ):
            emit_block(
                "Durante product-phase no inspecciones .claude, .env ni configuracion lateral. "
                "Usa solo '.pspo-agent/runtime/autopilot-context.md' y artefactos concretos de docs/."
            )
            return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
