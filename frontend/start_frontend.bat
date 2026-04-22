@echo off
echo ========================================
echo Starting AI Issue Manager Frontend
echo ========================================
echo.

cd /d "%~dp0"

echo Installing dependencies...
call npm install

echo.
echo Starting development server...
echo Frontend will be available at: http://localhost:3000
echo Backend should be running at: http://127.0.0.1:8000
echo.

call npm run dev

pause
