# EKG Telemedicine - Auto-Healing Watchdog Daemon (SR650 Server)
# Automatically monitors & revives Python ML (5003), Node Webserver (5001), and Ngrok Tunnel
$ErrorActionPreference = "SilentlyContinue"

$logFile = "D:\ekgbaru\watchdog.log"
function Log-Msg($msg) {
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    "[$ts] $msg" | Out-File -FilePath $logFile -Append -Encoding utf8
}

Log-Msg "=== Watchdog EKG Daemon Started ==="

$pythonExe = "C:\Users\Administrator\AppData\Local\Programs\Python\Python38\python.exe"
$nodeExe   = "C:\Program Files\nodejs\node.exe"
$ngrokExe  = "D:\ekgbaru\ngrok.exe"

while ($true) {
    try {
        # 1. Check Python ML Engine (Port 5003)
        $mlConn = Test-NetConnection -ComputerName 127.0.0.1 -Port 5003 -WarningAction SilentlyContinue
        if (-not $mlConn.TcpTestSucceeded) {
            Log-Msg "[WARN] Python ML Engine (Port 5003) tidak merespons. Memulai ulang..."
            Start-Process -FilePath $pythonExe -ArgumentList "ml_engine\3_api_server.py" -WorkingDirectory "D:\ekgbaru" -WindowStyle Hidden
            Start-Sleep -Seconds 3
        }

        # 2. Check Node.js Webserver (Port 5001)
        $webConn = Test-NetConnection -ComputerName 127.0.0.1 -Port 5001 -WarningAction SilentlyContinue
        if (-not $webConn.TcpTestSucceeded) {
            Log-Msg "[WARN] Node Webserver (Port 5001) tidak merespons. Memulai ulang..."
            Start-Process -FilePath $nodeExe -ArgumentList "server.js" -WorkingDirectory "D:\ekgbaru\webserver" -WindowStyle Hidden
            Start-Sleep -Seconds 2
        }

        # 3. Check Dedicated Ngrok Tunnel (Port 5001 -> alphabet-scuff-reveal)
        $ngrokProc = Get-Process ngrok -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq "D:\ekgbaru\ngrok.exe" }
        if (-not $ngrokProc) {
            Log-Msg "[WARN] Ngrok EKG Tunnel mati. Memulai ulang tunnel alphabet-scuff-reveal..."
            Start-Process -FilePath $ngrokExe -ArgumentList "http 5001 --config D:\ekgbaru\ngrok.yml --domain alphabet-scuff-reveal.ngrok-free.dev --log=stdout" -WorkingDirectory "D:\ekgbaru" -WindowStyle Hidden
            Start-Sleep -Seconds 2
        }

        # 4. Check Tailscale Funnel (/ekg -> 5001) - Unlimited Bandwidth
        $tsStatus = tailscale funnel status 2>&1 | Out-String
        if ($tsStatus -notmatch "proxy http://127.0.0.1:5001") {
            Log-Msg "[WARN] Tailscale Funnel /ekg belum aktif. Mengaktifkan..."
            tailscale funnel --bg --set-path /ekg http://127.0.0.1:5001
        }
    } catch {
        Log-Msg "[ERROR] Watchdog loop error: $_"
    }

    # Interval pengecekan setiap 15 detik
    Start-Sleep -Seconds 15
}
