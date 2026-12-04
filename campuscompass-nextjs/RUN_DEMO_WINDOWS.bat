@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo   CampusCompass AI 5.0 - BUSA 730 Demo
echo ============================================
echo.
where node >nul 2>&1
if errorlevel 1 (
  echo Node.js is not installed or not on PATH. Install Node.js 22 or newer.
  pause
  exit /b 1
)
if not exist "node_modules\next\package.json" (
  echo First run: installing Next.js dependencies...
  call npm.cmd install
  if errorlevel 1 (
    echo Dependency installation failed. Check your internet connection.
    pause
    exit /b 1
  )
)
if not exist "..\python-api\.venv\Scripts\python.exe" (
  echo First run: creating the Python environment for the answer service...
  py -m venv "..\python-api\.venv"
  "..\python-api\.venv\Scripts\python.exe" -m pip install -r "..\python-api\requirements.txt"
)
echo Starting the Python answer service on http://127.0.0.1:8000 ...
start "CampusCompass Python API" /D "%~dp0..\python-api" cmd /k ".venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000"
echo Starting the website. Open http://localhost:3000
call npm.cmd run dev
if errorlevel 1 (
  echo Startup failed. Check the error above.
  pause
)
