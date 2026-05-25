@echo off
REM Start script for Decisia BI Assistant
REM Sets UTF-8 encoding to handle Unicode in logs

echo Starting Decisia Backend and Frontend...
echo.

echo Setting UTF-8 encoding...
set PYTHONIOENCODING=utf-8

echo.
echo Starting FastAPI backend on port 8000...
start "Decisia Backend" cmd /k "python -m uvicorn api.main:app --reload --host 0.0.0.0 --port 8000"

timeout /t 3 /nobreak >nul

echo Starting Streamlit frontend on port 8501...
start "Decisia Frontend" cmd /k "python -m streamlit run app/app.py --server.address 0.0.0.0 --server.port 8501"

echo.
echo Both services should be starting...
echo.
echo Access the app at: http://localhost:8501
echo.
echo Press any key to exit this window (services will keep running)...
pause >nul