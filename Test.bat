@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
"%PY%" ai-human-call\phone.py check
if errorlevel 1 goto fail
choice /m "Call your phone now using Twilio and any configured ElevenLabs credits"
if errorlevel 2 exit /b 0
"%PY%" ai-human-call\phone.py call review "Voice test. What color should the page be"
if errorlevel 1 goto fail
echo Done.
pause
exit /b 0
:fail
echo Action failed. Check the messages above and the setup guide.
pause
exit /b 1
