@echo off
chcp 65001 >nul
title Day Giao Dien Next.js Len Vercel
cd /d "%~dp0"
"backend\.venv\Scripts\python.exe" "Day_GiaoDien_Len_Vercel.py"
pause
