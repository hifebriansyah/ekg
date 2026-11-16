@echo off
title Start EKG Server & Ngrok
cd /d "%~dp0"
echo ========================================================
echo   MENJALANKAN EKG WEBSERVER & NGROK TUNNEL (SR650)
echo ========================================================
echo 1. Memulai Backend Webserver (Port 5001)...
start "EKG Backend (Port 5001)" cmd /k "cd /d %~dp0\webserver && node server.js"
timeout /t 2 /nobreak >nul

echo 2. Membuka Ngrok Tunnel (Port 5001)...
start "Ngrok EKG (Port 5001)" cmd /k "cd /d %~dp0 && ngrok http 5001"

echo.
echo Server dan Ngrok sudah dimulai di jendela terpisah!
echo.
pause
