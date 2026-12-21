: << 'CMDBLOCK'
@echo off
REM Envoltorio poliglota multiplataforma para los hooks de PSPO Agent.
REM Fichero valido a la vez como batch de Windows y como script sh de Unix.
REM
REM En Windows (cmd.exe): ejecuta esta seccion batch, localiza bash o python
REM  y lanza el script indicado, relativo a hooks/scripts/.
REM En Unix (sh/bash): el interprete lo trata como script (: es no-op) y
REM  ejecuta la seccion de abajo tras el heredoc.
REM
REM Uso: run-hook.cmd <nombre-script-relativo-a-scripts> [args...]
REM  Los .sh se ejecutan con bash (en Windows, el bash de Git para Windows).
REM  Los .py se ejecutan con python3 o, si no existe, con python.
REM  Los hooks de seguridad fallan cerrado si falta el interprete.

if "%~1"=="" (
    echo run-hook.cmd: falta el nombre del script 1>&2
    exit /b 1
)

set "TARGET=%~dp0scripts\%~1"
set "ARGS=%2 %3 %4 %5 %6 %7 %8 %9"
set "SECURITY=0"
if /i "%~1"=="block-secret-prompt-leak.py" set "SECURITY=1"
if /i "%~1"=="block-trello-bash.sh" set "SECURITY=1"
if /i "%~1"=="warn-sensitive-read.py" set "SECURITY=1"
if /i "%~1"=="warn-sensitive-read.sh" set "SECURITY=1"
if /i "%~1"=="check-env.py" set "SECURITY=1"
if /i "%~1"=="check-env.sh" set "SECURITY=1"
if /i "%~x1"==".py" goto runpy
goto runsh

:runpy
where python3 >nul 2>nul && goto runpy3
where python >nul 2>nul && goto runpy2
echo run-hook.cmd: no se encontro python3 ni python para %~1 1>&2
if "%SECURITY%"=="1" exit /b 1
exit /b 0
:runpy3
python3 "%TARGET%" %ARGS%
exit /b %ERRORLEVEL%
:runpy2
python "%TARGET%" %ARGS%
exit /b %ERRORLEVEL%

:runsh
if exist "C:\Program Files\Git\bin\bash.exe" goto shgit
if exist "C:\Program Files (x86)\Git\bin\bash.exe" goto shgit86
where bash >nul 2>nul && goto shpath
echo run-hook.cmd: no se encontro bash para %~1 1>&2
if "%SECURITY%"=="1" exit /b 1
exit /b 0
:shgit
"C:\Program Files\Git\bin\bash.exe" "%TARGET%" %ARGS%
exit /b %ERRORLEVEL%
:shgit86
"C:\Program Files (x86)\Git\bin\bash.exe" "%TARGET%" %ARGS%
exit /b %ERRORLEVEL%
:shpath
bash "%TARGET%" %ARGS%
exit /b %ERRORLEVEL%
CMDBLOCK

# --- Unix (sh/bash) ---
# Nota: se usa $0 en lugar de ${BASH_SOURCE[0]:-$0} por compatibilidad POSIX.
# ${BASH_SOURCE} provoca "Bad substitution" en sistemas donde /bin/sh es dash.
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SCRIPT_NAME="$1"
shift
TARGET="${SCRIPT_DIR}/scripts/${SCRIPT_NAME}"

is_security_hook() {
    case "$1" in
        block-secret-prompt-leak.py|block-trello-bash.sh|warn-sensitive-read.py|warn-sensitive-read.sh|check-env.py|check-env.sh)
            return 0
            ;;
        *)
            return 1
            ;;
    esac
}

case "${SCRIPT_NAME}" in
    *.py)
        PY="$(command -v python3 || command -v python || true)"
        if [ -z "${PY}" ]; then
            echo "run-hook.cmd: no se encontro python3 ni python para ${SCRIPT_NAME}" 1>&2
            if is_security_hook "${SCRIPT_NAME}"; then
                exit 1
            fi
            exit 0
        fi
        exec "${PY}" "${TARGET}" "$@"
        ;;
    *)
        if ! command -v bash >/dev/null 2>&1; then
            echo "run-hook.cmd: no se encontro bash para ${SCRIPT_NAME}" 1>&2
            if is_security_hook "${SCRIPT_NAME}"; then
                exit 1
            fi
            exit 0
        fi
        exec bash "${TARGET}" "$@"
        ;;
esac
