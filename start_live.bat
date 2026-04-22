@echo off
echo ========================================
echo Starting AI Issue Assignment Server
echo ========================================
echo.

cd /d "%~dp0"
call venv\Scripts\activate.bat

echo.
echo Verifying dependencies...
python -c "import httpx; import pydantic_settings; print('Dependencies OK!')" || (
    echo ERROR: Dependencies missing!
    echo Installing...
    pip install httpx pydantic-settings
    pause
    exit /b 1
)

echo.
echo Starting server...
echo.
echo Server will be available at:
echo   - http://127.0.0.1:8000/docs
echo   - http://127.0.0.1:8000/health
echo.
echo Press CTRL+C to stop
echo.
echo ========================================
echo.

uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-reload

pause
