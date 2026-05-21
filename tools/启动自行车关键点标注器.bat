@echo off
setlocal
cd /d "%~dp0\.."
set PYTHONDONTWRITEBYTECODE=1
backend\.venv\Scripts\python.exe -B tools\bike_keypoint_labeler.py
endlocal
