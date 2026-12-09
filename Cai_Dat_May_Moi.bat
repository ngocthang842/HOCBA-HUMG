@echo off
chcp 65001 >nul
title Cai Dat Moi Truong & Du Lieu Mau Lan Dau (HUMG MDA)
cd /d "%~dp0"
echo ======================================================================
echo   CAI DAT MOI TRUONG & DU LIEU MAU LAN DAU (MAY MOI / THANH VIEN NHOM)
echo ======================================================================
echo.
if not exist ".env" (
  echo [1/5] Dang tao file .env tu .env.example...
  copy /Y ".env.example" ".env" >nul
) else (
  echo [1/5] Da co file .env, giu nguyen cau hinh hien tai.
)

echo [2/5] Dang kiem tra & tao moi truong Python (backend\.venv)...
if not exist "backend\.venv\Scripts\python.exe" (
  python -m venv "backend\.venv"
)
call "backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
call "backend\.venv\Scripts\pip.exe" install -r "backend\requirements.txt"

echo [3/5] Dang khoi tao Database + 45 nganh HUMG + 28 FAQ + Tai khoan can bo...
pushd "%~dp0backend"
call ".venv\Scripts\python.exe" scripts\seed.py
echo [4/5] Dang nap 13 bo ho so hoc sinh tu 25 anh hoc ba that...
call ".venv\Scripts\python.exe" scripts\deploy_25_test_profiles.py
popd

echo [5/5] Dang cai thu vien & dong goi Frontend Next.js...
pushd "%~dp0frontend"
call npm.cmd install
call npm.cmd run build
popd

echo.
echo ======================================================================
echo   CAI DAT HOAN TAT! Bam dup Chay_Phan_Mem_Local.bat de mo phan mem.
echo ======================================================================
pause
