@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; foreach($name in 'Start','Tunnel'){ $file=Join-Path ([Environment]::GetFolderPath('Startup')) ('AIHumanCall-'+$name+'.lnk'); if(Test-Path -LiteralPath $file){Remove-Item -LiteralPath $file} }"
if errorlevel 1 goto fail
echo Done.
pause
exit /b 0
:fail
echo Action failed. Check the messages above and the setup guide.
pause
exit /b 1
