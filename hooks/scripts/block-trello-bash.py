#!/usr/bin/env python3
"""PreToolUse (Bash, WebFetch): bloquea APIs remotas y Bash temprano en autopilot."""

from __future__ import annotations

import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from hook_runtime import (  # noqa: E402
    collect_strings,
    command_text_of,
    compute_guard_state,
    cwd_of,
    emit_block,
    normalize_path,
    read_hook_payload,
    tool_input_of,
    write_marker,
)


FALLBACK_RE = re.compile(
    r"(^|[\s\"'`;/])([\w./-]*)(trello|notion|github)-fallback(\.py|\.sh)\b",
    re.IGNORECASE,
)
PROVIDER_RE = re.compile(
    r"(^|[\s\"'`;/])([\w./-]*)publish-provider\.py\b",
    re.IGNORECASE,
)
UNSAFE_FALLBACK_RE = re.compile(
    r"(\|\||&&|curl|wget|grep .*(trello_|notion_|github_)|grep .*token|\.claude/|cat .*\.env|sed )",
    re.IGNORECASE,
)
UNSAFE_PROVIDER_RE = re.compile(
    r"(\|\||&&|curl|wget|cat .*\.env|sed )",
    re.IGNORECASE,
)
BLOCKED_PATTERNS = [
    "api.trello.com",
    "trello.com/1/",
    "api.notion.com",
    "api.github.com",
    "TRELLO_API_KEY",
    "TRELLO_TOKEN",
    "NOTION_TOKEN",
    "GITHUB_TOKEN",
    "GH_TOKEN",
    "curl.*trello",
    "curl.*notion",
    "curl.*github",
    "wget.*trello",
    "wget.*notion",
    "wget.*github",
    "urllib.*trello",
    "urllib.*notion",
    "urllib.*github",
    "requests.*trello",
    "requests.*notion",
    "requests.*github",
]
AUTOPILOT_LOCAL_PATTERNS = [
    r"\.pspo-agent/inbox",
    r"cp .*\.pspo-agent/inbox/.*\.csv",
    r"cp .*\.pspo-agent/inbox/.*\.md",
]


