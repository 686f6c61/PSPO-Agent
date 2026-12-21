#!/usr/bin/env bash
# Compatibilidad: delega en check-gitignore.py.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$(command -v python3 || command -v python || true)"
if [ -z "${PY}" ]; then
    echo "[pspo-agent] Aviso: no se encontro python3 ni python; se omite check-gitignore." >&2
    exit 0
fi
exec "${PY}" "${SCRIPT_DIR}/check-gitignore.py"
