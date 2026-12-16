@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
if exist ".tools\python\cpython-3.12-windows-x86_64-none\python.exe" (
    ".tools\python\cpython-3.12-windows-x86_64-none\python.exe" -m venv .venv || goto fail
    goto install
)
py -3 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 (
    python -m venv .venv || goto fail
) else (
    py -3 -m venv .venv || goto fail
)
:install
".venv\Scripts\python.exe" -c "import sys; sys.exit(sys.version_info < (3,11))" || goto fail
".venv\Scripts\python.exe" -m pip --disable-pip-version-check install -r requirements.txt || goto fail
".venv\Scripts\python.exe" app.py || goto fail
exit /b 0
:fail
echo Bitte Python 3.11 oder neuer und die Installation pruefen. Siehe README.md.
pause
exit /b 1
