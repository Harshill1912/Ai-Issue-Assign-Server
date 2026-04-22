@echo off
echo ========================================
echo Starting AI Issue Assignment Server
echo ========================================
echo.

cd /d "%~dp0"
call venv\Scripts\activate.bat

echo.
echo Starting server on http://127.0.0.1:8000
echo.
echo Press CTRL+C to stop the server
echo.

uvicorn app.main:app --host 0.0.0.0 --port 8000

pause
