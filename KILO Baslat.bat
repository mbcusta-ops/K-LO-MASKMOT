@echo off
setlocal
cd /d "%~dp0"
where pythonw >nul 2>nul
if errorlevel 1 (
  echo Python bulunamadi. https://www.python.org/downloads/ adresinden kurun.
  pause
  exit /b 1
)
start "" pythonw "%~dp0app.py"
exit /b 0
