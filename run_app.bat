@echo off
title Gait Analysis System Starter
cd /d "%~dp0"

echo ==============================================================
echo        HE THONG PHAN TICH DANG DI (GAIT ANALYSIS PRO)
echo ==============================================================
echo.

echo [1/3] Dang khoi dong Backend Python (Port 8000)...
start "Gait Backend (Python)" "%~dp0run_backend.bat"

echo [2/3] Dang khoi dong Frontend Web UI (Port 5173)...
start "Gait Frontend (React)" "%~dp0run_frontend.bat"

echo [3/3] Cho server khoi dong va mo trinh duyet...
ping 127.0.0.1 -n 4 >nul

start http://localhost:5173/

echo.
echo ==============================================================
echo   HE THONG DA KHOI DONG THANH CONG!
echo   - Backend WebSocket: ws://localhost:8000/ws/gait
echo   - Giao dien Web:     http://localhost:5173
echo   (De tat he thong, chi can dong 2 cua so Terminal vua mo)
echo ==============================================================
