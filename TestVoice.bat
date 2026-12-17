@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
choice /m "Use ElevenLabs credits for a short voice test without dialing"
if not "%errorlevel%"=="1" exit /b 0
"%PY%" ai-human-call\phone.py test-voice
if errorlevel 1 goto fail
echo Done.
pause
exit /b 0
:fail
echo Action failed. Check the messages above and the setup guide.
pause
exit /b 1
