@echo off
title Matikan Sistem EKG Telemedicine (SR650)
cd /d "D:\ekgbaru"
color 0C

echo =======================================================================
echo          PENGAMANAN SHUTDOWN SISTEM EKG TELEMEDICINE (SR650)
echo =======================================================================
echo.
echo PERINGATAN: Tindakan ini akan menghentikan Webserver, AI Engine, dan
echo             seluruh layanan pemantauan EKG secara global.
echo.

:: Prompt Password
set /p "INPUT_PASS=>> Masukkan Password Administrator: "

if not "%INPUT_PASS%"=="Musaka123" (
    echo.
    echo =======================================================================
    echo  [AKSES DITOLAK] Password salah! Sistem TETAP BERJALAN.
    echo =======================================================================
    echo.
    pause
    exit /b 1
)

color 0A
echo.
echo =======================================================================
echo  [AKSES DITERIMA] Menghentikan seluruh modul sistem...
echo =======================================================================
echo.

:: Jalankan pembersihan menyeluruh via PowerShell (Watchdog, Node, Python ML, Ngrok)
powershell -ExecutionPolicy Bypass -File "%~dp0cleanup_ekg.ps1"

echo.
echo =======================================================================
echo   STATUS: Seluruh layanan EKG Telemedicine berhasil dimatikan!
echo   (Untuk menyalakan kembali, jalankan start_full_ekg_system.bat)
echo =======================================================================
echo.
pause
