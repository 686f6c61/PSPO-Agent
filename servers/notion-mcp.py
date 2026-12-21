#!/usr/bin/env python3
"""Servidor MCP nativo para Notion. Stdlib, NDJSON y arranque resiliente."""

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
    "Falta NOTION_TOKEN. Ejecuta /pspo-agent:onboarding o define esa variable "
    "en el entorno o en el fichero .env del proyecto."
)


def _load_fallback():
    path = SERVERS_DIR / "notion-fallback.py"
    spec = importlib.util.spec_from_file_location("notion_fallback", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


FALLBACK = _load_fallback()


def _credentials_ready() -> bool:
    token = (os.environ.get("NOTION_TOKEN") or "").strip()
    return bool(token) and not (token.startswith("${") and token.endswith("}"))


def _plain_text(prop: dict[str, Any] | None) -> str:
    if not isinstance(prop, dict):
        return ""
    for key in ("title", "rich_text"):
        values = prop.get(key)
        if isinstance(values, list):
            return "".join(str(item.get("plain_text") or "") for item in values if isinstance(item, dict))
    select = prop.get("select") or prop.get("status")
    if isinstance(select, dict):
        return str(select.get("name") or "")
    return ""


def get_sprint_status(args: dict[str, Any]) -> dict[str, Any]:
    stories = []
    cwd = Path(str(args.get("cwd") or Path.cwd()))
    local_files = story_parser.list_local_stories(cwd)
    remote_by_id: dict[str, dict[str, Any]] = {}
    if _credentials_ready():
        try:
            payload = FALLBACK.query_story_pages({"pageSize": 100})
            for page in payload.get("results") or []:
                props = page.get("properties") or {}
                story_id = _plain_text(props.get("ID"))
                if not story_id:
                    continue
                status = _plain_text(props.get("Estado")) or "Backlog"
                remote_by_id[story_id] = {
                    "storyId": story_id,
                    "title": _plain_text(props.get("Titulo")),
                    "status": status,
                    "pageId": page.get("id", ""),
                    "dodPercent": 100 if status.lower() == "hecho" else 0,
                }
        except Exception as exc:
            return {"ok": False, "provider": "notion", "error": str(exc), "stories": []}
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
    return {"ok": True, "provider": "notion", "stories": stories, "count": len(stories)}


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
    _tool("env-status", "Inspecciona credenciales y destino de Notion sin exponer secretos.", EMPTY, READ_ONLY_ANNOTATIONS, allowWithoutCredentials=True),
    _tool("verify-credentials", "Verifica el token de Notion.", EMPTY, READ_ONLY_ANNOTATIONS),
    _tool("retrieve-page", "Lee una pagina de Notion.", {"type": "object", "properties": {"pageId": {"type": "string"}}, "required": ["pageId"]}, READ_ONLY_ANNOTATIONS),
    _tool("create-project", "Crea la estructura zero-template de Notion.", EMPTY, WRITE_ANNOTATIONS),
    _tool("save-project-targets", "Persiste IDs de destino de Notion en .env.", EMPTY, WRITE_ANNOTATIONS),
    _tool("parse-story-markdown", "Parsea una HU Markdown local.", {"type": "object", "properties": {"filePath": {"type": "string"}}, "required": ["filePath"]}, READ_ONLY_ANNOTATIONS, allowWithoutCredentials=True),
    _tool("find-story-page", "Busca una HU publicada en Notion.", {"type": "object", "properties": {"storyId": {"type": "string"}, "title": {"type": "string"}}}, READ_ONLY_ANNOTATIONS),
    _tool("sync-story-from-markdown", "Crea o actualiza una HU en Notion de forma idempotente.", {"type": "object", "properties": {"filePath": {"type": "string"}}, "required": ["filePath"]}, IDEMPOTENT_WRITE_ANNOTATIONS),
    _tool("sync-stories-from-folder", "Sincroniza docs/historias/ con Notion sin duplicar.", EMPTY, IDEMPOTENT_WRITE_ANNOTATIONS),
    _tool("sync-stories", "Alias de alto nivel para sincronizar historias locales con Notion.", EMPTY, IDEMPOTENT_WRITE_ANNOTATIONS),
    _tool("get-sprint-status", "Devuelve el estado de las HU locales frente a Notion, incluida la DoD aproximada.", EMPTY, READ_ONLY_ANNOTATIONS, allowWithoutCredentials=True),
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
        server_name="notion-client",
        server_version="3.1.0",
        tools=TOOLS,
        credentials_ready=_credentials_ready,
        missing_credentials_message=MISSING,
        invoke=invoke,
    )
    server.run()


if __name__ == "__main__":
    main()
