: << 'CMDBLOCK'
@echo off
REM Envoltorio poliglota multiplataforma para los hooks de PSPO Agent.
REM Fichero valido a la vez como batch de Windows y como script sh de Unix.
REM
REM En Windows (cmd.exe): localiza un Python 3.10+ real (py -3, python3, python)
REM  y rechaza el stub vacio de Microsoft Store.
REM En Unix (sh/bash): el interprete lo trata como script (: es no-op).
REM
REM Uso: run-hook.cmd <nombre-script-relativo-a-scripts> [args...]
REM  Los hooks de seguridad y autopilot fallan cerrado si falta el interprete.

if "%~1"=="" (
    echo run-hook.cmd: falta el nombre del script 1>&2
    exit /b 1
)

set "TARGET=%~dp0scripts\%~1"
set "ARGS=%2 %3 %4 %5 %6 %7 %8 %9"
set "SECURITY=0"
if /i "%~1"=="block-secret-prompt-leak.py" set "SECURITY=1"
if /i "%~1"=="block-trello-bash.py" set "SECURITY=1"
if /i "%~1"=="block-trello-bash.sh" set "SECURITY=1"
if /i "%~1"=="warn-sensitive-read.py" set "SECURITY=1"
if /i "%~1"=="check-env.py" set "SECURITY=1"
if /i "%~1"=="block-autopilot-trello.py" set "SECURITY=1"
if /i "%~1"=="block-autopilot-agent.py" set "SECURITY=1"
if /i "%~1"=="block-autopilot-drift.py" set "SECURITY=1"
if /i "%~1"=="block-autopilot-skill.py" set "SECURITY=1"
if /i "%~1"=="block-onboarding-credential-reask.py" set "SECURITY=1"
if /i "%~1"=="autopilot-stop.py" set "SECURITY=1"

set "PYEXE="
set "PYARGS="
call :try_py
if defined PYEXE goto runpy
call :try_python3
if defined PYEXE goto runpy
call :try_python
if defined PYEXE goto runpy
echo run-hook.cmd: no se encontro un Python 3.10+ valido para %~1 1>&2
if "%SECURITY%"=="1" exit /b 1
exit /b 0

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
if /i not "%~x1"==".py" (
    echo run-hook.cmd: solo se admiten hooks .py; recibido %~1 1>&2
    if "%SECURITY%"=="1" exit /b 1
    exit /b 1
)
if defined PYARGS (
    "%PYEXE%" %PYARGS% "%TARGET%" %ARGS%
) else (
    "%PYEXE%" "%TARGET%" %ARGS%
)
exit /b %ERRORLEVEL%
CMDBLOCK

# --- Unix (sh/bash) ---
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SCRIPT_NAME="$1"
shift
TARGET="${SCRIPT_DIR}/scripts/${SCRIPT_NAME}"

is_security_hook() {
    case "$1" in
        block-secret-prompt-leak.py|block-trello-bash.py|block-trello-bash.sh|warn-sensitive-read.py|check-env.py|block-autopilot-trello.py|block-autopilot-agent.py|block-autopilot-drift.py|block-autopilot-skill.py|block-onboarding-credential-reask.py|autopilot-stop.py)
            return 0
            ;;
        *)
            return 1
            ;;
    esac
}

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
    echo "run-hook.cmd: no se encontro un Python 3.10+ valido para ${SCRIPT_NAME}" 1>&2
    if is_security_hook "${SCRIPT_NAME}"; then
        exit 1
    fi
    exit 0
fi

case "${SCRIPT_NAME}" in
    *.py)
        exec "${PY}" "${TARGET}" "$@"
        ;;
    *)
        echo "run-hook.cmd: solo se admiten hooks .py; recibido ${SCRIPT_NAME}" 1>&2
        if is_security_hook "${SCRIPT_NAME}"; then
            exit 1
        fi
        exit 1
        ;;
esac
