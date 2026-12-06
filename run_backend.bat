@echo off
title Gait Analysis Backend (Port 8000)
cd /d "%~dp0gait-analysis"
echo [BACKEND] Dang khoi dong Python FastAPI tren cong 8000...
if exist "..\venv\Scripts\python.exe" (
    "..\venv\Scripts\python.exe" -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
) else if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
) else (
    python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
)
if %errorlevel% neq 0 (
    echo.
    echo [LOI] Backend bi dung hoac xay ra loi!
    pause
)

