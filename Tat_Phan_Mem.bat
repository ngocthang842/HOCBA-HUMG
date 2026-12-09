@echo off
chcp 65001 >nul
title Tat Phan Mem Xet Tuyen Hoc Ba HUMG
echo Dang dong cac tien trinh Backend (8000), Frontend (3000) va Cloudflare Tunnel...

taskkill /F /IM cloudflared.exe >nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":3000 " ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1

echo Da tat toan bo phan mem!
timeout /t 2 /nobreak >nul
