: << 'CMDBLOCK'
@echo off
REM Envoltorio poliglota para arrancar el launcher MCP en Windows y Unix.
REM Evita depender de un alias fragil de "python3" en Windows Store.

set "TARGET=%~dp0trello-mcp-launcher.py"
where python3 >nul 2>nul && goto runpy3
where python >nul 2>nul && goto runpy2
echo run-mcp.cmd: no se encontro python3 ni python 1>&2
exit /b 1
:runpy3
python3 "%TARGET%" %*
exit /b %ERRORLEVEL%
:runpy2
python "%TARGET%" %*
exit /b %ERRORLEVEL%
CMDBLOCK

# --- Unix (sh/bash) ---
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
TARGET="${SCRIPT_DIR}/trello-mcp-launcher.py"
PY="$(command -v python3 || command -v python || true)"
if [ -z "${PY}" ]; then
    echo "run-mcp.cmd: no se encontro python3 ni python" 1>&2
    exit 1
fi
exec "${PY}" "${TARGET}" "$@"
