@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
choice /m "Also start ngrok at sign-in"
set "TUNNEL=%errorlevel%"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $s=New-Object -ComObject WScript.Shell; $dir=[Environment]::GetFolderPath('Startup'); foreach($name in 'Start','Tunnel'){ $file=Join-Path $dir ('AIHumanCall-'+$name+'.lnk'); if($name -eq 'Tunnel' -and $env:TUNNEL -ne '1'){if(Test-Path -LiteralPath $file){Remove-Item -LiteralPath $file};continue}; $l=$s.CreateShortcut($file); $l.TargetPath=Join-Path $PWD.Path ($name+'.bat'); $l.WorkingDirectory=$PWD.Path; $l.WindowStyle=7; $l.Save() }"
if errorlevel 1 goto fail
echo Done.
pause
exit /b 0
:fail
echo Action failed. Check the messages above and the setup guide.
pause
exit /b 1
