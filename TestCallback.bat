@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
choice /m "Place one custom callback test call using trial minutes or paid credits"
if not "%errorlevel%"=="1" exit /b 0
"%PY%" ai-human-call\phone.py test-callback
if errorlevel 1 goto fail
echo Done.
pause
exit /b 0
:fail
echo Action failed. Check the messages above and the setup guide.
pause
exit /b 1