def main() -> int:
    payload = read_hook_payload()
    cwd = cwd_of(payload)
    tool_name = str(payload.get("tool_name") or "")
    tool_input = tool_input_of(payload)
    command_text = command_text_of(tool_input)
    all_strings = "\n".join(collect_strings(tool_input))
    payload_text = json.dumps(tool_input, ensure_ascii=False)
    state = compute_guard_state(cwd, ensure_scaffold=True)
    phase = str(state.get("phase") or "")
    active_skill = str(state.get("active_skill") or "")
    start_bootstrap = str(state.get("start_bootstrap") or "")
    onboarding_bootstrap = str(state.get("onboarding_bootstrap") or "")
    gate_status = str(state.get("gate_status") or "")
    branch_skill = str(state.get("branch_skill") or "")
    start_bootstrap_file = str(state.get("start_bootstrap_file") or "")
    onboarding_bootstrap_file = str(state.get("onboarding_bootstrap_file") or "")

    payload_lower = normalize_path(payload_text)
    command_lower = normalize_path(command_text)
    all_strings_lower = normalize_path(all_strings)
    haystack = f"{command_lower}\n{all_strings_lower}"

    uses_official_fallback = tool_name == "Bash" and bool(FALLBACK_RE.search(haystack))
    uses_env_status = uses_official_fallback and bool(re.search(r"\benv-status\b", haystack, re.I))
    uses_provider_helper = tool_name == "Bash" and bool(PROVIDER_RE.search(haystack))

    if phase == "prepare-context":
        emit_block(
            f"En /pspo-agent:autopilot no uses {tool_name} durante el bootstrap ni la fase "
            "de producto. El sistema ya prepara el scaffold operativo; usa Glob/Read y "
            "encadena Skill(\"pspo-agent:product-phase\")."
        )
        return 0
    if phase in {"delegate-product-phase", "product-phase-active"}:
        if active_skill == "pspo-agent:product-phase":
            emit_block(
                f"Durante product-phase no uses {tool_name}, tampoco para mkdir o crear "
                "carpetas. Materializa docs/ y docs/historias/ escribiendo los ficheros "
                "finales con Write/Edit."
            )
            return 0
        emit_block(
            f"En /pspo-agent:autopilot no uses {tool_name} durante el bootstrap ni la fase "
            "de producto. El sistema ya prepara el scaffold operativo; usa Glob/Read y "
            "encadena Skill(\"pspo-agent:product-phase\")."
        )
        return 0

    if (
        active_skill == "pspo-agent:start"
        and start_bootstrap != "done"
        and not uses_official_fallback
        and not uses_provider_helper
    ):
        emit_block(
            "En /pspo-agent:start no uses Bash ni Fetch todavia. La primera accion valida "
            "es consultar el estado con .pspo-agent/runtime/trello-fallback.sh env-status "
            "--pretty, .pspo-agent/runtime/notion-fallback.sh env-status --pretty, "
            ".pspo-agent/runtime/github-fallback.sh env-status --pretty o "
            ".pspo-agent/runtime/publish-provider.py ."
        )
        return 0

    if (
        active_skill == "pspo-agent:onboarding"
        and onboarding_bootstrap != "done"
        and not uses_official_fallback
        and not uses_provider_helper
    ):
        emit_block(
            "En /pspo-agent:onboarding no uses Bash ni Fetch todavia. La primera accion "
            "valida es consultar el estado con .pspo-agent/runtime/trello-fallback.sh "
            "env-status --pretty, .pspo-agent/runtime/notion-fallback.sh env-status --pretty, "
            ".pspo-agent/runtime/github-fallback.sh env-status --pretty o "
            ".pspo-agent/runtime/publish-provider.py ."
        )
        return 0

    if (
        active_skill == "pspo-agent:onboarding"
        and not uses_official_fallback
        and not uses_provider_helper
    ):
        emit_block(
            "En /pspo-agent:onboarding no uses Bash ni Fetch genericos. Usa solo "
            ".pspo-agent/runtime/publish-provider.py o los wrappers oficiales: "
            "notion-fallback.sh para Notion, github-fallback.sh para GitHub Projects, "
            "publisher/trello-fallback.sh para Trello."
        )
        return 0

    if uses_official_fallback and UNSAFE_FALLBACK_RE.search(payload_lower):
        emit_block(
            "Usa el wrapper oficial en un comando limpio y aislado. No mezcles los wrappers "
            "runtime con curl, grep, .claude ni lecturas manuales de .env."
        )
        return 0

    if uses_official_fallback:
        if (
            phase == "product-ready"
            and gate_status == "plan-publish"
            and branch_skill == "pspo-agent:onboarding"
            and re.search(r"list-boards", payload_lower)
        ):
            emit_block(
                "En onboarding desde autopilot no ejecutes list-boards. Usa directamente "
                ".pspo-agent/runtime/trello-fallback.sh create-board y continua con "
                "manage-lists, manage-labels y guardado de TRELLO_BOARD_ID."
            )
            return 0
        if uses_env_status:
            if active_skill == "pspo-agent:start" and start_bootstrap_file:
                write_marker(start_bootstrap_file, "done")
            elif active_skill == "pspo-agent:onboarding" and onboarding_bootstrap_file:
                write_marker(onboarding_bootstrap_file, "done")
        return 0

    if uses_provider_helper:
        if UNSAFE_PROVIDER_RE.search(payload_lower):
            emit_block(
                "Usa publish-provider.py en un comando aislado. No lo mezcles con curl, "
                "lecturas manuales de .env ni shell compuesto."
            )
            return 0
        return 0

    if (
        phase == "product-ready"
        and gate_status == "plan-publish"
        and branch_skill == "pspo-agent:onboarding"
    ):
        emit_block(
            f"Durante onboarding desde autopilot no uses {tool_name}. Usa Read/Glob para "
            ".env, .gitignore, .env.example, runtime/inbox y delega en el agente publisher "
            "para verify-credentials, list-boards o create-board."
        )
        return 0

    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, payload_lower, re.IGNORECASE):
            emit_block(
                "Acceso directo a APIs remotas bloqueado. Usa el MCP trello-client o los "
                "wrappers oficiales .pspo-agent/runtime/trello-fallback.sh, "
                ".pspo-agent/runtime/notion-fallback.sh y "
                ".pspo-agent/runtime/github-fallback.sh; nunca Bash, Fetch o curl manual."
            )
            print(
                "Wrappers oficiales disponibles: .pspo-agent/runtime/trello-fallback.sh, "
                ".pspo-agent/runtime/notion-fallback.sh y "
                ".pspo-agent/runtime/github-fallback.sh.",
                file=sys.stderr,
            )
            return 0

    for pattern in AUTOPILOT_LOCAL_PATTERNS:
        if re.search(pattern, payload_text, re.IGNORECASE):
            emit_block(
                "En /pspo-agent:autopilot no uses Bash para inspeccionar o copiar la inbox. "
                "Usa Glob para listar '.pspo-agent/inbox/*' y deja que el bootstrap importe "
                "el CSV compatible por codigo."
            )
            return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
