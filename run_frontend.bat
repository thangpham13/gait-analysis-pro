@echo off
title Gait Analysis Frontend (Port 5173)
cd /d "%~dp0ui"
echo [FRONTEND] Dang khoi dong Web React Vite tren cong 5173...
call npm run dev
if %errorlevel% neq 0 (
    echo.
    echo [LOI] Frontend bi dung hoac xay ra loi!
    pause
)

