@echo off
chcp 65001 >nul
title DETAKITA - BLE Benchtop Capture Tool (CMD)
color 0A

echo ======================================================================
echo       DETAKITA / HOLTER EKG - PENGAMBILAN DATA BLE REAL-TIME
echo ======================================================================
echo.

:: Cek apakah file EXE standalone ada
if exist "%~dp0ble_benchtop_capture.exe" (
    echo [OK] Menjalankan versi Standalone (Tanpa perlu install Python).
    set RUN_CMD="%~dp0ble_benchtop_capture.exe"
    goto :PILIH_MENU
)

:: Jika tidak ada EXE, cek Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python tidak terdeteksi dan file ble_benchtop_capture.exe tidak ditemukan.
    echo.
    echo SOLUSI PALING MUDAH:
    echo Cukup download file EXE siap pakai (tanpa perlu install Python):
    echo 👉 https://biocope.id/ekg/ble_benchtop_capture.exe
    echo Simpan di folder yang sama dengan file ini.
    echo.
    pause
    exit /b 1
)

echo [OK] Python terdeteksi:
python --version
echo.

echo [INFO] Memeriksa library 'bleak'...
python -c "import bleak" >nul 2>&1
if %errorlevel% neq 0 (
    echo [INFO] Menginstall dependency 'bleak'...
    pip install bleak
    if %errorlevel% neq 0 (
        echo [ERROR] Gagal install bleak.
        pause
        exit /b 1
    )
)
set RUN_CMD=python "%~dp0ble_benchtop_capture.py"

:PILIH_MENU
echo.
echo ----------------------------------------------------------------------
echo Silakan pilih durasi perekaman:
echo   [1] Uji Standar 30 Menit (1800 detik) - Target run1.csv (Rekomendasi Manuskrip)
echo   [2] Uji Cepat 1 Menit (60 detik) - Cek koneksi awal & tes sinyal
echo   [3] Tentukan Durasi Sendiri (Detik)
echo ----------------------------------------------------------------------
set /p PILIHAN="Masukkan nomor pilihan [1/2/3] (default: 1): "

if "%PILIHAN%"=="" set PILIHAN=1

if "%PILIHAN%"=="1" (
    set DURASI=1800
    set NAMA_OUT=run1.csv
) else if "%PILIHAN%"=="2" (
    set DURASI=60
    set NAMA_OUT=test_1min.csv
) else if "%PILIHAN%"=="3" (
    set /p DURASI="Masukkan durasi dalam detik (misal 300): "
    set /p NAMA_OUT="Masukkan nama file output (misal run1.csv): "
) else (
    set DURASI=1800
    set NAMA_OUT=run1.csv
)

if "%NAMA_OUT%"=="" set NAMA_OUT=run1.csv

echo.
echo ======================================================================
echo PENTING SEBELUM MULAI:
echo 1. Pastikan Bluetooth di laptop Anda sudah AKTIF (ON).
echo 2. Pastikan perangkat Holter sudah MENYALA.
echo 3. Pastikan Holter BELUM terkoneksi ke HP Android / aplikasi lain.
echo ======================================================================
echo.
echo Menjalankan capture selama %DURASI% detik ...
echo.

%RUN_CMD% --duration %DURASI% --out %NAMA_OUT%

echo.
echo ======================================================================
echo Perekaman selesai atau berhenti.
echo File hasil disimpan di folder ini:
echo   - %NAMA_OUT%
echo   - %NAMA_OUT:.csv=_summary.json%
echo ======================================================================
echo.
pause
