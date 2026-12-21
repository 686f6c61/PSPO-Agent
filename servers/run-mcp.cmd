: << 'CMDBLOCK'
@echo off
REM Envoltorio poliglota para arrancar los launchers MCP en Windows y Unix.
REM Rechaza el stub vacio de Microsoft Store y exige Python 3.10+.
REM Uso: run-mcp.cmd [trello|notion|github]

set "SERVER=%~1"
if "%SERVER%"=="" set "SERVER=trello"
set "TARGET="
if /i "%SERVER%"=="trello" set "TARGET=%~dp0trello-mcp-launcher.py"
if /i "%SERVER%"=="notion" set "TARGET=%~dp0notion-mcp-launcher.py"
if /i "%SERVER%"=="github" set "TARGET=%~dp0github-mcp-launcher.py"
if not defined TARGET (
    echo run-mcp.cmd: servidor MCP desconocido: %SERVER% 1>&2
    exit /b 1
)

set "PYEXE="
set "PYARGS="
call :try_py
if defined PYEXE goto runpy
call :try_python3
if defined PYEXE goto runpy
call :try_python
if defined PYEXE goto runpy
echo run-mcp.cmd: no se encontro un Python 3.10+ valido 1>&2
exit /b 1

:try_py
where py >nul 2>nul || exit /b 0
py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 exit /b 0
set "PYEXE=py"
set "PYARGS=-3"
exit /b 0

:try_python3
where python3 >nul 2>nul || exit /b 0
python3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 exit /b 0
set "PYEXE=python3"
set "PYARGS="
exit /b 0

:try_python
where python >nul 2>nul || exit /b 0
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 exit /b 0
set "PYEXE=python"
set "PYARGS="
exit /b 0

:runpy
if defined PYARGS (
    "%PYEXE%" %PYARGS% "%TARGET%" %2 %3 %4 %5 %6 %7 %8 %9
) else (
    "%PYEXE%" "%TARGET%" %2 %3 %4 %5 %6 %7 %8 %9
)
exit /b %ERRORLEVEL%
CMDBLOCK

# --- Unix (sh/bash) ---
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVER="${1:-trello}"
if [ "$#" -gt 0 ]; then
    shift
fi
case "${SERVER}" in
    trello) TARGET="${SCRIPT_DIR}/trello-mcp-launcher.py" ;;
    notion) TARGET="${SCRIPT_DIR}/notion-mcp-launcher.py" ;;
    github) TARGET="${SCRIPT_DIR}/github-mcp-launcher.py" ;;
    *)
        echo "run-mcp.cmd: servidor MCP desconocido: ${SERVER}" 1>&2
        exit 1
        ;;
esac

python_ok() {
    candidate="$1"
    if [ -z "${candidate}" ]; then
        return 1
    fi
    if ! command -v "${candidate}" >/dev/null 2>&1 && [ ! -x "${candidate}" ]; then
        return 1
    fi
    "${candidate}" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >/dev/null 2>&1
}

PY=""
if python_ok python3; then
    PY="python3"
elif python_ok python; then
    PY="python"
fi
if [ -z "${PY}" ]; then
    echo "run-mcp.cmd: no se encontro un Python 3.10+ valido" 1>&2
    exit 1
fi
exec "${PY}" "${TARGET}" "$@"
