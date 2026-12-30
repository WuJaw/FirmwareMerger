@echo off
rem Build FirmwareMergerCli.exe into ..\bin
rem Requires: Python 3.8+ and PyInstaller (pip install pyinstaller)
setlocal
cd /d "%~dp0cli"

set "PY=py -3.8"
%PY% -c "import sys" >nul 2>nul || set "PY=python"

%PY% -m PyInstaller -F -c --name FirmwareMergerCli --distpath "..\bin" --workpath "..\build\cli" --specpath "..\build" --clean --noconfirm firmware_merger.py

if errorlevel 1 (
  echo [FAIL] build failed
  exit /b 1
)
echo [OK] output: ..\bin\FirmwareMergerCli.exe
endlocal