@echo off
chcp 65001 >nul
title Day Backend + 3 Model OCR len Hugging Face Spaces
cd /d "%~dp0"
"backend\.venv\Scripts\python.exe" "%~dp0Day_Backend_Len_HuggingFace.py"
pause
