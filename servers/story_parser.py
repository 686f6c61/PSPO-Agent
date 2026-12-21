#!/usr/bin/env python3
"""Parsing compartido de .env, historias HU y reportes Markdown."""

from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path
from typing import Any


SIZE_HOURS = {"XS": 1, "S": 2, "M": 4, "L": 8, "XL": 16}


def strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def candidate_env_paths(start: Path | None = None) -> list[Path]:
    cwd = Path(start) if start is not None else Path.cwd()
    seen: set[Path] = set()
    candidates: list[Path] = []
    for directory in (cwd, *cwd.parents):
        env_path = directory / ".env"
        if env_path not in seen:
            seen.add(env_path)
            candidates.append(env_path)
    return candidates


def parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        key, value = line.split("=", 1)
        key = key.strip()
        if key:
            values[key] = strip_quotes(value)
    return values


def load_project_env(start: Path | None = None) -> dict[str, str]:
    loaded: dict[str, str] = {}
    for env_path in candidate_env_paths(start):
        if not env_path.is_file():
            continue
        values = parse_env_file(env_path)
        for key, value in values.items():
            if not os.environ.get(key):
                os.environ[key] = value
        loaded = values
        break
    return loaded


def normalize_label(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(value or "").strip())
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = normalized.lower()
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
    return re.sub(r"\s{2,}", " ", normalized).strip()


def read_markdown_file(file_path: str) -> str:
    path = Path(file_path).expanduser()
    if not path.is_file():
        raise ValueError(f"No existe el fichero: {path}")
    return path.read_text(encoding="utf-8")


def extract_section(markdown: str, heading: str) -> str:
    pattern = rf"(?ms)^##\s+{re.escape(heading)}\s*\n+(.*?)(?=^##\s+|\Z)"
    match = re.search(pattern, markdown)
    return match.group(1).strip() if match else ""


def parse_metadata_table(markdown: str) -> dict[str, str]:
    rows: dict[str, str] = {}
    in_table = False
    for raw_line in markdown.splitlines():
        line = raw_line.rstrip()
        if not in_table:
            if normalize_label(line) == "campo valor":
                in_table = True
            continue
        if not line.strip():
            break
        if not line.strip().startswith("|"):
            break
        if re.fullmatch(r"\|\s*-+\s*\|\s*-+\s*\|", line.strip()):
            continue
        parts = [part.strip().strip("*") for part in line.strip().strip("|").split("|")]
        if len(parts) < 2:
            continue
        key = normalize_label(parts[0])
        value = parts[1].strip()
        if key and value:
            rows[key] = value
    return rows


def parse_story_ids(raw_value: Any) -> list[str]:
    if raw_value in (None, "", [], ()):
        return []
    if isinstance(raw_value, list):
        values = [str(item).strip() for item in raw_value]
    else:
        normalized = str(raw_value).replace("\n", ",")
        values = [part.strip() for part in normalized.split(",")]
    return [
        value
        for value in values
        if value and value.lower() not in {"ninguna", "ninguno", "sin dependencias", "none", "n/a"}
    ]


def extract_email(text: str) -> str:
    match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", str(text or ""))
    return match.group(0).strip().lower() if match else ""


def parse_estimation(text: str) -> tuple[str, float | None]:
    raw = str(text or "").strip()
    size = ""
    size_match = re.search(r"\b(XS|S|M|L|XL)\b", raw, re.IGNORECASE)
    if size_match:
        size = size_match.group(1).upper()
    hours: float | None = None
    hours_match = re.search(r"(\d+(?:[.,]\d+)?)", raw)
    if hours_match:
        hours = float(hours_match.group(1).replace(",", "."))
    if size and hours is None:
        hours = float(SIZE_HOURS[size])
    if hours is not None and not size:
        size = min(SIZE_HOURS, key=lambda name: abs(SIZE_HOURS[name] - hours))
    return size, hours


def parse_story_markdown(args: dict[str, Any]) -> dict[str, Any]:
    file_path = str(args.get("filePath") or "").strip()
    if not file_path:
        raise ValueError("filePath es obligatorio.")
    markdown = read_markdown_file(file_path)
    title_line_match = re.search(r"(?m)^#\s+(.+)$", markdown)
    title_line = title_line_match.group(1).strip() if title_line_match else Path(file_path).stem
    story_match = re.match(r"(?P<id>HU-\d+)\s*[·:-]\s*(?P<title>.+)$", title_line)
    metadata = parse_metadata_table(markdown)
    story_id = str(metadata.get("id") or (story_match.group("id") if story_match else "")).strip()
    title = story_match.group("title").strip() if story_match else title_line
    summary = extract_section(markdown, "Resumen") or extract_section(markdown, "Objetivo")
    size, hours = parse_estimation(metadata.get("estimacion", ""))
    assigned_raw = metadata.get("asignado a", "")
    parsed = {
        "ok": True,
        "filePath": str(Path(file_path).expanduser()),
        "markdown": markdown,
        "storyId": story_id,
        "title": title,
        "fullTitle": f"{story_id} · {title}".strip(" ·") if story_id else title,
        "summary": summary,
        "priority": metadata.get("prioridad", ""),
        "estimation": metadata.get("estimacion", ""),
        "size": size,
        "hours": hours,
        "sprint": metadata.get("sprint", ""),
        "state": metadata.get("estado", ""),
        "assignedRaw": assigned_raw,
        "assignedEmail": extract_email(assigned_raw) or assigned_raw,
        "dependenciesText": metadata.get("dependencias", ""),
        "metadata": metadata,
    }
    parsed["dependencyStoryIds"] = parse_story_ids(parsed["dependenciesText"])
    return parsed


def write_markdown_report(report_path: Path, content: str) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(content.rstrip() + "\n", encoding="utf-8")


def list_local_stories(cwd: str | Path | None = None) -> list[Path]:
    base = Path(cwd) if cwd else Path.cwd()
    stories_dir = base / "docs" / "historias"
    if not stories_dir.is_dir():
        return []
    return sorted(stories_dir.glob("HU-*.md"))
