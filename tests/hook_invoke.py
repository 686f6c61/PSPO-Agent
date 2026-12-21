"""Invocacion portable de hooks para la suite unittest."""

from __future__ import annotations

import os
import subprocess
import sys

PLUGIN_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RUN_HOOK = os.path.join(PLUGIN_ROOT, "hooks", "run-hook.cmd")


def python_cmd(script_path: str) -> list[str]:
    return [sys.executable, script_path]


def hook_cmd(script_path: str) -> list[str]:
    if script_path.endswith(".py"):
        return python_cmd(script_path)
    if os.name == "nt":
        return [RUN_HOOK, os.path.basename(script_path)]
    return ["bash", script_path]


def run_hook(script_path: str, payload: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        hook_cmd(script_path),
        input=payload,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
        env=env,
    )
