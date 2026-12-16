@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
ngrok http 8765 --inspect=false
if errorlevel 1 goto fail
echo Done.
pause
exit /b 0
:fail
echo Action failed. Check the messages above and the setup guide.
pause
exit /b 1
