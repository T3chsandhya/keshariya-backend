# Start Keshariya API on port 8000 (stops stale child workers from other projects when possible).
$ErrorActionPreference = "Continue"
$port = if ($env:PORT) { $env:PORT } else { 8000 }

Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
  ForEach-Object { $_.OwningProcess } |
  Select-Object -Unique |
  ForEach-Object {
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$_" -ErrorAction SilentlyContinue
    if ($proc -and $proc.CommandLine -notmatch "Keshariya Tea") {
      Write-Host "Stopping other process on port ${port}: PID $_"
      Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue
    }
  }

Set-Location (Split-Path $PSScriptRoot -Parent)
& ".\venv\Scripts\python.exe" -m app.main