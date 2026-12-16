@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
"%PY%" ai-human-call\phone.py setup
if errorlevel 1 goto fail
choice /m "Configure Telegram now too"
if errorlevel 2 exit /b 0
"%PY%" notify.py setup
if errorlevel 1 goto fail
echo Done.
pause
exit /b 0
:fail
echo Action failed. Check the messages above and the setup guide.
pause
exit /b 1
