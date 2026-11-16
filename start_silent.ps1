# EKG Telemedicine - 100% Invisible Background Starter & Watchdog (SR650)
$ErrorActionPreference = "SilentlyContinue"

# Pastikan Watchdog berjalan di latar belakang (hidden)
$existingWatchdog = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*watchdog_ekg.ps1*" }
if (-not $existingWatchdog) {
    Start-Process powershell.exe -ArgumentList "-WindowStyle Hidden -ExecutionPolicy Bypass -File `"D:\ekgbaru\watchdog_ekg.ps1`"" -WorkingDirectory "D:\ekgbaru" -WindowStyle Hidden
}
