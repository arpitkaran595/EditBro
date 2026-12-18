@echo off
title My WhatsApp Bot (Antigravity)
cd /d "%~dp0"

if /I "%~1"=="--now" goto loop

echo Waiting 10 seconds for internet connection...
ping -n 11 127.0.0.1 >nul

:loop
echo Starting WhatsApp Bot...
node bot.js
echo.
echo Bot stopped. Restarting in 5 seconds... (Close this window to stop completely)
ping -n 6 127.0.0.1 >nul
goto loop
