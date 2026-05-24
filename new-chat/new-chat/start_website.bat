@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" --version >nul 2>nul
  if errorlevel 1 (
    echo Existing virtual environment is broken. Recreating...
    rmdir /s /q ".venv"
  )
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating Python virtual environment...
  python -m venv .venv
  if errorlevel 1 goto error
)

echo Installing or updating dependencies...
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 goto error

echo Starting website...
".venv\Scripts\python.exe" -m policy_agent.web_server
goto end

:error
echo.
echo Failed to start. Please confirm Python is installed and network access is available for pip install.
pause

:end
endlocal
