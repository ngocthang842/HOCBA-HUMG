@echo off
chcp 65001 >nul
title Cong Xet Tuyen Hoc Ba HUMG (MDA) - Chay Tren May (Local)
cd /d "%~dp0"

echo ======================================================================
echo   KHOI DONG PHAN MEM XET TUYEN HOC BA HUMG (CHAY TREN MAY LOCAL)
echo ======================================================================

echo [1/2] Dang khoi dong Backend FastAPI + 3 Model OCR (cong 8000)...
start "MDA-Backend-8000" /D "%~dp0backend" cmd /k ".venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000

echo [2/2] Dang khoi dong Frontend Next.js (cong 3000)...
start "MDA-Frontend-3000" /D "%~dp0frontend" cmd /k npm.cmd run start

timeout /t 8 /nobreak >nul
echo Dang mo trinh duyet tai http://localhost:3000/dang-nhap ...
start "" "http://localhost:3000/dang-nhap"
