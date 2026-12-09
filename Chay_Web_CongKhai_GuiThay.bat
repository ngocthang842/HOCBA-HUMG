@echo off
chcp 65001 >nul
title Cong Xet Tuyen Hoc Ba HUMG (MDA) - Public Website Tunnel
cd /d "%~dp0"

echo ======================================================================
echo   KHOI DONG CONG XET TUYEN HOC BA HUMG (MDA) + LINK CONG KHAI HTTPS
echo ======================================================================

echo [1/3] Dang khoi dong Backend FastAPI + PaddleProvider (cong 8000)...
start "MDA-Backend-8000" /D "%~dp0backend" cmd /k ".venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000

echo [2/3] Dang khoi dong Frontend Next.js (cong 3000)...
start "MDA-Frontend-3000" /D "%~dp0frontend" cmd /k npm.cmd run start

timeout /t 8 /nobreak >nul

echo [3/3] Dang mo link HTTPS cong khai (copy duong link https://*.trycloudflare.com ben duoi gui Thay):
echo ----------------------------------------------------------------------
"%~dp0cloudflared.exe" tunnel --url http://127.0.0.1:3000
pause
