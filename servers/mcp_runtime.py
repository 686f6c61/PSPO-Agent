#!/usr/bin/env python3
"""Runtime MCP compartido: NDJSON, Content-Length legado y tools/call."""

from __future__ import annotations

import json
import sys
from typing import Any, Callable


MAX_MESSAGE_SIZE = 10 * 1024 * 1024
SUPPORTED_PROTOCOL_VERSIONS = (
    "2025-11-25",
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
)
LATEST_PROTOCOL_VERSION = SUPPORTED_PROTOCOL_VERSIONS[0]

READ_ONLY_ANNOTATIONS = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": True,
}
WRITE_ANNOTATIONS = {
    "readOnlyHint": False,
    "destructiveHint": False,
    "idempotentHint": False,
    "openWorldHint": True,
}
IDEMPOTENT_WRITE_ANNOTATIONS = {
    "readOnlyHint": False,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": True,
}


def negotiate_protocol_version(requested: object) -> str:
    version = str(requested or "").strip()
    if version in SUPPORTED_PROTOCOL_VERSIONS:
        return version
    return LATEST_PROTOCOL_VERSION


class StreamClosed(Exception):
    """stdin cerrado."""


class MCPServer:
    def __init__(
        self,
        *,
        server_name: str,
        server_version: str,
        tools: list[dict[str, Any]],
        credentials_ready: Callable[[], bool],
        missing_credentials_message: str,
        invoke: Callable[[str, dict[str, Any]], Any],
    ):
        self.server_name = server_name
        self.server_version = server_version
        self.tools = tools
        self.tool_map = {tool["name"]: tool for tool in tools}
        self.credentials_ready = credentials_ready
        self.missing_credentials_message = missing_credentials_message
        self.invoke = invoke
        self._framing = "ndjson"

    def run(self) -> None:
        while True:
            try:
                msg = self._read_message()
            except StreamClosed:
                break
            if msg is None:
                continue
            response = self._handle(msg)
            if response is not None:
                self._write_message(response)

    def _read_content_length_body(self, first_header: str):
        stdin = sys.stdin.buffer
        content_length = 0
        try:
            content_length = int(first_header.split(":", 1)[1].strip())
        except (IndexError, ValueError):
            content_length = 0
        while True:
            line = stdin.readline()
            if not line:
                raise StreamClosed()
            line_str = line.decode("utf-8", errors="replace").strip()
            if not line_str:
                break
            if line_str.lower().startswith("content-length:"):
                try:
                    content_length = int(line_str.split(":", 1)[1].strip())
                except (IndexError, ValueError):
                    content_length = 0
        if content_length <= 0:
            return None
        if content_length > MAX_MESSAGE_SIZE:
            stdin.read(content_length)
            return None
        data = stdin.read(content_length)
        if not data:
            raise StreamClosed()
        try:
            return json.loads(data.decode("utf-8"))
        except json.JSONDecodeError:
            return None

    def _read_message(self):
        stdin = sys.stdin.buffer
        while True:
            line = stdin.readline()
            if not line:
                raise StreamClosed()
            stripped = line.decode("utf-8", errors="replace").strip()
            if not stripped:
                continue
            if stripped.lower().startswith("content-length:"):
                self._framing = "content-length"
                return self._read_content_length_body(stripped)
            self._framing = "ndjson"
            if len(stripped.encode("utf-8")) > MAX_MESSAGE_SIZE:
                return None
            try:
                return json.loads(stripped)
            except json.JSONDecodeError:
                return None

    def _write_message(self, msg: dict) -> None:
        body = json.dumps(msg, ensure_ascii=False)
        if self._framing == "content-length":
            encoded = body.encode("utf-8")
            header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("utf-8")
            sys.stdout.buffer.write(header)
            sys.stdout.buffer.write(encoded)
            sys.stdout.buffer.flush()
            return
        sys.stdout.write(body + "\n")
        sys.stdout.flush()

    def _handle(self, msg: dict):
        method = msg.get("method", "")
        req_id = msg.get("id")
        params = msg.get("params", {})
        if req_id is None:
            return None
        if method == "initialize":
            requested = params.get("protocolVersion", "") if isinstance(params, dict) else ""
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": negotiate_protocol_version(requested),
                    "capabilities": {"tools": {}},
                    "serverInfo": {
                        "name": self.server_name,
                        "version": self.server_version,
                    },
                },
            }
        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}
        if method == "tools/list":
            tools_list = []
            for tool in self.tools:
                tools_list.append({
                    "name": tool["name"],
                    "description": tool["description"],
                    "inputSchema": tool["inputSchema"],
                    "annotations": tool.get("annotations", WRITE_ANNOTATIONS),
                })
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools_list}}
        if method == "tools/call":
            tool_name = params.get("name", "") if isinstance(params, dict) else ""
            tool_args = params.get("arguments", {}) if isinstance(params, dict) else {}
            return self._call_tool(req_id, tool_name, tool_args if isinstance(tool_args, dict) else {})
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Metodo no soportado: {method}"},
        }

    def _call_tool(self, req_id, name: str, args: dict):
        tool = self.tool_map.get(name)
        if not tool:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Herramienta no encontrada: {name}"}],
                    "isError": True,
                },
            }
        if not self.credentials_ready() and not tool.get("allowWithoutCredentials"):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": self.missing_credentials_message}],
                    "isError": True,
                },
            }
        try:
            result = self.invoke(name, args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{
                        "type": "text",
                        "text": json.dumps(result, indent=2, ensure_ascii=False),
                    }],
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }
