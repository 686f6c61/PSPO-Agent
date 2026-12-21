#!/usr/bin/env python3
"""Helpers compartidos para hooks Python nativos de PSPO Agent."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from typing import Any


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from hook_io import emit_pretool_deny  # noqa: E402


def normalize_path(value: str) -> str:
    return str(value or "").replace("\\", "/").lower()


def read_hook_payload() -> dict[str, Any]:
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def load_module(filename: str, module_name: str):
    path = os.path.join(SCRIPT_DIR, filename)
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"No se pudo cargar {filename}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def compute_guard_state(cwd: str, ensure_scaffold: bool = True) -> dict[str, Any]:
    guard = load_module("autopilot-guard.py", "autopilot_guard")
    return guard.compute_state(os.path.abspath(cwd), ensure_scaffold=ensure_scaffold)


def emit_block(reason: str) -> None:
    emit_pretool_deny(reason)


def tool_input_of(payload: dict[str, Any]) -> dict[str, Any]:
    tool_input = payload.get("tool_input", {}) or {}
    return tool_input if isinstance(tool_input, dict) else {}


def cwd_of(payload: dict[str, Any]) -> str:
    return os.path.abspath(str(payload.get("cwd") or os.getcwd()))


def collect_strings(value: Any, bucket: list[str] | None = None) -> list[str]:
    items = bucket if bucket is not None else []
    if isinstance(value, str):
        items.append(value)
    elif isinstance(value, dict):
        for nested in value.values():
            collect_strings(nested, items)
    elif isinstance(value, list):
        for nested in value:
            collect_strings(nested, items)
    return items


def command_text_of(tool_input: dict[str, Any]) -> str:
    for key in ("command", "cmd", "script"):
        value = tool_input.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def write_marker(path: str, value: str = "done") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(f"{value}\n")


def clear_marker(path: str) -> None:
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
