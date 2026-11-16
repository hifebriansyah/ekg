# Automated Flutter & Android SDK Setup and APK Build Pipeline for SR650 Server
$ErrorActionPreference = "Stop"

$toolsDir = "C:\tools"
if (!(Test-Path $toolsDir)) { New-Item -ItemType Directory -Path $toolsDir -Force | Out-Null }

Write-Host "=======================================================================" -ForegroundColor Cyan
Write-Host " 1. MENGUNDUH & MEMASANG JAVA OPENJDK 17..." -ForegroundColor Yellow
Write-Host "=======================================================================" -ForegroundColor Cyan

$jdkDir = "$toolsDir\jdk-17"
if (!(Test-Path "$jdkDir\bin\java.exe")) {
    $jdkZip = "$toolsDir\openjdk17.zip"
    $jdkUrl = "https://github.com/adoptium/temurin17-binaries/releases/download/jdk-17.0.12%2B7/OpenJDK17U-jdk_x64_windows_hotspot_17.0.12_7.zip"
    Write-Host "Mengunduh OpenJDK 17 dari $jdkUrl..."
    curl.exe -L -o $jdkZip $jdkUrl --progress-bar
    Write-Host "Mengekstrak OpenJDK 17..."
    tar.exe -xf $jdkZip -C $toolsDir
    $extractedJdk = Get-ChildItem "$toolsDir\jdk-17*" -Directory | Select-Object -First 1
    if ($extractedJdk.FullName -ne $jdkDir) {
        Rename-Item -Path $extractedJdk.FullName -NewName "jdk-17" -Force
    }
    Remove-Item -Path $jdkZip -Force -ErrorAction SilentlyContinue
}
Write-Host "Java OK: $jdkDir\bin\java.exe" -ForegroundColor Green

Write-Host "=======================================================================" -ForegroundColor Cyan
Write-Host " 2. MENGUNDUH & MEMASANG ANDROID SDK (COMMAND-LINE TOOLS)..." -ForegroundColor Yellow
Write-Host "=======================================================================" -ForegroundColor Cyan

$androidSdkDir = "$toolsDir\android-sdk"
$cmdlineToolsDir = "$androidSdkDir\cmdline-tools\latest"
if (!(Test-Path "$cmdlineToolsDir\bin\sdkmanager.bat")) {
    New-Item -ItemType Directory -Path "$androidSdkDir\cmdline-tools" -Force | Out-Null
    $cmdlineZip = "$toolsDir\cmdline-tools.zip"
    $cmdlineUrl = "https://dl.google.com/android/repository/commandlinetools-win-11076708_latest.zip"
    Write-Host "Mengunduh Android Command-Line Tools..."
    curl.exe -L -o $cmdlineZip $cmdlineUrl --progress-bar
    Write-Host "Mengekstrak Android Command-Line Tools..."
    tar.exe -xf $cmdlineZip -C "$androidSdkDir\cmdline-tools"
    if (Test-Path "$androidSdkDir\cmdline-tools\cmdline-tools") {
        Rename-Item -Path "$androidSdkDir\cmdline-tools\cmdline-tools" -NewName "latest" -Force
    }
    Remove-Item -Path $cmdlineZip -Force -ErrorAction SilentlyContinue
}
Write-Host "Android SDK Tools OK: $cmdlineToolsDir\bin\sdkmanager.bat" -ForegroundColor Green

Write-Host "=======================================================================" -ForegroundColor Cyan
Write-Host " 3. MENGUNDUH & MEMASANG FLUTTER SDK (STABLE)..." -ForegroundColor Yellow
Write-Host "=======================================================================" -ForegroundColor Cyan

$flutterDir = "$toolsDir\flutter"
if (!(Test-Path "$flutterDir\bin\flutter.bat")) {
    Write-Host "Cloning Flutter SDK Stable via Git..."
    git.exe clone --depth 1 -b stable https://github.com/flutter/flutter.git $flutterDir
}
Write-Host "Flutter SDK OK: $flutterDir\bin\flutter.bat" -ForegroundColor Green

# Setup Environment Variables for this session
$env:JAVA_HOME = $jdkDir
$env:ANDROID_HOME = $androidSdkDir
$env:ANDROID_SDK_ROOT = $androidSdkDir
$env:PATH = "$jdkDir\bin;$flutterDir\bin;$cmdlineToolsDir\bin;$androidSdkDir\platform-tools;$env:PATH"

Write-Host "=======================================================================" -ForegroundColor Cyan
Write-Host " 4. MEMASANG DEPENDENSI ANDROID (PLATFORMS & BUILD-TOOLS)..." -ForegroundColor Yellow
Write-Host "=======================================================================" -ForegroundColor Cyan

# Accept licenses automatically
$licensesDir = "$androidSdkDir\licenses"
New-Item -ItemType Directory -Path $licensesDir -Force | Out-Null
Set-Content -Path "$licensesDir\android-sdk-license" -Value "`n24333f8a63b6825ea9c5514f83c2829b004d1fee`n84831b9409646a2a10e44a614b0b9dd3d286dc18`nd97544c769025072e8d0f7dd872145f4761376f9"
Set-Content -Path "$licensesDir\android-sdk-preview-license" -Value "`n84831b9409646a2a10e44a614b0b9dd3d286dc18"

Write-Host "Menginstal platform-tools, platforms;android-34, build-tools;34.0.0..."
cmd.exe /c "echo y | `"$cmdlineToolsDir\bin\sdkmanager.bat`" --sdk_root=`"$androidSdkDir`" `"platform-tools`" `"platforms;android-34`" `"build-tools;34.0.0`""

# Configure Flutter with Android SDK
& "$flutterDir\bin\flutter.bat" config --android-sdk $androidSdkDir --no-analytics

Write-Host "=======================================================================" -ForegroundColor Cyan
Write-Host " 5. MEMULAI PROSES BUILD APK (EKG_FLUTTER)..." -ForegroundColor Yellow
Write-Host "=======================================================================" -ForegroundColor Cyan

$projectDir = "d:\ekgbaru\ekg_flutter"
Set-Location $projectDir

& "$flutterDir\bin\flutter.bat" pub get
& "$flutterDir\bin\flutter.bat" build apk --release

$outputApk = "$projectDir\build\app\outputs\flutter-apk\app-release.apk"
if (Test-Path $outputApk) {
    Write-Host "=======================================================================" -ForegroundColor Green
    Write-Host " BUILD SUKSES! FILE APK BARU TELAH DIBUAT!" -ForegroundColor Green
    Write-Host "=======================================================================" -ForegroundColor Green
    
    $targetApk1 = "d:\ekgbaru\EKG_App_Cloudflare_SR650.apk"
    $targetApk2 = "d:\ekgbaru\webserver\public\EKG_App.apk"
    $targetApk3 = "d:\ekgbaru\public\EKG_App.apk"
    
    Copy-Item -Path $outputApk -Destination $targetApk1 -Force
    Copy-Item -Path $outputApk -Destination $targetApk2 -Force
    if (Test-Path "d:\ekgbaru\public") {
        Copy-Item -Path $outputApk -Destination $targetApk3 -Force
    }
    
    Write-Host "APK disimpan ke:" -ForegroundColor Cyan
    Write-Host "1. $targetApk1" -ForegroundColor White
    Write-Host "2. $targetApk2 (Bisa langsung diunduh dari browser di https://ekg.mabell09.my.id/EKG_App.apk)" -ForegroundColor White
} else {
    Write-Host "Build APK selesai namun file tidak ditemukan di lokasi output default." -ForegroundColor Red
}
