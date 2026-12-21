#!/usr/bin/env bash
# Compatibilidad: delega en check-env.py, el gate oficial de credenciales.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$(command -v python3 || command -v python || true)"
if [ -z "${PY}" ]; then
    echo "No se encontro python3 ni python para validar las credenciales de Trello." >&2
    exit 1
fi
exec "${PY}" "${SCRIPT_DIR}/check-env.py"
