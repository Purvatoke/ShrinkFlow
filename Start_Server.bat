@echo off
title ShrinkFlow Compression Server
echo ==================================================
echo   Starting ShrinkFlow Compression Server...
echo ==================================================
echo.
echo Step 1: Checking and installing Python libraries...
pip install flask flask-cors pillow pypdf moviepy
echo.
echo Step 2: Launching Flask Backend...
python backend.py
echo.
echo Server stopped. Press any key to exit.
pause
