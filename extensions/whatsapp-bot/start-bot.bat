@echo off
title My WhatsApp Bot (Antigravity)
cd /d "%~dp0"

echo Waiting 10 seconds for internet connection...
timeout /t 10 /nobreak >nul

:loop
echo Starting WhatsApp Bot...
node bot.js
echo.
echo Bot stopped. Restarting in 5 seconds... (Close this window to stop completely)
timeout /t 5 /nobreak >nul
goto loop
