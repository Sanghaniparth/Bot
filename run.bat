@echo off
title Grid Hedge Bot
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo   Python is not installed.
  echo   Download it from https://www.python.org/downloads/
  echo   During install, TICK the box "Add Python to PATH".
  echo.
  pause
  exit /b
)

echo.
echo   [1/2] Installing dependencies (first run only, please wait)...
python -m pip install -r requirements.txt

echo.
echo   [2/2] Starting the dashboard...
echo   Your browser will open at http://127.0.0.1:5000
echo.
echo   KEEP THIS WINDOW OPEN while you use the bot.
echo   Close this window (or press Ctrl+C) to STOP the bot.
echo.

start "" http://127.0.0.1:5000
python server.py
pause
