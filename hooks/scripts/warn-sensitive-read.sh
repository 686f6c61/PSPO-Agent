#!/usr/bin/env bash
# Compatibilidad: delega en warn-sensitive-read.py.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$(command -v python3 || command -v python || true)"
if [ -z "${PY}" ]; then
    echo "No se encontro python3 ni python; el aviso de lecturas sensibles falla cerrado." >&2
    exit 1
fi
exec "${PY}" "${SCRIPT_DIR}/warn-sensitive-read.py"
