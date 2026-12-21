#!/usr/bin/env python3
"""Servidor MCP nativo para GitHub Projects v2. Stdlib, NDJSON y arranque resiliente."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Any

SERVERS_DIR = Path(__file__).resolve().parent
if str(SERVERS_DIR) not in sys.path:
    sys.path.insert(0, str(SERVERS_DIR))

from mcp_runtime import (  # noqa: E402
    IDEMPOTENT_WRITE_ANNOTATIONS,
    MCPServer,
    READ_ONLY_ANNOTATIONS,
    WRITE_ANNOTATIONS,
)
import story_parser  # noqa: E402

MISSING = (
    "Faltan credenciales de GitHub Projects. Autentica `gh` con scope project "
    "o define GITHUB_TOKEN/GH_TOKEN. Ejecuta /pspo-agent:onboarding."
)


def _load_fallback():
    path = SERVERS_DIR / "github-fallback.py"
    spec = importlib.util.spec_from_file_location("github_fallback", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


FALLBACK = _load_fallback()


def _credentials_ready() -> bool:
    status = FALLBACK._env_status()
    return str(status.get("authMethod") or "none") != "none"


def _item_status(item: dict[str, Any]) -> str:
    for field in item.get("fields") or item.get("fieldValues") or []:
        if not isinstance(field, dict):
            continue
        name = str(field.get("name") or field.get("fieldName") or "")
        if name.lower() == "status":
            return str(field.get("value") or field.get("status") or "")
    return str(item.get("status") or "")


def get_sprint_status(args: dict[str, Any]) -> dict[str, Any]:
    cwd = Path(str(args.get("cwd") or Path.cwd()))
    local_files = story_parser.list_local_stories(cwd)
    remote_by_id: dict[str, dict[str, Any]] = {}
    if _credentials_ready():
        try:
            project_id = FALLBACK._resolve_project_id(args)
            for item in FALLBACK._list_project_items(project_id):
                content = item.get("content") or {}
                title = str(content.get("title") or item.get("title") or "")
                story_id = title.split("·", 1)[0].split(":", 1)[0].strip()
                status = _item_status(item) or "Backlog"
                remote_by_id[story_id] = {
                    "storyId": story_id,
                    "title": title,
                    "status": status,
                    "itemId": item.get("id", ""),
                    "dodPercent": 100 if status.lower() == "hecho" else 0,
                }
        except Exception as exc:
            return {"ok": False, "provider": "github", "error": str(exc), "stories": []}
    stories = []
    for path in local_files:
        parsed = story_parser.parse_story_markdown({"filePath": str(path)})
        story_id = parsed.get("storyId") or path.stem
        remote = remote_by_id.get(story_id, {})
        status = remote.get("status") or parsed.get("state") or "Backlog"
        stories.append({
            "storyId": story_id,
            "title": parsed.get("title"),
            "localPath": str(path),
            "status": status,
            "dodPercent": remote.get("dodPercent", 100 if str(status).lower() == "hecho" else 0),
            "remote": remote,
        })
    return {"ok": True, "provider": "github", "stories": stories, "count": len(stories)}


def sync_stories(args: dict[str, Any]) -> dict[str, Any]:
    payload = dict(args)
    payload.setdefault("storiesDir", str(Path.cwd() / "docs" / "historias"))
    return FALLBACK.sync_stories_from_folder(payload)


def _tool(name: str, description: str, schema: dict[str, Any], annotations: dict[str, Any], **extra):
    item = {
        "name": name,
        "description": description,
        "inputSchema": schema,
        "annotations": annotations,
    }
    item.update(extra)
    return item


EMPTY = {"type": "object", "properties": {}}
TOOLS = [
    _tool("env-status", "Inspecciona autenticacion y destino de GitHub Projects.", EMPTY, READ_ONLY_ANNOTATIONS, allowWithoutCredentials=True),
    _tool("verify-credentials", "Verifica gh o GITHUB_TOKEN/GH_TOKEN y el scope project.", EMPTY, READ_ONLY_ANNOTATIONS),
    _tool("create-project", "Crea un Project v2 privado zero-template.", EMPTY, WRITE_ANNOTATIONS),
    _tool("save-project-targets", "Persiste IDs del Project v2 en .env.", EMPTY, WRITE_ANNOTATIONS),
    _tool("parse-story-markdown", "Parsea una HU Markdown local.", {"type": "object", "properties": {"filePath": {"type": "string"}}, "required": ["filePath"]}, READ_ONLY_ANNOTATIONS, allowWithoutCredentials=True),
    _tool("find-story-item", "Busca un draft item por HU.", {"type": "object", "properties": {"storyId": {"type": "string"}, "title": {"type": "string"}}}, READ_ONLY_ANNOTATIONS),
    _tool("sync-story-from-markdown", "Crea o actualiza una HU en GitHub Projects de forma idempotente.", {"type": "object", "properties": {"filePath": {"type": "string"}}, "required": ["filePath"]}, IDEMPOTENT_WRITE_ANNOTATIONS),
    _tool("sync-stories-from-folder", "Sincroniza docs/historias/ con GitHub Projects sin duplicar.", EMPTY, IDEMPOTENT_WRITE_ANNOTATIONS),
    _tool("sync-stories", "Alias de alto nivel para sincronizar historias locales con GitHub Projects.", EMPTY, IDEMPOTENT_WRITE_ANNOTATIONS),
    _tool("set-story-status", "Actualiza el Status de un item.", {"type": "object", "properties": {"itemId": {"type": "string"}, "status": {"type": "string"}}, "required": ["itemId"]}, WRITE_ANNOTATIONS),
    _tool("get-sprint-status", "Devuelve el estado de las HU locales frente a GitHub Projects.", EMPTY, READ_ONLY_ANNOTATIONS, allowWithoutCredentials=True),
]


def invoke(name: str, args: dict[str, Any]) -> Any:
    if name == "env-status":
        return FALLBACK._env_status()
    if name == "get-sprint-status":
        return get_sprint_status(args)
    if name in {"sync-stories", "sync-stories-from-folder"}:
        return sync_stories(args)
    handler = FALLBACK.TOOL_MAP.get(name)
    if handler is None:
        raise ValueError(f"Herramienta no soportada: {name}")
    return handler(args)


def main() -> None:
    FALLBACK._load_project_env()
    server = MCPServer(
        server_name="github-client",
        server_version="3.1.0",
        tools=TOOLS,
        credentials_ready=_credentials_ready,
        missing_credentials_message=MISSING,
        invoke=invoke,
    )
    server.run()


if __name__ == "__main__":
    main()
