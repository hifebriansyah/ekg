@echo off
title Start Full EKG Telemedicine System (SR650)
cd /d "%~dp0"
echo =======================================================================
echo    SISTEM TELEMEDICINE EKG & AI ENGINE (SERVER SR650)
echo =======================================================================
echo.
echo 1. Menjalankan Machine Learning Engine (CNN-LSTM di Port 5003)...
start "EKG AI Machine Learning (Port 5003)" cmd /k "cd /d %~dp0 && python -u ml_engine\3_api_server.py"
ping 127.0.0.1 -n 3 >nul

echo 2. Menjalankan Webserver Backend (Express di Port 5001)...
start "EKG Webserver Backend (Port 5001)" cmd /k "cd /d %~dp0\webserver && node server.js"
ping 127.0.0.1 -n 3 >nul

echo 3. Memastikan Tailscale Funnel Aktif (Unlimited Bandwidth)...
tailscale funnel --bg --set-path /ekg http://127.0.0.1:5001 >nul 2>&1

echo 4. Menjalankan Ngrok Public Tunnel (Backup Tunnel)...
start "Ngrok EKG Public Tunnel" cmd /k "cd /d %~dp0 && ngrok.exe http 5001 --config ngrok.yml --domain alphabet-scuff-reveal.ngrok-free.dev --log=stdout"

echo 5. Menjalankan Watchdog Auto-Healing Daemon...
powershell -WindowStyle Hidden -ExecutionPolicy Bypass -File "%~dp0start_silent.ps1"

echo.
echo =======================================================================
echo   Semua modul (AI Engine, Webserver, Funnel, & Watchdog) telah AKTIF!
echo   1. Domain Utama Produksi   : https://biocope.id/ekg/
echo   2. Tailscale Funnel (Resmi): https://win-qd7jusol0tb.tailb9c499.ts.net/ekg/
echo   3. Ngrok EKG (Backup)      : https://alphabet-scuff-reveal.ngrok-free.dev
echo   4. Webserver Lokal         : http://localhost:5001
echo =======================================================================
echo.
pause
