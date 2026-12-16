@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
where py >nul 2>&1
if errorlevel 1 (
    python -m venv .venv
) else (
    py -3 -m venv .venv
)
if errorlevel 1 goto fail
"%PY%" -m pip install -r ai-human-call\requirements.txt
if errorlevel 1 goto fail
"%PY%" -m unittest test_notify
if errorlevel 1 goto fail
"%PY%" -m unittest discover -s ai-human-call
if errorlevel 1 goto fail
echo Done.
pause
exit /b 0
:fail
echo Action failed. Check the messages above and the setup guide.
pause
exit /b 1
