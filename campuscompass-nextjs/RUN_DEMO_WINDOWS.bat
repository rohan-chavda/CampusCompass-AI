@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo   CampusCompass AI 4.0 - BUSA 730 Demo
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
echo Starting the demo. Open http://localhost:3000
call npm.cmd run dev
if errorlevel 1 (
  echo Startup failed. Check the error above.
  pause
)
